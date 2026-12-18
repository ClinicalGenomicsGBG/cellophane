"""Tests for the data module."""

from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from typing import ClassVar

import dill
from attrs import define, field
from pytest import fixture, mark, param, raises

from cellophane import data

LIB = Path(__file__).parent / "lib"



@define(init=False, slots=False)
class Dummy(data.Container):
    a: int = field(default=1337)
    x: data.Container | None = field(default=None)

    @a.validator  # ty: ignore[unresolved-attribute]
    def _validate_a(self, attribute: str, value: int) -> None:
        if isinstance(value, int) and value > 9000:
            raise ValueError("It's over 9000!")


class Test_Container:
    @staticmethod
    def test_init() -> None:
        _container = data.Container(a=1337)
        assert _container.__data__ == {"a": 1337}

    @staticmethod
    def test_setitem_getitem() -> None:
        _container = data.Container()
        _container["a"] = 1337
        _container["b", "c"] = 1338
        _container["d"] = {"e": 1339}
        assert _container["a"] == 1337
        assert _container["b", "c"] == 1338
        assert _container["d", "e"] == 1339

        with raises(TypeError):
            _container[1337] = 1337  # ty: ignore[invalid-assignment]

        with raises(TypeError):
            _container[1337]  # ty: ignore[invalid-argument-type]

    def test_setitem_attr(self) -> None:
        _dummy = Dummy()
        _dummy["a"] = 42
        assert _dummy.a == 42

    @staticmethod
    def test_setattr_getattr() -> None:
        _container = data.Container()
        _container.a = 1337
        assert _container.a == 1337
        assert raises(AttributeError, lambda: _container.b)

    @staticmethod
    def test_deepcopy() -> None:
        _dummy = Dummy(a={"b": 1338})
        _dummy_ref = _dummy
        _dummy_copy = deepcopy(_dummy)

        assert _dummy_ref == _dummy
        assert _dummy_copy == _dummy

        assert _dummy_ref is _dummy
        assert _dummy_copy is not _dummy

        assert _dummy_ref.a is _dummy.a
        assert _dummy_copy.a is not _dummy.a

    @staticmethod
    def test_as_dict() -> None:
        _container = data.Container(a={"b": 1337})
        _container.a.f = 1338
        _container.c = 1339
        assert data.as_dict(_container) == {"a": {"b": 1337, "f": 1338}, "c": 1339}

    @staticmethod
    def test_contains() -> None:
        _dummy = Dummy(x={"y": 1338})
        assert "a" in _dummy
        assert _dummy.x is not None and "y" in _dummy.x
        assert "z" not in _dummy

    @staticmethod
    def test_or() -> None:
        _dummy_a = Dummy(b={"c": 1338})
        _dummy_b = Dummy(b={"d": 1339})
        _dummy_a_or_b = _dummy_a | _dummy_b
        assert _dummy_a_or_b == Dummy(b={"c": 1338, "d": 1339})

    @staticmethod
    def test_invalid_or() -> None:
        _dummy_a = Dummy(b={"c": 1338})
        _dummy_b = data.Container(b={"d": 1339})
        with raises(TypeError):
            _dummy_a | _dummy_b


class Test_Sample:
    @staticmethod
    def test_init() -> None:
        _sample = data.Sample(id="a", files=["b"])
        assert _sample.id == "a"
        assert str(_sample) == "a"
        assert _sample.files == [Path("b")]
        assert _sample.processed is False

    @staticmethod
    def test_setitem() -> None:
        @define
        class _SampleSub(data.Sample):
            a: int = 1337

        _sample = _SampleSub(id="a", files=["b"])
        assert _sample.a == 1337
        _sample["a"] = 42
        assert _sample.a == 42

        with raises(KeyError):
            _sample["b"] = 42

    @staticmethod
    def test_and() -> None:
        class _SampleSubA(data.Sample):
            pass

        _sample_a1 = _SampleSubA(id="a1", files=["a1"])
        _sample_a2 = _SampleSubA(id="a2", files=["a2"])
        _sample_a1_2 = deepcopy(_sample_a1)
        _sample_a1_2.files = [Path("a1_2")]

        _sample_a1_merge = _sample_a1 & _sample_a1_2

        assert _sample_a1_merge.files == [Path("a1"), Path("a1_2")]
        with raises(data.MergeSamplesUUIDError):
            _sample_a1 & _sample_a2

    @staticmethod
    def test_pickle() -> None:
        _sample = data.Sample(id="a", files=["b"])
        _pickle = dill.dumps(_sample)
        assert dill.loads(_pickle) == _sample

    @staticmethod
    def test_with_mixins() -> None:
        @define(slots=False)
        class _mixin(data.Sample):
            a: str = "Hello"
            b: str = field(default="World")
            c: int = 1337
            d: ClassVar[int] = 1338

        _sample_class = data.Sample.with_mixins([_mixin])

        assert _sample_class is not data.Samples
        assert _sample_class.d == 1338

        _sample = _sample_class(id="DUMMY", c=1339)

        assert _sample.a == "Hello"
        assert _sample.b == "World"
        assert _sample.c == 1339

    @staticmethod
    def test_slotted_mixin() -> None:
        @define(slots=True)
        class _mixin(data.Sample):
            a: str = "Hello"

        with raises(TypeError):
            data.Sample.with_mixins([_mixin])


