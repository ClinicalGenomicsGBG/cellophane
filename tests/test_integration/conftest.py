import asyncio
import hashlib
import io
import json
import tarfile
from pathlib import Path

from pytest import TempPathFactory, fixture
from rattler.index import index_fs


def _make_package(
    subdir: Path,
    name: str,
    version: str,
    files: dict[str, tuple[bytes, int]],
    depends: list[str],
    links: dict[str, str] | None = None,
) -> None:
    links = links or {}
    index = {
        "name": name,
        "version": version,
        "build": "0",
        "build_number": 0,
        "depends": depends,
        "noarch": "generic",
        "subdir": "noarch",
        "license": "MIT",
    }
    paths = {"paths_version": 1, "paths": []}
    for path, (content, _) in files.items():
        hash_ = hashlib.sha256(content).hexdigest()
        size_ = len(content)
        paths["paths"].append({"_path": path, "path_type": "hardlink", "sha256": hash_, "size_in_bytes": size_})
    for path, target in links.items():
        paths["paths"].append({"_path": path, "path_type": "softlink", "target": target})
    entries = {
        "info/index.json": (json.dumps(index).encode(), 0o644),
        "info/paths.json": (json.dumps(paths).encode(), 0o644),
        "info/files": ("\n".join([*files, *links]).encode() + b"\n", 0o644),
        **files,
    }
    with tarfile.open(subdir / f"{name}-{version}-0.tar.bz2", "w:bz2") as tar:
        for path, (content, mode) in entries.items():
            info = tarfile.TarInfo(path)
            info.size = len(content)
            info.mode = mode
            tar.addfile(info, io.BytesIO(content))
        for path, target in links.items():
            info = tarfile.TarInfo(path)
            info.type = tarfile.SYMTYPE
            info.linkname = target
            tar.addfile(info)


@fixture(scope="session")
def conda_channel(tmp_path_factory: TempPathFactory) -> Path:
    """Create a local dummy conda channel"""
    channel = tmp_path_factory.mktemp("conda") / "channel"
    noarch = channel / "noarch"
    noarch.mkdir(parents=True)

    _make_package(
        noarch,
        "cellophane-test-dep",
        "1.0",
        files={"share/cellophane-test-dep/marker": (b"marker\n", 0o644)},
        depends=[],
    )
    for version in ("1.0", "2.0"):
        name = "cellophane-test-hello"
        files = {"bin/cellophane-test-hello": (f'#!/bin/sh\necho "hello {version}"\n'.encode(), 0o755)}
        deps = ["cellophane-test-dep"]
        links = {"bin/hello-link": "cellophane-test-hello"}
        _make_package(noarch, name, version, files=files, depends=deps, links=links)

    asyncio.run(index_fs(channel, write_zst=False, write_shards=False))
    return channel
