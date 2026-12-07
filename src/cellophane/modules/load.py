"""Module loader for cellophane modules."""

from __future__ import annotations

import sys
from importlib import import_module
from site import addsitedir
from types import ModuleType
from typing import TYPE_CHECKING

from cellophane.data import Sample, Samples
from cellophane.executors import Executor, MockExecutor, SubprocessExecutor
from cellophane.util import freeze_logs, is_instance_or_subclass

from .hook import ExceptionHook, PostHook, PreHook, resolve_dependencies
from .runner_ import Runner

if TYPE_CHECKING:
    from pathlib import Path


def load(
    root: Path,
) -> tuple[
    list[PreHook | PostHook | ExceptionHook],
    list[Runner],
    list[type[Sample]],
    list[type[Samples]],
    list[type[Executor]],
]:
    """Loads module(s) from the specified path and returns the hooks, runners,
    sample mixins, and samples mixins found within.

    Args:
    ----
        root (Path): The path to the directory containing the modules.

    Returns:
    -------
        tuple[
            list[PreHook | PostHook | ExceptionHook],
            list[Runner],
            list[type[Sample]],
            list[type[Samples]],
            list[type[Executor]],
        ]: A tuple containing the lists of hooks, runners, sample mixins,
            and samples mixins, and executors.

    """
    hooks: list[PreHook | PostHook | ExceptionHook] = []
    runners: list[Runner] = []
    sample_mixins: list[type[Sample]] = []
    samples_mixins: list[type[Samples]] = []
    executors_: list[type[Executor]] = [SubprocessExecutor, MockExecutor]
    seen: set[int] = {id(e) for e in executors_}

    addsitedir(str(root))
    parent = ModuleType("modules")
    parent.__path__ = [str(root / "modules")]
    sys.modules["modules"] = parent

    files = sorted(
        file
        for file in [
            *(root / "modules").glob("*.py"),
            *(root / "modules").glob("*/__init__.py"),
        ]
        if file != root / "modules" / "__init__.py"
    )

    with freeze_logs():
        for file in files:
            base = file.stem if file.stem != "__init__" else file.parent.name
            try:
                module = import_module(f"modules.{base}")
            except Exception as exc:
                raise ImportError(f"Unable to import module '{base}': {exc!r}") from exc

            for obj in [getattr(module, a) for a in dir(module)]:
                if id(obj) in seen:
                    continue
                seen.add(id(obj))
                if is_instance_or_subclass(obj, (PreHook, PostHook, ExceptionHook)):
                    hooks.append(obj)
                elif is_instance_or_subclass(obj, Sample):
                    sample_mixins.append(obj)
                elif is_instance_or_subclass(obj, Samples):
                    samples_mixins.append(obj)
                elif is_instance_or_subclass(obj, Runner):
                    runners.append(obj)
                elif is_instance_or_subclass(obj, Executor):
                    executors_.append(obj)

    try:
        hooks = resolve_dependencies(hooks)
    except Exception as exc:
        raise ImportError(f"Unable to resolve hook dependencies: {exc!r}") from exc

    return hooks, runners, sample_mixins, samples_mixins, executors_