class Test_Samples:
    @staticmethod
    @fixture(scope="function")
    def samples() -> data.Samples[data.Sample]:
        return data.Samples(
            [
                data.Sample(id="a", files=["a", "b"]),
                data.Sample(id="a", files=["c", "d"]),
                data.Sample(id="b", files=["e", "f"]),
            ],
        )

    @staticmethod
    @fixture(scope="function")
    def valid_samples(tmp_path: Path) -> data.Samples[data.Sample]:
        (tmp_path / "DUMMY").touch()
        return data.Samples(
            [
                data.Sample(id="a", files=[(tmp_path / "DUMMY")]),
                data.Sample(id="b", files=[(tmp_path / "DUMMY")]),
            ],
        )

    @staticmethod
    def test_init(samples: data.Samples[data.Sample]) -> None:
        assert samples

    @staticmethod
    @mark.parametrize(
        "link,expected_groups",
        [
            param(None, [(0, 1, 2)], id="by_none"),
            param("uuid", [(0,), (1,), (2,)], id="by_uuid"),
            param("id", [(0, 1), (2,)], id="by_id"),
        ],
    )
    def test_split(
        samples: data.Samples[data.Sample],
        link: str | None,
        expected_groups: list[tuple[int, ...]],
    ) -> None:
        _split = [*samples.split(by=link)]

        assert len(_split) == len(expected_groups)
        for (_, group), expected in zip(_split, expected_groups):
            assert group == data.Samples([samples[i] for i in expected])

    @staticmethod
    def test_split_keeps_outputs(tmp_path: Path) -> None:
        config = SimpleNamespace(resultdir=tmp_path / "results")
        samples = data.Samples(
            [
                data.Sample(id="a", files=[]),
                data.Sample(id="b", files=[]),
                data.Sample(id="c", files=[]),
            ],
        )
        for s in samples:
            (tmp_path / f"{s.id}.txt").touch()
        (tmp_path / "shared.txt").touch()
        concrete = data.Output(src=tmp_path / "concrete.txt", dst=tmp_path / "results" / "concrete.txt")
        per_sample = data.OutputGlob("{sample.id}.txt", workdir=tmp_path, config=config, timestamp="DUMMY")
        shared = data.OutputGlob("shared.txt", workdir=tmp_path, config=config, timestamp="DUMMY")
        samples.output |= {concrete, per_sample, shared}

        groups = dict(samples.split(by=lambda sample: 2 if sample.id == "c" else 1))

        for group in groups.values():
            assert group.output.raw == samples.output.raw
            assert all(a is not b for a in group.output.raw for b in samples.output.raw)
        assert {o.src.name for o in groups[1].output} == {"a.txt", "b.txt", "shared.txt", "concrete.txt"}
        assert {o.src.name for o in groups[2].output} == {"c.txt", "shared.txt", "concrete.txt"}

    @staticmethod
    def test_output_glob_scope(tmp_path: Path) -> None:
        config = SimpleNamespace(resultdir=tmp_path / "results")
        samples = data.Samples([data.Sample(id=id_, files=[]) for id_ in ("a", "b", "c")])
        for s in samples:
            (tmp_path / f"{s.id}.txt").touch()

        unscoped = data.OutputGlob("{sample.id}.txt", workdir=tmp_path, config=config, timestamp="DUMMY")
        scoped = data.OutputGlob(
            "{sample.id}.txt",
            workdir=tmp_path,
            config=config,
            timestamp="DUMMY",
            scope={samples[0].uuid, samples[2].uuid},
        )

        assert {o.src.name for o in unscoped.resolve(samples)} == {"a.txt", "b.txt", "c.txt"}
        assert {o.src.name for o in scoped.resolve(samples)} == {"a.txt", "c.txt"}
        assert scoped != unscoped

    @staticmethod
    def test_unique_ids(samples: data.Samples[data.Sample]) -> None:
        assert samples.unique_ids == {"a", "b"}

    @staticmethod
    def test_complete_failed(samples: data.Samples[data.Sample]) -> None:
        assert not samples.complete
        assert not samples.failed
        assert samples.unprocessed == samples

        for s in samples:
            s.processed = True

        assert samples.complete == samples

        samples[1].fail("DUMMY")
        assert samples[1] in samples.failed

    @staticmethod
    def test_with_files(
        samples: data.Samples[data.Sample],
        valid_samples: data.Samples[data.Sample],
    ) -> None:
        assert len(samples.with_files) == 0
        assert len(valid_samples.with_files) == 2

    @staticmethod
    def test_without_files(
        samples: data.Samples[data.Sample],
        valid_samples: data.Samples[data.Sample],
    ) -> None:
        assert len(samples.without_files) == 3
        assert len(valid_samples.without_files) == 0

    @staticmethod
    def test_str(samples: data.Samples[data.Sample]) -> None:
        assert str(samples) == "\n".join([s.id for s in samples])

    @staticmethod
    def test_with_sample_class() -> None:
        class _SampleSub(data.Sample):
            pass

        _samples = data.Samples.with_sample_class(_SampleSub)
        assert _samples is not data.Samples
        assert _samples.sample_class is _SampleSub

    @staticmethod
    def test_with_mixins() -> None:
        class _mixin(data.Samples):
            a: str = "Hello"
            b: str = field(default="World")
            c: int = 1337
            d: ClassVar[int] = 1338

        _samples_class = data.Samples.with_mixins([_mixin])
        assert _samples_class is not data.Samples
        assert _samples_class.d == 1338

        _samples = _samples_class(c=1339)
        assert _samples.a == "Hello"
        assert _samples.b == "World"
        assert _samples.c == 1339

    @staticmethod
    def test_with_mixins_converts_on_setattr() -> None:
        @define(slots=False, init=False)
        class _mixin(data.Samples):
            a: str = "Hello"

        _samples = data.Samples.with_mixins([_mixin])([data.Sample(id="a", files=[])])
        _other = data.Samples([data.Sample(id="b", files=[])])
        _samples.output = _other.output

        assert isinstance(_samples.output, data.output.ResolvedOutputs)
        assert _samples.output._owner is _samples

    @staticmethod
    def test_pickle(samples: data.Samples[data.Sample]) -> None:
        _samples_pickle = dill.dumps(samples)
        _samples_unpickle = dill.loads(_samples_pickle)

        assert samples == _samples_unpickle

    @staticmethod
    def test_getitem_setitem() -> None:
        samples: data.Samples[data.Sample] = data.Samples(
            [
                data.Sample(id="a", files=["a", "b"]),
                data.Sample(id="b", files=["c", "d"]),
            ],
        )
        assert samples[samples[0].uuid] == samples[0]

        sample_c = data.Sample(id="c", files=["e", "f"])
        with raises(KeyError):
            samples[sample_c.uuid]

        sample_c.processed = True
        samples[sample_c.uuid] = sample_c
        assert samples[sample_c.uuid].processed is True

        samples[sample_c.uuid] = sample_c
        assert samples[sample_c.uuid] == sample_c

        sample_d = data.Sample(id="d", files=["g", "h"])
        samples[0] = sample_d
        assert samples[sample_d.uuid] == samples[0] == sample_d

        with raises(TypeError):
            samples["INVALID"] = sample_d  # ty: ignore[invalid-assignment]

        with raises(TypeError):
            samples["INVALID"]  # ty: ignore[invalid-argument-type]

    @staticmethod
    def test_contains() -> None:
        sample_a = data.Sample(id="a", files=["a", "b"])
        sample_b = data.Sample(id="b", files=["c", "d"])
        samples: data.Samples = data.Samples([sample_a, sample_b])

        assert sample_a in samples
        assert sample_b in samples
        assert sample_a.uuid in samples
        assert sample_b.uuid in samples

    @staticmethod
    def test_and() -> None:
        class _SamplesSubA(data.Samples): ...

        _samples_a1: data.Samples = data.Samples(
            [
                data.Sample(id="a1_1", files=["a1_1"]),
                data.Sample(id="a1_2", files=["a1_2"]),
            ],
        )

        _samples_a2: data.Samples = data.Samples(
            [
                data.Sample(id="a2_1", files=["a2_1"]),
                data.Sample(id="a2_2", files=["a2_2"]),
            ],
        )

        assert _samples_a1 & _samples_a2

    @staticmethod
    def test_or() -> None:
        class _SamplesSub(data.Samples): ...

        _sample_a = data.Sample(id="a", files=["a", "b"])
        _sample_b = data.Sample(id="b", files=["c", "d"])
        _sample_c = data.Sample(id="c", files=["e", "f"])

        _samples_1: data.Samples = data.Samples([_sample_a, _sample_b])
        _samples_2: data.Samples = data.Samples([_sample_b, _sample_c])
        _samples_3 = _SamplesSub([_sample_c])

        _samples_1_or_2 = _samples_1 | _samples_2

        assert _samples_1_or_2 == data.Samples([_sample_a, _sample_b, _sample_c])

        with raises(data.MergeSamplesTypeError):
            _samples_1 | _samples_3
