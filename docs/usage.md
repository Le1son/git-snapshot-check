# Git Snapshot Check usage guide

[English](usage.md) · [简体中文](usage.zh-CN.md) · [Home](../README.md)

Use Git and Python 3.11+ to check what a teammate will receive when they clone your repository. The checker needs no third-party Python packages or GitHub account. It reads Git objects locally and leaves the branch, index and working tree untouched.

## Install and choose a snapshot

Run these commands from the repository you want to inspect. The install command uses the development branch. For a local source checkout, run `python -m pip install .` at the tool's root instead.

```shell
pip install git+https://github.com/Le1son/git-snapshot-check.git
git-snapshot-check all
git-snapshot-check links --staged --baseline HEAD
```

To run without installation, copy [git_check.py](../src/git_check.py) with the [license](../LICENSE) or run these examples from the source root. Use `python3` if needed.

```shell
python src/git_check.py paths
python src/git_check.py links --staged
python src/git_check.py all --repo "../demo" --ref HEAD --json
```

| Argument | Effect |
| --- | --- |
| `paths`, `links`, `all` | Check path components, local Markdown links, or both. The default is `all`. |
| `--repo DIR` | Inspect the entire repository containing DIR, even if DIR is a subdirectory. Defaults to the current directory. |
| `--ref REF` | Inspect a local commit, tag or branch. Defaults to `HEAD`. |
| `--staged` | Inspect the entire index, including unchanged tracked files. Mutually exclusive with `--ref`. |
| `--baseline REF` | Compare with a locally readable tree and report only new issues. |
| `--json` | Write a machine-readable report to standard output. |
| `--github` | Emit GitHub Actions annotations. Mutually exclusive with `--json`. |
| `-h`, `--help` | Show command help. |

Before your first commit, use `--staged` without a baseline. An empty index is valid. Resolve merge conflicts before scanning the index.

## Why a local image can be missing

Suppose line 8 of your staged README references `assets/demo.png`. The image exists on disk but has never been staged. Run `git-snapshot-check links --staged`.

```text
README.md:8  Target missing from snapshot  'assets/demo.png'
Snapshot has 2 files, 1 issues found.
```

`git add -N assets/demo.png` records intent to add the image. A normal commit will still omit it. The checker excludes these entries and retains genuinely staged zero-byte files.

Use `git status --short` and `git check-ignore -v assets/demo.png` to diagnose the omission. If the image is safe to share, stage it and repeat the check. Otherwise use a sanitized example or remove the reference.

## Issue codes

| Code | Meaning and fix |
| --- | --- |
| `collision` | Two paths match after case folding and Unicode NFC normalization. Check parent spelling too, as in `Docs/a.md` and `docs/b.md`. Rename one path or unify the directory names. |
| `reserved` | Rename a Windows device name such as `CON.txt` or `LPT1`, including in parent directories. |
| `invalid-name` | Remove Windows-incompatible characters, control characters, trailing spaces or trailing periods. |
| `long-name` | Shorten a component that exceeds 255 UTF-8 bytes or 255 UTF-16 code units. |
| `case` | Match the spelling in `expected`. This path starts at the repository root, so adjust relative links for the source document. |
| `outside` | The normalized path escapes the repository. Check the number of `../` segments. |
| `missing` | Check the target spelling and whether the file or directory exists in the selected snapshot. |

## Adopt a baseline

```shell
git-snapshot-check links --staged --baseline HEAD
git-snapshot-check all --ref HEAD --baseline main --json
```

Both snapshots undergo the same full scan. Deleting an image can break an unchanged README. A scan limited to changed documents would miss it.

Issues match by code, source path, target and other relevant paths. Moving a link to another line is harmless. Renaming its source document changes its identity. One existing broken link cancels one occurrence, so an extra copy still appears.

### Reports and exit codes

For example, one old issue matches and the current snapshot introduces a missing image.

```json
{
  "files": 4,
  "issues": [
    {"path": "README.md", "line": 8, "target": "assets/demo.png", "code": "missing"}
  ],
  "baseline": "HEAD",
  "ignored": 1
}
```

