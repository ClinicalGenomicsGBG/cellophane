from __future__ import annotations

from typing import TYPE_CHECKING, overload

from cellophane.data import OutputGlob

from .hook import ExceptionHook, PostHook, PreHook
from .runner_ import Runner
from warnings import warn

if TYPE_CHECKING:
    from pathlib import Path
    from typing import Any, Callable, Literal

    from cellophane.data import Samples, Sample
    from cellophane.modules.hook import DEPENDENCY_TYPE
    from cellophane.util import NamedCallable, Timestamp
    from cellophane.modules import SAMPLE_PREDICATE, EXCEPTION_PREDICATE
    from cellophane.cfg import Config


def output(
    src: str,
    /,
    dst_dir: str | Path | None = None,
    dst_name: str | None = None,
    checkpoint: str = "main",
    optional: bool = False,
    metadata: dict[str, Any] | None = None,
) -> Callable:
    """Decorator to mark output files of a runner.

    Files matching the given pattern will be added to the output of the runner.
    Can also be applied to pre- and post-hooks, in which case the output is
    added when the hook runs, and `workdir` is the hook's working directory
    (`config.workdir / config.tag`).

    Celophane does not handle the copying of the files. Instead, it is expected
    that a post-hook will be used to copy the files to the output directory.

    Metadata can be attached to the output using the `metadata` argument. This
    can be used to store additional information about the output.

    Args:
    ----
        pattern: A glob pattern to match files to be added to the output.
            The pattern will be formatted with the following variables:
            - `samples`: The samples being processed.
            - `sample`: The current sample being processed.
            - `config`: The configuration object.
            - `runner`: The runner being executed.
            - `workdir`: The working directory
                with tag and the value of the split_by attribute (if any) appended.
        dst_dir: The directory to copy the files to. If not specified, the
            directory of the matched file will be used. If the matched file is
            an OutputGlob, the directory will be relative to the working directory.
        dst_name: The name to copy the files to. If not specified, the name
            of the matched file will be used.
        checkpoint: The checkpoint to use for the output. Defaults to "main".
        metadata: A dictionary of metadata to attach to the output. Defaults to None.

    """

    @overload
    def wrapper(func: NamedCallable[..., Samples | None]) -> NamedCallable[..., Samples | None]: ...

    @overload
    def wrapper(func: Runner) -> Runner: ...

    @overload
    def wrapper(func: PreHook) -> PreHook: ...

    @overload
    def wrapper(func: PostHook) -> PostHook: ...

    def wrapper(
        func: NamedCallable | Runner | PreHook | PostHook,
    ) -> NamedCallable[..., Samples | None] | Runner | PreHook | PostHook:
        if isinstance(func, Runner):
            func.main = wrapper(func.main)
            return func

        if isinstance(func, (PreHook, PostHook)):
            func.func = wrapper(func.func)
            return func

        def inner(
            *args: Any,
            samples: Samples,
            config: Config,
            timestamp: Timestamp,
            workdir: Path,
            **kwargs: Any,
        ) -> Samples | None:
            glob_ = OutputGlob(
                src=src,
                dst_dir=str(dst_dir) if dst_dir is not None else None,
                dst_name=dst_name,
                checkpoint=checkpoint,
                optional=optional,
                config=config,
                timestamp=timestamp,
                workdir=workdir,
                metadata=metadata,
            )
            samples.output.add(glob_)
            return func(
                *args,
                samples=samples,
                config=config,
                timestamp=timestamp,
                workdir=workdir,
                **kwargs,
            )

        inner.__name__ = func.__name__
        inner.__qualname__ = func.__qualname__
        inner.__module__ = func.__module__
        return inner

    return wrapper

def _files_predicate(sample: Sample, samples: Samples, config: Config) -> bool:
    warn(
        "Skipping and failing samples with no files is deprecated and will be removed in a future cellophane version. "
        "If you rely on this behavior, please implement a custom runner predicate and fail samples in a pre-hook.",
        category=DeprecationWarning,
    )
    if sample.files:
        return True
    else:
        # NOTE: Mutating samples in a predicate is not recommended, but we will do it here for backwards compatibility.
        # If you want to emulate this behavior after this is removed, you can implement a pre-hook that fails samples
        # with no files instead.
        warn(f"Sample {sample} will be skipped as it has no files")
        sample.fail("Missing files")
        return False

def runner(
    label: str | None = None,
    split_by: str | Callable | None = None,
    condition: SAMPLE_PREDICATE | None = _files_predicate,
) -> Callable:
    """Decorator for creating a runner.

    Args:
    ----
        label (str | None): The label for the runner. Defaults to None.
        split_by (str | Callable | None): The attribute to link samples by or a callable that determines the grouping
            of samples. Defaults to None.
        condition (SAMPLE_PREDICATE | None): An optional predicate function to
            determine whether a sample should be processed by the runner.

    Returns:
    -------
        Callable: The decorator function.

    """

    def wrapper(func: NamedCallable) -> Runner:
        if condition is not None and not callable(condition):
            raise ValueError(
                f"Invalid condition for runner: '{condition}'. "
                "Must be a callable predicate or None."
            )
        return Runner(
            label=label,
            func=func,
            split_by=split_by,
            condition=condition,
        )

    return wrapper


