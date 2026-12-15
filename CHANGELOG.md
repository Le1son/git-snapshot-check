# Changelog

All notable changes to Git Snapshot Check are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

## [0.2.0] - 2026-12-15

### Added

- Combine repeatable `--exclude` globs, the Action's multiline `exclude` input and the checked snapshot's root `.git-snapshot-check.toml`. Apply the same rules to the baseline and retain excluded link targets.
- Check single-line HTML `<img>` sources and report `backslash` for local paths with Windows separators. Suggest forward slashes only for confirmed targets.
- Append counts and up to 50 findings to `GITHUB_STEP_SUMMARY` in GitHub mode. Export SARIF 2.1.0 via `--sarif` for [GitHub Code Scanning](docs/usage.md#github-code-scanning).
- Suggest a replacement path for missing Markdown targets when a baseline confirms a unique, content-identical move. Text, JSON and GitHub annotations preserve root-relative or document-relative paths, keep Unicode readable and percent-encode special characters.
- Expose `main(argv=None)` for direct callers, including those capturing standard output in memory.
- Accept `working-directory` in the GitHub Action, with the current directory as the fallback for empty input.
- Add a setuptools package, the `git-snapshot-check` console command and a remote pre-commit hook for the full staged snapshot.
- Add macOS to CI, exercise the Action's directory input, and verify package installation and the CLI across the test matrix.
- Add regression coverage for Markdown comments, exact and ambiguous moves, staging before the first commit, intent-to-add entries, empty indexes and package metadata.
- Add English and Simplified Chinese home pages and guides, contribution and security policies, a code of conduct, and issue and pull request templates.

### Changed

- Report invalid UTF-8 Markdown as a file-level `non-utf8` finding and continue scanning. Unfiltered findings return exit code 1.
- Use English for CLI help, diagnostics, summaries, GitHub annotations and Action metadata. Existing issue codes, exit codes, JSON fields and Action output keys are unchanged by the translation.
- Probe `python3` and `python` for a working Python 3.11+ interpreter in the Action and report how to install one if neither qualifies.

### Fixed

- Ignore links inside single-line and multiline Markdown HTML comments while retaining visible links and original line numbers.
- Exclude `git add -N` entries from staged snapshots so they cannot hide missing targets. Keep genuinely staged empty files and handle repositories without a first commit.

## [0.1.0] - 2026-12-14

### Added

- Initial standalone Python CLI for checking committed and staged Git snapshots for cross-platform path hazards and broken local Markdown links.
- Baseline filtering by occurrence, text and JSON reports, GitHub annotations and a reusable composite Action with file, issue and ignored counts.
- Regression tests, CI, usage documentation and the MIT license.

[Unreleased]: https://github.com/Le1son/git-snapshot-check/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/Le1son/git-snapshot-check/releases/tag/v0.2.0
[0.1.0]: https://github.com/Le1son/git-snapshot-check/releases/tag/v0.1.0
