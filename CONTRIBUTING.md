# Contributing to Git Snapshot Check

Please follow the [code of conduct](CODE_OF_CONDUCT.md). For a vulnerability, use the [private reporting process](SECURITY.md).

## Set up and test

Use Git and Python 3.11+ in a local checkout. The checker and tests use the Python standard library. From the repository root, run the following commands.

```shell
python -B src/test_git_check.py -v
python -B src/git_check.py all
```

Tests create disposable Git repositories and run local Git commands in them. The second command scans `HEAD`. Use `python -B src/git_check.py all --staged` to check the files you plan to commit, including newly added documentation.

To test packaging, use a fresh virtual environment with pip and run the following commands. The build uses setuptools.

```shell
python -m pip install .
git-snapshot-check all
```

## Keep changes focused

- Reproduce a bug with the smallest possible repository. Include a regression test for behavior changes. Use synthetic path lists for names the host filesystem cannot create.
- Keep runtime dependencies at zero and preserve the [standalone script](src/git_check.py). Read snapshots from Git objects and avoid writes to the repository.
- Preserve issue codes, JSON fields, exit codes and Action output keys. Discuss any proposed breaking change in an issue first.
- Keep unrelated cleanup out of the patch. Update both [English](docs/usage.md) and [Simplified Chinese](docs/usage.zh-CN.md) documentation and add a changelog entry for user-facing changes.

## Open a pull request

1. Search [existing issues](https://github.com/Le1son/git-snapshot-check/issues) and discuss larger proposals before implementation.
2. Work on a focused branch in your fork. Remove personal paths, credentials and private repository data from examples.
3. Run the tests and relevant snapshot checks. For packaging changes, verify the installed command too.
4. Open a pull request against `main`. Explain the problem, link related issues, include before-and-after behavior and list the checks you ran. Mention any platform you could not test.
5. Review the CI results and respond to feedback. CI checks Linux, Windows and macOS.