def pre_hook(
    label: str | None = None,
    condition: Literal["always", "unprocessed", "failed"] | SAMPLE_PREDICATE = "always",
    per: Literal["session", "runner"] = "session",
    before: str | DEPENDENCY_TYPE | None = None,
    after: str | DEPENDENCY_TYPE | None = None,
) -> Callable:
    """Decorator for creating a pre-hook.

    Args:
    ----
        label (str | None): The label for the pre-hook. Defaults to None.
        condition (Literal["always", "unprocessed", "failed"] | SAMPLE_PREDICATE): The condition for
            the pre-hook to execute.
            - "always": The pre-hook will always execute.
            - "unprocessed": The pre-hook will receive only unprocessed samples.
            - "failed": The pre-hook will receive only failed samples.
            - Or a custom predicate function that takes a sample, the samples, and the config,
                and returns True if the sample should be processed by the pre-hook.
            Defaults to "always".
        per (Literal["session", "runner"]): The level at which the hook
            will be executed.
            - "session": The hook will be executed before any runners are executed.
            - "runner": The hook will be executed before each runner is executed.
            Defaults to "session".
        before (list[str] | Literal["all"] | None): List of pre-hooks guaranteed to
            execute after the resulting pre-hook. Defaults to an empty list.
        after (list[str] | Literal["all"] | None): List of pre-hooks guaratneed to
            execute before the resulting pre-hook. Defaults to an empty list.

    Returns:
    -------
        Callable: The decorator function.

    """
    if condition not in ("always", "unprocessed", "failed") and not callable(condition):
        raise ValueError(
            f"Invalid condition for pre-hook: '{condition}'. "
            "Must be one of 'always', 'unprocessed', 'failed', or a callable predicate."
        )
    def wrapper(func: NamedCallable) -> PreHook:
        return PreHook(
            label=label,
            func=func,
            condition=condition,
            per=per if per in ("session", "runner") else "session",
            before=before,
            after=after,
        )

    return wrapper


def post_hook(
    label: str | None = None,
    condition: Literal["always", "complete", "failed"] | SAMPLE_PREDICATE = "always",
    per: Literal["session", "sample", "runner"] = "session",
    before: str | DEPENDENCY_TYPE | None = None,
    after: str | DEPENDENCY_TYPE | None = None,
) -> Callable:
    """Decorator for creating a post-hook.

    Args:
    ----
        label (str | None): The label for the post-hook. Defaults to None.
        condition (Literal["always", "complete", "failed"] | SAMPLE_PREDICATE): The condition for
            the post-hook to execute.
            - "always": The post-hook will always execute.
            - "complete": The post-hook will receive only completed samples.
            - "failed": The post-hook will receive only failed samples.
            Defaults to "always".
        per (Literal["session", "sample", "runner"]): The level at which the hook
            will be executed.
            - "session": The hook will be executed after all runners are complete.
            - "sample": The hook will be executed when all runners finish processing
                an individual sample.
            - "runner": The hook will be executed upon completion of a single runner.
        before (list[str] | Literal["all"] | None): List of post-hooks guaranteed to
            execute after the resulting post-hook. Defaults to an empty list.
        after (list[str] | Literal["all"] | None): List of post-hooks guaranteed to
            execute before the resulting post-hook. Defaults to an empty list.

    Returns:
    -------
        Callable: The decorator function.

    """
    if condition not in ("always", "complete", "failed") and not callable(condition):
        raise ValueError(
            f"Invalid condition for post-hook: '{condition}'. "
            "Must be one of 'always', 'complete', 'failed', or a callable predicate."
        )
    def wrapper(func: NamedCallable) -> PostHook:
        return PostHook(
            label=label,
            func=func,
            condition=condition,
            per=per if per in ("session", "sample", "runner") else "session",
            before=before,
            after=after,
        )

    return wrapper

def exception_hook(
    label: str | None = None,
    before: str | DEPENDENCY_TYPE | None = None,
    after: str | DEPENDENCY_TYPE | None = None,
    condition: EXCEPTION_PREDICATE | None = None,
) -> Callable:
    """Decorator for creating an exception hook.

    Args:
    ----
        label (str | None): The label for the exception hook. Defaults to None.
        per (Literal["session", "runner"]): The level at which the hook will be executed.
            Defaults to "session".
        before (list[str] | Literal["all"] | None): List of exception hooks guaranteed to
            execute after the resulting exception hook. Defaults to an empty list.
        after (list[str] | Literal["all"] | None): List of exception hooks guaranteed to
            execute before the resulting exception hook. Defaults to an empty list.
        condition (Callable[[Exception], bool] | None): An optional predicate function
            to determine whether an exception should be processed by the hook.

    Returns:
    -------
        Callable: The decorator function.

    """
    if condition is not None and not callable(condition):
        raise ValueError(
            f"Invalid condition for exception hook: '{condition}'. "
            "Must be a callable predicate or None."
        )

    def wrapper(func: NamedCallable) -> ExceptionHook:
        return ExceptionHook(
            label=label,
            func=func,
            before=before,
            after=after,
            condition=condition,
        )

    return wrapper