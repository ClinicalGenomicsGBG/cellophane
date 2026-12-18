from pytest import mark

from cellophane.testing import BaseTest, Invocation, literal


class Test_hooks(BaseTest):
    args = ["--workdir out"]

    @mark.override(
        args=[*args, "--samples_file samples.yaml"],
        structure={
            "modules/a.py": """
                from cellophane import Sample, Samples, runner, post_hook, pre_hook
                from attrs import define, field

                @define(slots=False, init=False)
                class SampleMixin(Sample):
                    group: str | None = None
                    var: list[str] = field(factory=list)

                    @Sample.merge.register("var")
                    @staticmethod
                    def merge_var(this: list[str], that: list[str]):
                        return [*this, *that]

                @define(slots=False, init=False)
                class SamplesMixin(Samples):
                    var: list[str] = field(factory=list)

                    @Samples.merge.register("var")
                    @staticmethod
                    def merge_var(this: list[str], that: list[str]):
                        return [*this, *that]


                @runner(split_by="group")
                def runner_a(samples, logger, **_):
                    tag = "runner_a"
                    samples.var.append(tag)

                    for sample in samples:
                        sample.var.append(tag)
                        if sample.files[0].read_text() == "FAIL":
                            sample.fail("DUMMY FAIL")
                    return samples

                @runner(split_by="group")
                def runner_b(samples, logger, **_):
                    tag = "runner_b"
                    samples.var.append(tag)
                    logger.info(f"{tag}: {sorted(samples.unique_ids)}")
                    for sample in samples:
                        sample.var.append(tag)
                    return samples

                def hook_factory(tag):
                    def _hook(samples, logger, **_):
                        samples.var.append(tag)
                        logger.info(f"{tag}: {sorted(samples.unique_ids)}")
                        for sample in samples:
                            sample.var.append(tag)
                        return samples
                    _hook.__name__ = tag
                    return _hook

                @pre_hook(before="all")
                def setup_hook(samples, logger, **_):
                    for sample in samples:
                        if sample.id == "fail_early":
                            sample.fail("EARLY FAIL")
                    return samples

                pre = pre_hook()(hook_factory("pre"))
                pre_always = pre_hook(condition="always")(hook_factory("pre_always"))
                pre_unprocessed = pre_hook(condition="unprocessed")(hook_factory("pre_unprocessed"))
                pre_failed = pre_hook(condition="failed")(hook_factory("pre_failed"))
                post_always = post_hook(condition="always")(hook_factory("post_always"))
                post_complete = post_hook(condition="complete")(hook_factory("post_complete"))
                post_failed = post_hook(condition="failed")(hook_factory("post_failed"))
                pre_per_runner = pre_hook(per="runner")(hook_factory("pre_per_runner"))
                post_per_runner_always = post_hook(per="runner", condition="always")(hook_factory("post_per_runner_always"))
                post_per_runner_complete = post_hook(per="runner", condition="complete")(hook_factory("post_per_runner_complete"))
                post_per_runner_fail  = post_hook(per="runner", condition="failed")(hook_factory("post_per_runner_failed"))
                post_per_sample_always = post_hook(per="sample", condition="always")(hook_factory("post_per_sample_always"))
                post_per_sample_complete  = post_hook(per="sample", condition="complete")(hook_factory("post_per_sample_complete"))
                post_per_sample_failed = post_hook(per="sample", condition="failed")(hook_factory("post_per_sample_failed"))

                @post_hook(after="all")
                def log_var(samples, logger, **_):
                    logger.info(f"SAMPLES VAR: {samples.var}")
                    for sample in samples:
                        logger.info(f"SAMPLE VAR - {sample.id}: {sample.var}")
                    return samples
            """,
            "samples.yaml": """
                - id: fail_early
                  files:
                  - input/fail.txt
                - id: pass_x_a
                  group: x
                  files:
                  - input/pass.txt
                - id: pass_x_b
                  group: x
                  files:
                  - input/pass.txt
                - id: pass_y_c
                  group: y
                  files:
                  - input/pass.txt
                - id: fail_x_a
                  group: x
                  files:
                  - input/fail.txt
                - id: fail_y_b
                  group: y
                  files:
                  - input/fail.txt
                - id: fail_y_c
                  group: y
                  files:
                  - input/fail.txt
            """,
            "input/pass.txt": "PASS",
            "input/fail.txt": "FAIL",
        },
    )
    def test_hooks(self, invocation: Invocation) -> None:
        assert invocation.logs == literal(
            "Running pre hook",
            "Running pre_always hook",
            "Running pre_unprocessed hook",
            "Running pre_failed hook",
            "Running post_always hook",
            "Running post_failed hook",
            "Running post_complete hook",
            "Running pre_per_runner hook",
            "Running post_per_runner_always hook",
            "pre: ['fail_early', 'fail_x_a', 'fail_y_b', 'fail_y_c', 'pass_x_a', 'pass_x_b', 'pass_y_c']",
            "pre_always: ['fail_early', 'fail_x_a', 'fail_y_b', 'fail_y_c', 'pass_x_a', 'pass_x_b', 'pass_y_c']",
            "pre_unprocessed: ['fail_x_a', 'fail_y_b', 'fail_y_c', 'pass_x_a', 'pass_x_b', 'pass_y_c']",
            "pre_failed: ['fail_early']",
            "pre_per_runner: ['fail_x_a', 'pass_x_a', 'pass_x_b']",
            "pre_per_runner: ['fail_y_b', 'fail_y_c', 'pass_y_c']",
            "post_per_runner_always: ['fail_x_a', 'pass_x_a', 'pass_x_b']",
            "post_per_runner_always: ['fail_y_b', 'fail_y_c', 'pass_y_c']",
            "post_per_runner_complete: ['pass_x_a', 'pass_x_b']",
            "post_per_runner_complete: ['pass_y_c']",
            "post_per_runner_failed: ['fail_x_a']",
            "post_per_runner_failed: ['fail_y_b', 'fail_y_c']",
            "post_per_sample_always: ['pass_x_a']",
            "post_per_sample_always: ['pass_x_b']",
            "post_per_sample_always: ['pass_y_c']",
            "post_per_sample_always: ['fail_x_a']",
            "post_per_sample_always: ['fail_y_b']",
            "post_per_sample_always: ['fail_y_c']",
            "post_per_sample_complete: ['pass_x_a']",
            "post_per_sample_complete: ['pass_x_b']",
            "post_per_sample_complete: ['pass_y_c']",
            "post_per_sample_failed: ['fail_x_a']",
            "post_per_sample_failed: ['fail_y_b']",
            "post_per_sample_failed: ['fail_y_c']",
            "post_failed: ['fail_early', 'fail_x_a', 'fail_y_b', 'fail_y_c']",
            "post_complete: ['pass_x_a', 'pass_x_b', 'pass_y_c']",
            "post_always: ['fail_early', 'fail_x_a', 'fail_y_b', 'fail_y_c', 'pass_x_a', 'pass_x_b', 'pass_y_c']",
        )

    @mark.override(
        args=[*args, "--samples_file samples.yaml"],
        structure={
            "samples.yaml": """
                - id: a
                  files:
                  - input/dummy.txt
                - id: b
                  files:
                  - input/dummy.txt
                - id: c
                  files:
                  - input/dummy.txt
                - id: d
                  files:
                  - input/dummy.txt
            """,
            "input/dummy.txt": "INPUT_DUMMY",

            "modules/a.py": """
                from cellophane import pre_hook, post_hook, runner, Sample, Samples

                FIELDS = ("a", "b", "c", "d", "e", "f")

                class MySample(Sample):
                    a: str = "DEFAULT"
                    b: str = "DEFAULT"
                    c: str = "DEFAULT"
                    d: str = "DEFAULT"
                    e: str = "DEFAULT"
                    f: str = "DEFAULT"

                class MySamples(Samples):
                    a: str = "DEFAULT"
                    b: str = "DEFAULT"
                    c: str = "DEFAULT"
                    d: str = "DEFAULT"
                    e: str = "DEFAULT"
                    f: str = "DEFAULT"

                def merge(this, other):
                    merged = "_".join(sorted({str(this), str(other)}))
                    return f"MERGED_{merged}"

                for field in FIELDS:
                    Sample.merge.register(field)(merge)
                    Samples.merge.register(field)(merge)

                def factory(field, value):
                    def hook(samples, logger, **_):
                        setattr(samples, field, value)
                        for sample in samples:
                            setattr(sample, field, value)
                        return samples
                    return hook

                per_session_pre = pre_hook(per="session")(factory("a", "PER_SESSION_PRE"))
                per_runner_pre = pre_hook(per="runner")(factory("b", "PER_RUNNER_PRE"))
                runner_a = runner()(factory("c", "RUNNER_A"))
                runner_b = runner()(factory("c", "RUNNER_B"))
                per_runner_post = post_hook(per="runner")(factory("d", "PER_RUNNER_POST"))
                per_sample_post = post_hook(per="sample")(factory("e", "PER_SAMPLE_POST"))
                per_session_post = post_hook(per="session")(factory("f", "PER_SESSION_POST"))

                @post_hook(after="all")
                def post_hook_results(samples, logger, **_):
                    for field in FIELDS:
                        logger.critical(f"SAMPLES FIELD {field}: {getattr(samples, field)}")
                        for sample in samples:
                            logger.critical(f"SAMPLE {sample.id} FIELD {field}: {getattr(sample, field)}")

            """
        }
    )
    def test_post_hook_per_runner(self, invocation: Invocation) -> None:
        assert invocation.logs == literal(
            "SAMPLES FIELD a: MERGED_PER_SESSION_PRE",
            "SAMPLES FIELD b: MERGED_PER_RUNNER_PRE",
            "SAMPLES FIELD c: MERGED_RUNNER_A_RUNNER_B",
            "SAMPLES FIELD d: MERGED_PER_RUNNER_POST",
            "SAMPLES FIELD e: PER_SAMPLE_POST",
            "SAMPLES FIELD f: PER_SESSION_POST",
            *(
                line for s in ("a", "b", "c", "d") for line in (
                    f"SAMPLE {s} FIELD a: MERGED_PER_SESSION_PRE",
                    f"SAMPLE {s} FIELD b: MERGED_PER_RUNNER_PRE",
                    f"SAMPLE {s} FIELD c: MERGED_RUNNER_A_RUNNER_B",
                    f"SAMPLE {s} FIELD d: MERGED_PER_RUNNER_POST",
                    f"SAMPLE {s} FIELD e: PER_SAMPLE_POST",
                    f"SAMPLE {s} FIELD f: PER_SESSION_POST",
                )
            )
        )

    @mark.override(
        args=[*args, "--samples_file samples.yaml"],
        structure={
            "samples.yaml": """
                - id: a
                  files:
                  - input/a.txt
                - id: b
                  files:
                  - input/b.txt
            """,
            "input/a.txt": "INPUT_A",
            "input/b.txt": "INPUT_B",

            "modules/a.py": """
                from cellophane import pre_hook
                @pre_hook(before="all")
                def setup_hook(samples, logger, **_):
                    samples[0].fail("DUMMY")
                    return samples

                @pre_hook()
                def default_pre_hook(samples, logger, **_):
                    logger.info(f"Default hook executed for {[s.id for s in samples]}")


                @pre_hook(condition="unprocessed")
                def unprocessed_pre_hook(samples, logger, **_):
                    logger.info(f"Unprocessed hook executed for {[s.id for s in samples]}")

                @pre_hook(condition="failed")
                def failed_pre_hook(samples, logger, **_):
                    logger.info(f"Failed hook executed for {[s.id for s in samples]}")
                @pre_hook(condition="always")
                def always_pre_hook(samples, logger, **_):
                    logger.info(f"Always hook executed for {[s.id for s in samples]}")
            """
        }
    )
    def test_conditional_pre_hook(self, invocation: Invocation) -> None:
        assert invocation.logs == literal(
            "Default hook executed for ['a', 'b']",
            "Unprocessed hook executed for ['b']",
            "Failed hook executed for ['a']",
            "Always hook executed for ['a', 'b']",
        )

    @mark.override(
        args=[*args, "--samples_file samples.yaml"],
        structure={
            "samples.yaml": """
                - id: x_1
                  a: x
                  files:
                  - input/DUMMY.txt
                - id: x_2
                  a: x
                  files:
                  - input/DUMMY.txt
                - id: x_3
                  a: x
                  files:
                  - input/DUMMY.txt
                - id: y_1
                  a: y
                  files:
                  - input/DUMMY.txt
                - id: y_2
                  a: y
                  files:
                  - input/DUMMY.txt
                - id: y_3
                  a: y
                  files:
                  - input/DUMMY.txt
            """,
            "input/DUMMY.txt": "DUMMY",
            "schema.yaml": """
                type: object
                properties:
                    foo:
                        type: string
                        default: x
            """,

            "modules/a.py": """
                from cellophane import pre_hook, post_hook, Samples, Sample

                class TestSamples(Samples):
                    foo: str = "y"

                class TestSample(Sample):
                    a: str | None = None

                @pre_hook(condition=lambda sample: sample.a == "x")
                def pre_hook_x(samples, logger, **_):
                    logger.info(f"pre_hook_x executed for {[s.id for s in samples]}")

                @pre_hook(condition=lambda sample: sample.a == "y")
                def pre_hook_y(samples, logger, **_):
                    logger.info(f"pre_hook_y executed for {[s.id for s in samples]}")

                @pre_hook(condition=lambda sample, config: sample.a == config.foo)
                def pre_hook_config(samples, logger, **_):
                    logger.info(f"pre_hook_config executed for {[s.id for s in samples]}")

                @pre_hook(condition=lambda sample, samples: sample.a == samples.foo)
                def pre_hook_samples(samples, logger, **_):
                    logger.info(f"pre_hook_samples executed for {[s.id for s in samples]}")

                @pre_hook(condition=lambda: True)
                def pre_hook_true(samples, logger, **_):
                    logger.info(f"pre_hook_true executed for {[s.id for s in samples]}")

                @pre_hook(condition=lambda: False)
                def pre_hook_false(samples, logger, **_):
                    logger.info(f"pre_hook_false executed for {[s.id for s in samples]}")


                @post_hook(condition=lambda sample: sample.a == "x")
                def post_hook_x(samples, logger, **_):
                    logger.info(f"post_hook_x executed for {[s.id for s in samples]}")

                @post_hook(condition=lambda sample: sample.a == "y")
                def post_hook_y(samples, logger, **_):
                    logger.info(f"post_hook_y executed for {[s.id for s in samples]}")

                @post_hook(condition=lambda sample, config: sample.a == config.foo)
                def post_hook_config(samples, logger, **_):
                    logger.info(f"post_hook_config executed for {[s.id for s in samples]}")

                @post_hook(condition=lambda sample, samples: sample.a == samples.foo)
                def post_hook_samples(samples, logger, **_):
                    logger.info(f"post_hook_samples executed for {[s.id for s in samples]}")

                @pre_hook(condition=lambda: True)
                def pre_hook_true(samples, logger, **_):
                    logger.info(f"pre_hook_true executed for {[s.id for s in samples]}")

                @post_hook(condition=lambda: False)
                def post_hook_false(samples, logger, **_):
                    logger.info(f"post_hook_false executed for {[s.id for s in samples]}")
            """
        }
    )
    def test_predicate_pre_post_hooks(self, invocation: Invocation) -> None:
        assert invocation.logs == literal(
            "pre_hook_x executed for ['x_1', 'x_2', 'x_3']",
            "pre_hook_y executed for ['y_1', 'y_2', 'y_3']",
            "pre_hook_config executed for ['x_1', 'x_2', 'x_3']",
            "pre_hook_samples executed for ['y_1', 'y_2', 'y_3']",
            "pre_hook_true executed for ['x_1', 'x_2', 'x_3', 'y_1', 'y_2', 'y_3']",
            "No samples satisfy condition for pre-hook 'pre_hook_false', skipping",
            "post_hook_x executed for ['x_1', 'x_2', 'x_3']",
            "post_hook_y executed for ['y_1', 'y_2', 'y_3']",
            "post_hook_config executed for ['x_1', 'x_2', 'x_3']",
            "post_hook_samples executed for ['y_1', 'y_2', 'y_3']",
            "pre_hook_true executed for ['x_1', 'x_2', 'x_3', 'y_1', 'y_2', 'y_3']",
            "No samples satisfy condition for post-hook 'post_hook_false', skipping",

        )


    @mark.override(
        structure={
            "schema.yaml": """
                type: object
                properties:
                    foo:
                        type: string
                        default: x
            """,
            "modules/a.py": """
                from cellophane import pre_hook, post_hook, Samples, Sample

                def _throw_exception():
                    raise Exception("DUMMY")

                @pre_hook(condition=lambda config: config.foo == "x")
                def pre_hook_config(samples, logger, **_):
                    logger.info(f"pre_hook_config executed")

                @pre_hook(condition=lambda: True)
                def pre_hook_true(samples, logger, **_):
                    logger.info(f"pre_hook_true executed")

                @pre_hook(condition=lambda: False)
                def pre_hook_false(samples, logger, **_):
                    logger.info(f"pre_hook_false executed")

                @pre_hook(condition=_throw_exception)
                def pre_hook_exception(samples, logger, **_):
                    logger.info(f"pre_hook_exception executed")

                @post_hook(condition=lambda config: config.foo == "x")
                def post_hook_config(samples, logger, **_):
                    logger.info(f"post_hook_config executed")

                @post_hook(condition=lambda: True)
                def post_hook_true(samples, logger, **_):
                    logger.info(f"post_hook_true executed")

                @post_hook(condition=lambda: False)
                def post_hook_false(samples, logger, **_):
                    logger.info(f"post_hook_false executed")

                @post_hook(condition=_throw_exception)
                def post_hook_exception(samples, logger, **_):
                    logger.info(f"post_hook_exception executed")
            """
        }
    )
    def test_predicate_pre_post_hooks_no_samples(self, invocation: Invocation) -> None:
        assert invocation.exit_code == 0
        assert invocation.logs == literal(
            "pre_hook_config executed",
            "pre_hook_true executed",
            "No samples satisfy condition for pre-hook 'pre_hook_false', skipping",
            "No samples satisfy condition for pre-hook 'pre_hook_exception', skipping",
            "post_hook_config executed",
            "post_hook_true executed",
            "No samples satisfy condition for post-hook 'post_hook_false', skipping",
            "No samples satisfy condition for post-hook 'post_hook_exception', skipping",
            "Predicate function '_throw_exception' raised an exception: Exception('DUMMY')",
        )
        assert invocation.logs != literal(
            "No samples satisfy condition for pre-hook 'pre_hook_config', skipping",
            "No samples satisfy condition for post-hook 'post_hook_config', skipping",
            "pre_hook_false executed",
            "post_hook_false executed",
            "pre_hook_exception executed",
            "post_hook_exception executed",
        )


    @mark.override(
        args=[*args, "--foo x", "--bar DUMMY"],
        structure={
            "schema.yaml": """
                type: object
                properties:
                    foo:
                        type: string
                    bar:
                        type: string
            """,
            "modules/a.py": """
                from cellophane import exception_hook, pre_hook

                class MyException(Exception): ...

                @pre_hook()
                def throw_exception(**_):
                    raise MyException("DUMMY")

                @exception_hook(condition=lambda: False)
                def exception_hook_false(logger, **_):
                    logger.info("exception_hook_false executed")

                @exception_hook(condition=lambda: True)
                def exception_hook_true(logger, **_):
                    logger.info("exception_hook_true executed")

                @exception_hook(condition=lambda config: config.foo == "x")
                def exception_hook_config_true(logger, **_):
                    logger.info("exception_hook_config_true executed")

                @exception_hook(condition=lambda config: config.foo == "y")
                def exception_hook_config_false(logger, **_):
                    logger.info("exception_hook_config_false executed")

                @exception_hook(condition=lambda exception: isinstance(exception, MyException))
                def exception_hook_exception_class(logger, **_):
                    logger.info("exception_hook_exception_class executed")

                @exception_hook(condition=lambda exception, config: config.bar in exception.args)
                def exception_hook_exception_complex(logger, **_):
                    logger.info("exception_hook_exception_complex executed")
            """
        },
    )
    def test_exception_hook_predicate(self, invocation: Invocation) -> None:
        assert invocation.exit_code == 0
        assert invocation.logs == literal(
            "Exception MyException('DUMMY') does not satisfy condition for exception hook 'exception_hook_config_false', skipping",
            "Exception MyException('DUMMY') does not satisfy condition for exception hook 'exception_hook_false', skipping",
            "exception_hook_true executed",
            "exception_hook_config_true executed",
            "exception_hook_exception_class executed",
            "exception_hook_exception_complex executed",
        )
        assert invocation.logs != literal(
            "exception_hook_false executed",
            "exception_hook_config_false executed",
        )


    @mark.override(
        structure={
            "modules/a.py": """
                from cellophane import exception_hook

                @exception_hook()
                def exception_hook_cellophane_main(exception, logger, **_):
                    logger.info(f"Exception hook got exception: {exception}")
            """
        },
        mocks={
            "cellophane.cellophane._main": {
                "side_effect": Exception("DUMMY")
            }
        },
    )
    def test_exception_hook_cellophane_main(self, invocation: Invocation) -> None:
        assert invocation.logs == literal("Exception hook got exception: DUMMY")


    @mark.override(
        args=[*args, "--samples_file samples.yaml"],
        structure={
            "samples.yaml": """
                - id: a
                  files:
                  - input/a.txt
                - id: b
                  files:
                  - input/b.txt
            """,
            "input/a.txt": "INPUT_A",
            "input/b.txt": "INPUT_B",
            "modules/a.py": """
                from cellophane import exception_hook, runner, Samples

                class SampleMixin(Samples):
                    foo: str = "foo"

                @Samples.merge.register("foo")
                def merge_foo(this, that):
                    raise Exception("DUMMY")

                @runner()
                def runner_a(samples, **_):
                    return samples

                @runner()
                def runner_b(samples, **_):
                    return samples

                @exception_hook()
                def exception_hook_runner(exception, logger, **_):
                    logger.info(f"Exception hook got exception: {exception!r}")
            """
        }
    )
    def test_exception_hook_samples_merge(self, invocation: Invocation) -> None:
        assert invocation.logs == literal(
            'Unhandled exception when merging samples: Exception(\'DUMMY\')',
            'Exception hook got exception: MergeSamplesError("Unhandled exception when merging samples: Exception(\'DUMMY\')")'
        )


    @mark.override(
        args=[*args, "--samples_file samples.yaml"],
        mocks={
            "cellophane.cleanup.cleanup.Cleaner.__and__": {
                "side_effect": Exception("DUMMY")
            }
        },
        structure={
            "samples.yaml": """
                - id: a
                  files:
                  - input/a.txt
                - id: b
                  files:
                  - input/b.txt
            """,
            "input/a.txt": "INPUT_A",
            "input/b.txt": "INPUT_B",
            "modules/a.py": """
                from cellophane import exception_hook, runner

                @runner()
                def runner_a(samples, **_):
                    return samples

                @runner()
                def runner_b(samples, **_):
                    return samples

                @exception_hook()
                def exception_hook_runner(exception, logger, **_):
                    logger.info(f"Exception hook got exception: {exception!r}")
            """
        }
    )
    def test_exception_hook_cleaner_merge(self, invocation: Invocation) -> None:
        assert invocation.logs == literal(
            'Unhandled exception when merging cleaners: Exception(\'DUMMY\')',
            'Exception hook got exception: MergeCleanersError("Unhandled exception when merging cleaners: Exception(\'DUMMY\')")'
        )

    @mark.override(
        args=[*args, "--samples_file samples.yaml"],
        mocks={
            "cellophane.modules.dispatcher.WorkerPool.apply_async": {
                "side_effect": Exception("DUMMY")
            }
        },
        structure={
            "samples.yaml": """
                - id: a
                  files:
                  - input/a.txt
            """,
            "input/a.txt": "INPUT_A",
            "modules/a.py": """
                from cellophane import exception_hook, runner

                @runner()
                def runner_a(samples, **_):
                    return samples

                @exception_hook()
                def exception_hook_runner(exception, logger, **_):
                    logger.info(f"Exception hook got exception: {exception!r}")
            """
        }
    )
    def test_exception_hook_start_runners(self, invocation: Invocation) -> None:
        assert invocation.logs == literal(
            'Unhandled exception when starting runners: Exception(\'DUMMY\')',
            'Exception hook got exception: Exception(\'DUMMY\')'
        )


    @mark.override(
        args=[*args, "--samples_file samples.yaml"],
        structure={
            "samples.yaml": """
                - id: a
                  files:
                  - input/a.txt
                - id: b
                  files:
                  - input/b.txt
            """,
            "input/a.txt": "INPUT_A",
            "input/b.txt": "INPUT_B",
            "modules/a.py": """
                from cellophane import exception_hook, runner

                @runner()
                def runner_(samples, **_):
                    raise Exception("DUMMY")

                @exception_hook()
                def exception_hook_runner(exception, logger, **_):
                    logger.info(f"Exception hook got exception: {exception!r}")
            """
        }
    )
    def test_exception_hook_runner(self, invocation: Invocation) -> None:
        assert invocation.logs == literal(
            "Unhandled exception in runner 'runner_': Exception('DUMMY')",
            "Exception hook got exception: Exception('DUMMY')"
        )


    @mark.override(
        args=[*args, "--samples_file samples.yaml"],
        structure={
            "samples.yaml": """
                - id: a
                  files:
                  - input/a.txt
                - id: b
                  files:
                  - input/b.txt
            """,
            "input/a.txt": "INPUT_A",
            "input/b.txt": "INPUT_B",
            "modules/a.py": """
                from cellophane import exception_hook, pre_hook

                @pre_hook()
                def pre_hook_(samples, **_):
                    raise Exception("DUMMY")

                @exception_hook()
                def exception_hook_runner(exception, logger, **_):
                    logger.info(f"Exception hook got exception: {exception!r}")
            """
        }
    )
    def test_exception_hook_pre_hook(self, invocation: Invocation) -> None:
        assert invocation.logs == literal(
            "Unhandled exception in pre hook 'pre_hook_': Exception('DUMMY')",
            "Exception hook got exception: Exception('DUMMY')"
        )

    @mark.override(
        args=[*args, "--samples_file samples.yaml"],
        structure={
            "samples.yaml": """
                - id: a
                  files:
                  - input/a.txt
                - id: b
                  files:
                  - input/b.txt
            """,
            "input/a.txt": "INPUT_A",
            "input/b.txt": "INPUT_B",
            "modules/a.py": """
                from cellophane import exception_hook, post_hook

                @post_hook()
                def post_hook_(samples, **_):
                    raise Exception("DUMMY")

                @exception_hook()
                def exception_hook_runner(exception, logger, **_):
                    logger.info(f"Exception hook got exception: {exception!r}")
            """
        }
    )
    def test_exception_hook_post_hook(self, invocation: Invocation) -> None:
        assert invocation.logs == literal(
            "Unhandled exception in post hook 'post_hook_': Exception('DUMMY')",
            "Exception hook got exception: Exception('DUMMY')"
        )


    @mark.override(
        args=[*args, "--samples_file samples.yaml"],
        structure={
            "samples.yaml": """
                - id: a
                  files:
                  - input/a.txt
                - id: b
                  files:
                  - input/b.txt
            """,
            "input/a.txt": "INPUT_A",
            "input/b.txt": "INPUT_B",
            "modules/a.py": """
                from cellophane import exception_hook, pre_hook

                @pre_hook()
                def pre_hook_(samples, **_):
                    raise Exception("PRE HOOK")

                @exception_hook()
                def exception_hook_(exception, logger, **_):
                    logger.info(f"Exception hook got exception: {exception!r}")
                    raise Exception("EXCEPTION HOOK")
            """
        }
    )
    def test_exception_hook_exception(self, invocation: Invocation) -> None:
        assert invocation.logs == literal(
            "Unhandled exception in pre hook 'pre_hook_': Exception('PRE HOOK')",
            "Exception hook got exception: Exception('PRE HOOK')",
            "Unhandled exception in exception hook 'exception_hook_': Exception('EXCEPTION HOOK')",
        )

    @mark.override(
        args=[*args, "--samples_file samples.yaml"],
        structure={
            "samples.yaml": """
                - id: a
                  files:
                  - input/a.txt
                - id: b
                  files:
                  - input/b.txt
            """,
            "input/a.txt": "INPUT_A",
            "input/b.txt": "INPUT_B",
            "modules/a.py": """
                from cellophane import exception_hook, pre_hook

                @pre_hook()
                def pre_hook_(samples, executor, **_):
                    executor.submit("INVALID", wait=True, name="DUMMY")

                @exception_hook()
                def exception_hook_(exception, logger, **_):
                    logger.info(f"Exception hook got exception: {exception!r}")
            """
        }
    )
    def test_exception_hook_executor(self, invocation: Invocation) -> None:
        assert invocation.logs == literal(
            "Unhandled exception in subprocess job 'DUMMY'",
            "Exception hook got exception: SystemExit(1)",
        )


    @mark.override(
        structure={
            "modules/a.py": """
                from cellophane import pre_hook, Samples

                class TestSamples(Samples):
                    executed = set()

                    @property
                    def not_executed(self):
                        return {
                            "a",
                            "before_all_a",
                            "before_all_after_a",
                            "before_x",
                            "before_xy",
                            "x",
                            "y",
                            "after_x_before_y",
                            "after_x",
                            "after_xy",
                            "after_all_before_b",
                            "after_all_b",
                            "b",
                        } - self.executed

                def hook_info(samples, msg=None):
                    return "".join(
                        (
                            (f"{msg}\\n" if msg else ""),
                            f"Executed: {', '.join(samples.executed)}\\n",
                            f"Not executed: {', '.join(samples.not_executed)}\\n",
                        )
                    )

                @pre_hook(before="all")
                def a(samples, logger, **_):
                    assert "before_all_a" in samples.executed, hook_info(samples, msg="Expected before_all_a to be executed")
                    assert "before_all_after_a" in samples.not_executed, hook_info(samples, msg="Expected before_all_after_a to not be executed")
                    samples.executed.add("a")

                @pre_hook(before=["all", "a"])
                def before_all_a(samples, logger, **_):
                    assert not samples.executed, hook_info(samples, msg="Expected no hooks to be executed")
                    samples.executed.add("before_all_a")

                @pre_hook(before="all", after="a")
                def before_all_after_a(samples, logger, **_):
                    assert "a" in samples.executed, hook_info(samples, msg="Expected 'a' to be executed")
                    samples.executed.add("before_all_after_a")

                @pre_hook(before="x")
                def before_x(samples, logger, **_):
                    assert "x" in samples.not_executed, hook_info(samples, msg="Expected 'x' to not be executed")
                    samples.executed.add("before_x")

                @pre_hook(before=["x", "y"])
                def before_xy(samples, logger, **_):
                    samples.executed.add("before_xy")

                @pre_hook()
                def x(samples, logger, **_):
                    samples.executed.add("x")

                @pre_hook()
                def y(samples, logger, **_):
                    samples.executed.add("y")

                @pre_hook(after="x", before="y")
                def after_x_before_y(samples, logger, **_):
                    assert "x" in samples.executed, hook_info(samples, msg="Expected 'x' to be executed")
                    assert "y" not in samples.executed, hook_info(samples, msg="Expected 'y' to not be executed")
                    samples.executed.add("after_x_before_y")

                @pre_hook(after="x")
                def after_x(samples, logger, **_):
                    assert "x" in samples.executed, hook_info(samples, msg="Expected 'x' to be executed")
                    samples.executed.add("after_x")

                @pre_hook(after=["x", "y"])
                def after_xy(samples, logger, **_):
                    assert {"x", "y"} <= samples.executed, hook_info(samples, msg="Expected 'x' and 'y' to be executed")
                    samples.executed.add("after_xy")

                @pre_hook(after="all", before="b")
                def after_all_before_b(samples, logger, **_):
                    assert "b" not in samples.executed, hook_info(samples, msg="Expected 'b' to not be executed")
                    samples.executed.add("after_all_before_b")

                @pre_hook(after=["all", "b"])
                def after_all_b(samples, logger, **_):
                    assert "db" in samples.executed, hook_info(samples, msg="Expected 'b' to be executed")
                    samples.executed.add("after_all_b")

                @pre_hook(after="all")
                def b(samples, logger, **_):
                    samples.executed.add("b")
            """,
        },
    )
    def test_hooks_order(self, invocation: Invocation) -> None:
        assert invocation.logs == literal(
            "Running a hook",
            "Running before_all_a hook",
            "Running before_all_after_a hook",
            "Running before_x hook",
            "Running before_xy hook",
            "Running x hook",
            "Running after_x_before_y hook",
            "Running after_x hook",
            "Running after_xy hook",
            "Running after_all_before_b hook",
            "Running after_all_b hook",
            "Running b hook",
        )

    @mark.override(
        structure={
            "modules/a.py": """
                from cellophane import pre_hook

                class INVALID: ...

                @pre_hook(before=INVALID)
                def a(samples, logger, **_):
                    ...
            """
        },
    )
    def test_invalid_hook_before(self, invocation: Invocation) -> None:
        assert invocation.logs == literal(
            "Unable to import module 'a': ValueError(\"a: before=<class 'modules.a.INVALID'>, after=[]\")"
        )

    @mark.override(
        structure={
            "modules/a.py": """
                from cellophane import pre_hook

                class INVALID: ...

                @pre_hook(after=INVALID)
                def a(samples, logger, **_):
                    ...
            """
        },
    )
    def test_invalid_hook_after(self, invocation: Invocation) -> None:
        assert invocation.logs == literal(
            "Unable to import module 'a': ValueError(\"a: before=[], after=<class 'modules.a.INVALID'>\")"
        )

    @mark.override(
        structure={
            "modules/a.py": """
                from cellophane import pre_hook

                class INVALID: ...

                @pre_hook()
                def return_samples(samples, logger, **_):
                    return samples

                @pre_hook()
                def return_none(samples, logger, **_):
                    ...

                @pre_hook()
                def return_invalid(samples, logger, **_):
                    return INVALID()
            """
        },
    )
    def test_hook_return(self, invocation: Invocation) -> None:
        assert invocation.logs == literal(
            "Unexpected return type <class 'modules.a.INVALID'>",
            "Hook did not return any samples",
        )

    @mark.override(
        args=[*args, "--samples_file samples.yaml"],
        structure={
            "modules/a.py": """
                from cellophane import pre_hook

                @pre_hook()
                def a(samples, logger, **_):
                    raise KeyboardInterrupt()
            """,
            "samples.yaml": """
                - id: a
                  files:
                  - input/a.txt
            """,
            "input/a.txt": "INPUT_A",
        },
    )
    def test_hook_keyboard_interrupt(self, invocation: Invocation) -> None:
        assert invocation.logs == literal(
            "Keyboard interrupt received, failing samples and stopping execution"
        )

    @mark.override(
        args=[*args, "--samples_file samples.yaml"],
        structure={
            "modules/a.py": """
                from cellophane import pre_hook

                @pre_hook()
                def a(samples, logger, **_):
                    raise Exception("BOOM")
            """,
            "samples.yaml": """
                - id: a
                  files:
                  - input/a.txt
            """,
            "input/a.txt": "INPUT_A",
        },
    )
    def test_hook_exception(self, invocation: Invocation) -> None:
        assert invocation.logs == literal("Unhandled exception in pre hook 'a': Exception('BOOM')")

    @mark.override(
        structure={
            "modules/a.py": """
                from cellophane import pre_hook

                @pre_hook(condition="INVALID")
                def a(**_): ...
            """
        },
    )
    def test_pre_hook_invalid_condition(self, invocation: Invocation) -> None:
        assert invocation.logs == literal("Unable to import module 'a': ValueError(\"Invalid condition for pre-hook: 'INVALID'. Must be one of 'always', 'unprocessed', 'failed', or a callable predicate.\")")


    @mark.override(
        structure={
            "modules/a.py": """
                from cellophane import post_hook

                @post_hook(condition="INVALID")
                def a(**_): ...
            """
        },
    )
    def test_post_hook_invalid_condition(self, invocation: Invocation) -> None:
        assert invocation.logs == literal("Unable to import module 'a': ValueError(\"Invalid condition for post-hook: 'INVALID'. Must be one of 'always', 'complete', 'failed', or a callable predicate.\")")


    @mark.override(
        structure={
            "modules/a.py": """
                from cellophane import exception_hook

                @exception_hook(condition="INVALID")
                def a(**_): ...
            """
        },
    )
    def test_exception_hook_invalid_condition(self, invocation: Invocation) -> None:
        assert invocation.logs == literal("Unable to import module 'a': ValueError(\"Invalid condition for exception hook: 'INVALID'. Must be a callable predicate or None.\")")

    @mark.override(
        args=[*args, "--samples_file samples.yaml"],
        structure={
            "modules/a.py": """
                from cellophane import Sample, OutputGlob, runner, pre_hook, post_hook

                class GroupSample(Sample):
                    group: str | None = None

                def factory(label):
                    def hook(samples, config, workdir, logger, **_):
                        rel = workdir.relative_to(config.workdir / config.tag)
                        logger.critical(f"{label}: {rel}")
                        if label.endswith("_runner"):
                            (workdir / f"{label}.txt").write_text(label)
                            samples.output.add(OutputGlob(f"{label}.txt"))
                        return samples
                    return hook

                pre_session = pre_hook(per="session")(factory("pre_session"))
                pre_runner = pre_hook(per="runner")(factory("pre_runner"))
                post_runner = post_hook(per="runner")(factory("post_runner"))
                post_sample = post_hook(per="sample")(factory("post_sample"))

                @runner()
                def runner_a(samples, **_):
                    return samples

                @runner(split_by="group")
                def runner_b(samples, **_):
                    return samples

                @post_hook(per="session", after="all")
                def report(samples, config, logger, **_):
                    base = config.workdir / config.tag
                    for o in sorted(samples.output, key=lambda o: str(o.src)):
                        logger.critical(f"OUTPUT: {o.src.relative_to(base)}")
            """,
            "samples.yaml": """
                - id: a
                  group: x
                  files:
                  - input/a.txt
            """,
            "input/a.txt": "INPUT_A",
        },
    )
    def test_hook_workdir(self, invocation: Invocation) -> None:
        assert invocation.logs == literal(
            "pre_session: .",
            "pre_runner: runner_a",
            "post_runner: runner_a",
            "pre_runner: runner_b/x",
            "post_runner: runner_b/x",
            "post_sample: .",
            "OUTPUT: runner_a/pre_runner.txt",
            "OUTPUT: runner_a/post_runner.txt",
            "OUTPUT: runner_b/x/pre_runner.txt",
            "OUTPUT: runner_b/x/post_runner.txt",
        )
