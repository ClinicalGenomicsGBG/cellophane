from time import gmtime

from pytest import mark

from cellophane.testing import BaseTest, Invocation, literal, regex


class Test_outputs(BaseTest):
    args = ["--workdir out", "--tag DUMMY"]
    mocks = {"cellophane.util.timestamp.localtime": {"new": lambda *_: gmtime(1092587022.0)}}

    @mark.override(
        args=[*args, "--samples_file samples.yaml"],
        structure={

            "modules/a.py": """
                from cellophane import runner, post_hook, output, data
                from shutil import copyfile, copytree

                @post_hook()
                def o(samples, logger, config, **_):
                    logger.info(f"Copying {len(samples.output)} outputs")
                    for o in samples.output:
                        if not o.dst.is_relative_to(config.resultdir):
                            logger.error(f"{o.dst} is not relative to {config.resultdir}")
                        elif not o.src.exists():
                            logger.error(f"{o.src} does not exist")
                        elif o.dst.exists():
                            logger.error(f"{o.dst} already exists")
                        elif o.src.is_file():
                            logger.info(f"Copying {o.src} to {o.dst}")
                            o.dst.parent.mkdir(parents=True, exist_ok=True)
                            copyfile(o.src, o.dst)
                        elif o.src.is_dir():
                            logger.info(f"Copying directory {o.src} to {o.dst}")
                            o.dst.parent.mkdir(parents=True, exist_ok=True)
                            copytree(o.src, o.dst)
                        else:
                            logger.error(f"Unknown output type {o}")


                @runner()
                @output("single.txt")
                @output("sample_{sample.id}.txt")
                @output("missing.txt")
                @output("glob/*.txt", dst_name="invalid_rename.txt")
                @output("single.txt", dst_name="rename.txt")
                @output("glob/*.txt", dst_dir="timestamp_fmt_dir_{timestamp[%H%M%S]}")
                @output("single.txt", dst_name="timestamp_fmt_name_{timestamp[%H%M%S]}.txt")
                @output("glob/*.txt", dst_dir="timestamp_dir_{timestamp}")
                @output("single.txt", dst_name="timestamp_name_{timestamp}.txt")
                @output("overwrite_a.txt", dst_name="overwrite.txt")
                @output("overwrite_b.txt", dst_name="overwrite.txt")
                @output("nested/**/*.txt")
                @output("nested", dst_dir="directory")
                def runner_a(samples, workdir, config, **_):
                    for sample in samples:
                        (workdir / f"sample_{sample.id}.txt").touch()
                    (workdir / "glob").mkdir()
                    (workdir / "glob" / "a.txt").write_text("GLOB_A")
                    (workdir / "glob" / "b.txt").write_text("GLOB_B")
                    (workdir / "nested" / "a").mkdir(parents=True)
                    (workdir / "nested" / "a" / "x.txt").touch()
                    (workdir / "nested" / "a" / "y.txt").touch()
                    (workdir / "nested" / "b").mkdir(parents=True)
                    (workdir / "nested" / "b" / "z.txt").touch()
                    (workdir / "single.txt").write_text("SINGLE")
                    (workdir / "absolute.txt").write_text("ABSOLUTE")
                    (workdir / "relative.txt").write_text("RELATIVE")
                    (workdir / "overwrite_a.txt").write_text("OVERWRITE")
                    (workdir / "overwrite_b.txt").write_text("OVERWRITE")

                    samples.output |= {
                        data.Output(src="I_DO_NOT_EXIST", dst="I_AM_NOT_RELATIVE"),
                        data.Output(src="I_DO_NOT_EXIST", dst=config.resultdir / "somepath"),
                        data.OutputGlob(src=(workdir / "absolute.txt").absolute()),
                        data.OutputGlob(src=(workdir / "relative.txt")),
                        data.OutputGlob(src=(workdir / "single.txt"), dst_dir=config.resultdir.absolute()),
                    }

                    return samples
            """,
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
        }
    )
    def test_outputs(self, invocation: Invocation) -> None:
        assert invocation.logs == literal(
            "Copying 23 outputs",
            "Copying out/DUMMY/runner_a/single.txt to out/results/single.txt",
            "Copying out/DUMMY/runner_a/sample_a.txt to out/results/sample_a.txt",
            "Copying out/DUMMY/runner_a/sample_b.txt to out/results/sample_b.txt",
            "No files matched pattern 'out/DUMMY/runner_a/missing.txt'",
            "Copying out/DUMMY/runner_a/glob/a.txt to out/results/a.txt",
            "Copying out/DUMMY/runner_a/glob/b.txt to out/results/b.txt",
            "Copying out/DUMMY/runner_a/single.txt to out/results/rename.txt",
            "Copying out/DUMMY/runner_a/glob/a.txt to out/results/timestamp_dir_040815-162342/a.txt",
            "Copying out/DUMMY/runner_a/glob/b.txt to out/results/timestamp_dir_040815-162342/b.txt",
            "Copying out/DUMMY/runner_a/glob/a.txt to out/results/timestamp_fmt_dir_162342/a.txt",
            "Copying out/DUMMY/runner_a/glob/b.txt to out/results/timestamp_fmt_dir_162342/b.txt",
            "Copying out/DUMMY/runner_a/single.txt to out/results/timestamp_name_040815-162342.txt",
            "Copying out/DUMMY/runner_a/single.txt to out/results/timestamp_fmt_name_162342.txt",
            "to out/results/overwrite.txt",
            "out/results/overwrite.txt already exists",
            "Copying out/DUMMY/runner_a/nested/a/x.txt to out/results/x.txt",
            "Copying out/DUMMY/runner_a/nested/a/y.txt to out/results/y.txt",
            "Copying out/DUMMY/runner_a/nested/b/z.txt to out/results/z.txt",
            "Copying directory out/DUMMY/runner_a/nested to out/results/directory/nested",
            "Copying out/DUMMY/runner_a/relative.txt to out/results/relative.txt",
            "I_AM_NOT_RELATIVE is not relative to out/results",
            "I_DO_NOT_EXIST does not exist",
        )
        assert invocation.logs == regex(
            r"Copying .*/out/DUMMY/runner_a/absolute\.txt to out/results/absolute\.txt",
            r".*/out/results/single\.txt is not relative to out/results",
        )
        assert invocation.exit_code == 0

    @mark.override(
        args = [*args, "--samples_file", "samples.yaml"],
        structure= {
            "modules/a.py": """
                from cellophane import runner, output, OutputGlob

                @runner()
                @output("a.txt")
                @output("b_*.txt")
                def a(samples, logger, workdir, config, timestamp, **_):
                    c = OutputGlob("c.txt", workdir=workdir, config=config, timestamp=timestamp)
                    samples.output.add(c)
                    logger.info(f"1: Resolved {len(samples.output)} outputs at start")
                    (workdir / "a.txt").touch()
                    (workdir / "b_1.txt").touch()
                    (workdir / "b_2.txt").touch()
                    (workdir / "c.txt").touch()
                    logger.info(f"2: Resolved {len(samples.output)} outputs after touching files")
                    (workdir / "b_2.txt").unlink()
                    logger.info(f"3: Resolved {len(samples.output)} outputs after deleting a file")
                    samples.output.remove(c)
                    logger.info(f"4: Resolved {len(samples.output)} outputs after removing output C")
            """,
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
        }
    )
    def test_output_resolved_on_read(self, invocation: Invocation) -> None:
        assert invocation.logs == literal(
            "1: Resolved 0 outputs at start",
            "2: Resolved 4 outputs after touching files",
            "3: Resolved 3 outputs after deleting a file",
            "4: Resolved 2 outputs after removing output C",
        )

    @mark.override(
        args=[*args, "--samples_file", "samples.yaml"],
        structure={
            "modules/a.py": """
                from cellophane import pre_hook, post_hook, output

                @output("pre.txt")
                @pre_hook()
                def pre_outer(workdir, **_):
                    (workdir / "pre.txt").touch()

                @pre_hook(after="pre_outer")
                @output("pre_inner.txt")
                def pre_inner(workdir, **_):
                    (workdir / "pre_inner.txt").touch()

                @output("post.txt", dst_name="renamed.txt")
                @post_hook(before="report")
                def post_outer(workdir, **_):
                    (workdir / "post.txt").touch()

                @post_hook()
                def report(samples, logger, **_):
                    for o in sorted(samples.output, key=lambda o: o.dst.name):
                        logger.info(f"OUTPUT {o.src.name} -> {o.dst.name}")
            """,
            "samples.yaml": """
                - id: a
                  files:
                  - input/a.txt
            """,
            "input/a.txt": "INPUT_A",
        },
    )
    def test_output_on_hooks(self, invocation: Invocation) -> None:
        assert invocation.logs == literal(
            "OUTPUT pre.txt -> pre.txt",
            "OUTPUT pre_inner.txt -> pre_inner.txt",
            "OUTPUT post.txt -> renamed.txt",
        )
        assert invocation.exit_code == 0

    @mark.override(
        args=[*args, "--samples_file", "samples.yaml"],
        structure={
            "modules/a.py": """
                from cellophane import output, runner

                @runner()
                @output("a.txt")
                def r(workdir, **_):
                    (workdir / "a.txt").touch()
            """,
            "samples.yaml": """
                - id: a
                  files: ["input/a.txt"]
            """,
            "input/a.txt": "INPUT_A",
        },
    )
    def test_missing_outputs_reported(self, invocation: Invocation) -> None:
        assert invocation.logs == literal(
            "One or more outputs were not copied (This should be done by a post-hook)",
        )
        assert invocation.logs == regex(r"Missing output: Output\(src=PosixPath\('out/DUMMY/r/a\.txt'\)")
        assert not any("No files matched" in line for line in invocation.logs)

    @mark.override(
        args=[*args, "--samples_file", "samples.yaml"],
        structure={
            "modules/a.py": """
                from cellophane import output, post_hook, runner

                @runner()
                @output("from_runner.txt")
                @output("removed.txt")
                def r(workdir, **_):
                    (workdir / "from_runner.txt").touch()
                    (workdir / "removed.txt").touch()

                @output("from_always.txt")
                @post_hook(condition="always")
                def h_always(workdir, **_):
                    (workdir / "from_always.txt").touch()

                @output("from_complete.txt")
                @post_hook(condition="complete")
                def h_complete(workdir, **_):
                    (workdir / "from_complete.txt").touch()

                @output("from_predicate.txt")
                @post_hook(condition=lambda sample: True)
                def h_predicate(workdir, **_):
                    (workdir / "from_predicate.txt").touch()

                @post_hook(condition="complete")
                def h_remove(samples, **_):
                    for o in samples.output.raw:
                        if o.src == "removed.txt":
                            samples.output.remove(o)

                @post_hook(after=["h_always", "h_complete", "h_predicate", "h_remove"])
                def report(samples, logger, **_):
                    for o in sorted(samples.output, key=lambda o: o.src.name):
                        logger.info(f"OUTPUT {o.src.name}")
            """,
            "samples.yaml": """
                - id: a
                  files: ["input/a.txt"]
            """,
            "input/a.txt": "INPUT_A",
        },
    )
    def test_output_changes_from_subset_hooks(self, invocation: Invocation) -> None:
        assert invocation.logs == literal(
            "OUTPUT from_always.txt",
            "OUTPUT from_complete.txt",
            "OUTPUT from_predicate.txt",
            "OUTPUT from_runner.txt",
        )
        assert "OUTPUT removed.txt" not in invocation.logs
        assert invocation.exit_code == 0

    @mark.override(
        args=[*args, "--samples_file", "samples.yaml"],
        structure={
            "modules/a.py": """
                from cellophane import Sample, output, post_hook, runner

                class GroupSample(Sample):
                    group: int = 0

                @runner(split_by="group")
                @output("{sample.id}.txt")
                def r(samples, workdir, **_):
                    for sample in samples:
                        (workdir / f"{sample.id}.txt").touch()

                @post_hook()
                def report(samples, logger, **_):
                    for o in sorted(samples.output, key=lambda o: str(o.src)):
                        logger.info(f"OUTPUT {o.src.parent.name}/{o.src.name}")
            """,
            "samples.yaml": """
                - id: a
                  group: 1
                  files: ["input/a.txt"]
                - id: b
                  group: 2
                  files: ["input/a.txt"]
            """,
            "input/a.txt": "INPUT_A",
        },
    )
    def test_split_runner_outputs_scoped_and_kept(self, invocation: Invocation) -> None:
        assert invocation.logs == literal(
            "OUTPUT 1/a.txt",
            "OUTPUT 2/b.txt",
        )
        assert not any("No files matched" in line for line in invocation.logs)
        assert invocation.exit_code == 0
