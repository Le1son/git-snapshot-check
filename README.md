# Git Snapshot Check

[![CI](https://github.com/Le1son/git-snapshot-check/actions/workflows/test.yml/badge.svg)](https://github.com/Le1son/git-snapshot-check/actions/workflows/test.yml)

[English](README.md) · [简体中文](docs/README.zh-CN.md) · [Usage Guide](docs/usage.md) · [Changelog](CHANGELOG.md) · [MIT License](LICENSE)

**Catch broken links and filename conflicts before someone else clones your repo.** Git Snapshot Check reads the full commit or staged index directly from Git. An untracked image on your machine cannot hide a broken link. Requires Git and Python 3.11+ with zero third-party Python runtime dependencies.

- Find case and Unicode collisions, Windows reserved names, invalid characters and long filename segments.
- Check Markdown links and single-line HTML `<img src="…">` images. Windows-style separators trigger `backslash`. Invalid UTF-8 triggers `non-utf8` and the scan continues with other documents.
- Compare against a baseline to count existing issues once per occurrence and suggest a replacement path for a unique, byte-for-byte move.

Rename `docs/login.png` without editing the README and run `git-snapshot-check all --staged --baseline HEAD` after staging the move. The report points to the original link.

```text
README.md:18  Target missing from snapshot  'docs/login.png'  Suggested path: docs/sign-in.png
Snapshot has 42 files, 1 new issues, 2 baseline issues ignored.
```

## Quick Start

Install from GitHub and run inside the repository you want to check.

```shell
pip install git+https://github.com/Le1son/git-snapshot-check.git
git-snapshot-check all
git-snapshot-check links --staged --baseline HEAD
git-snapshot-check all --exclude "vendor/" --exclude "**/generated/"
git-snapshot-check all --sarif > snapshot.sarif
```

For shared exclusions, put `exclude = ["vendor/", "**/generated/"]` in the snapshot's root `.git-snapshot-check.toml`. Its rules and all `--exclude` patterns apply to both sides of a baseline comparison. Skipped files still count and remain valid link targets.

**Standalone script.** From a source checkout, replace `../demo` with the target repository. You can also copy [git_check.py](src/git_check.py) and [LICENSE](LICENSE) together and adjust the script path.

```shell
python src/git_check.py all --repo ../demo --staged
python src/git_check.py paths --repo ../demo --ref main --json
```

These examples describe the development version. The `v0.1.0` tag predates pip installation, move suggestions, `working-directory` and the remote hook. Use a revision containing these features. The examples use `main` for readability. Pin a reviewed commit SHA for reproducible runs.

## GitHub Actions Usage

Save this workflow as `.github/workflows/snapshot.yml`. It compares the pull request merge preview with the base commit. Both must be available locally. The runner needs Bash, Git and Python 3.11+.

```yaml
name: Check paths and links
on: pull_request
permissions:
  contents: read
jobs:
  snapshot:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          fetch-depth: 2
          persist-credentials: false
      - uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 # v7.1.0
        with:
          python-version: '3.12'
      - uses: Le1son/git-snapshot-check@main
        id: snapshot
        with:
          check: all
          working-directory: .
          baseline: ${{ github.event.pull_request.base.sha }}
          exclude: |
            vendor/
            **/generated/
```

| Input | Default | Purpose |
| --- | --- | --- |
| `check` | `all` | Check filenames (`paths`), local Markdown targets (`links`) or both (`all`). |
| `ref` | `HEAD` | Local commit, branch or tag to inspect. |
| `baseline` | Empty | Report only new issues relative to this local ref. Leave empty for a full report. |
| `exclude` | Empty | Additional root-relative glob patterns, one per line. Blank lines are ignored. |
| `working-directory` | `.` | Local repository to inspect. An empty string also selects `.`. |

The step annotates findings and fails if any remain. Read `steps.snapshot.outputs.files` for the entry count, `steps.snapshot.outputs.issues` for reported findings and `steps.snapshot.outputs.ignored` for baseline matches. Use `if: always()` on a later step to read counts after a failure. An incomplete scan may have no counts.

With `GITHUB_STEP_SUMMARY` set, the Action appends counts and up to 50 findings to the job summary. For GitHub Code Scanning, run the CLI with `--sarif` and [upload the SARIF report](docs/usage.md#github-code-scanning).

## pre-commit Integration

Add this repository to `.pre-commit-config.yaml` and run `pre-commit install`. Choose an installed Python 3.11+ interpreter.

```yaml
repos:
  - repo: https://github.com/Le1son/git-snapshot-check
    rev: main
    hooks:
      - id: git-snapshot-check
        language_version: python3.12
```

The hook checks the entire staged snapshot, even on deletion-only commits. The [usage guide](docs/usage.md) explains how to ignore existing issues.

## Exit Codes & Scope

| Code | Meaning |
| --- | --- |
| `0` | No reportable issues. |
| `1` | At least one reportable issue. |
| `2` | Invalid arguments or an incomplete check. |

Before the first commit, use `--staged` without a baseline. The checker reads UTF-8 Markdown, skips external URLs and heading anchors, and never edits files. Path checks flag portability risks and cannot model every filesystem.

## Contributing & Feedback

Read the [contribution guide](CONTRIBUTING.md) and [code of conduct](CODE_OF_CONDUCT.md). [Open an issue](https://github.com/Le1son/git-snapshot-check/issues/new/choose) with a minimal example and redacted output. Report vulnerabilities privately under the [security policy](SECURITY.md).