`files` counts snapshot entries and `issues` lists the remaining findings. Path issues include `path` and `code`, plus `other` for collisions. Link issues add the source `line` and decoded `target`, with `expected` for a case mismatch or an optional `suggestion` for a move. Only baseline runs include `baseline` and `ignored`.

- `0` means no findings remain, including when every issue matched the baseline.
- `1` means there are findings to address.
- `2` means the command failed, for example because a ref is unavailable or a document is invalid UTF-8. Check standard error.

`--github` annotates the file and, when available, its line. With `GITHUB_OUTPUT` set, it appends the counts `files`, `issues` and `ignored`. The [workflow example](../README.md#github-actions-usage) checks a pull request. In a shallow clone, ensure the checked ref and baseline are both available.

## Repair a link after an exact move

Suppose `docs/guide.md` still references `../login.png?raw=1#top` after the image moves to `docs/images/sign in.png`. With `--baseline HEAD --staged`, the report includes the replacement path.

```text
docs/guide.md:2  Target missing from snapshot  '../login.png'  Suggested path: images/sign%20in.png
```

Replace only the path. Keep and verify any query string or fragment separately. The result is still a `missing` issue with exit code `1`. The checker never edits the document.

A suggestion requires a baseline, a missing old path, a newly added path and the same regular-file blob appearing exactly once in each snapshot. Edited content or duplicate copies suppress the suggestion. Root-relative links retain their leading slash, so moving `/docs/说明.md` to the root as `intro.md` produces `/intro.md`. Other suggestions are relative to the source document.

Text and JSON use the same `suggestion`. Whitespace, ASCII controls (U+0000–U+001F and U+007F) and the characters `%#?()<>"'\` are percent-encoded using UTF-8. Other characters, including Chinese text, remain readable. For example, `登录 #1%.png` becomes `登录%20%231%25.png`.

## pre-commit

With pre-commit installed, merge this entry into `.pre-commit-config.yaml`. Choose a locally installed Python 3.11+ and replace `main` with a reviewed SHA containing the hook for reproducibility. The `v0.1.0` release lacks the hook.

```yaml
repos:
  - repo: https://github.com/Le1son/git-snapshot-check
    rev: main
    hooks:
      - id: git-snapshot-check
        language_version: python3.12
```

Run `pre-commit install`, then `pre-commit run git-snapshot-check --all-files` to try it. The hook ignores filenames and always checks the staged snapshot, including deletion-only changes. To compare with the last commit, add `args: [--baseline, HEAD]` under the hook alongside `language_version`. Omit those arguments before the first commit.

For a local script, copy the script and license to `tools/` and use this alternative. It requires Git and Python on PATH. Remove `--baseline HEAD` before the first commit.

```yaml
repos:
  - repo: local
    hooks:
      - id: git-snapshot-check
        name: Check new path and link issues
        entry: python tools/git_check.py all --staged --baseline HEAD
        language: system
        pass_filenames: false
        always_run: true
```

## Scope and limits

- Checks apply to each path component. Case folding approximates filesystem behavior. The checker cannot predict absolute path length on another machine.
- Regular UTF-8 `.md` and `.markdown` files support common single-line inline links, images and reference definitions. Targets can be files or directories. A leading `/` starts at the repository root. Query strings and fragments are removed before percent-decoding, so `%23` can refer to a literal `#`.
- External addresses, heading anchors, common code fences, inline code and HTML comments are skipped. Nested or multiline syntax, HTML, indented code and escapes can cause false positives or missed links.
- Only target existence and spelling are checked. Symlinks are never followed and submodules are never expanded. Run with the required objects available locally.

## Local tests and feedback

```shell
python -B src/test_git_check.py -v
python -B src/git_check.py all
```

The [test suite](../src/test_git_check.py) creates disposable Git repositories for staging, history and symlink cases. The second command checks the committed tree. For a bug report, include your OS, Python and Git versions, command, smallest reproducing tree, expected behavior and sanitized output. See [Contributing](../CONTRIBUTING.md).
