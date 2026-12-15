# Security policy

## Report a vulnerability privately

Use [GitHub private vulnerability reporting](https://github.com/Le1son/git-snapshot-check/security/advisories/new) if available. If the form is unavailable, ask [the maintainer](https://github.com/Le1son) for a private contact channel in a public issue. Keep all vulnerability details, sample files and logs private until disclosure is coordinated.

Include the affected version or commit, operating system, Git and Python versions, minimal reproduction steps, observed impact and any suggested mitigation. Use synthetic data. Remove secrets, personal paths and private repository URLs.

## What the checker reads and writes

- The checker reads local Git trees, index entries and document blobs. It runs Git with `GIT_NO_LAZY_FETCH=1` to disable on-demand object downloads and `GIT_OPTIONAL_LOCKS=0` to avoid optional index updates. Provide the necessary objects before running it.
- Snapshot checks leave the working tree, index, refs and object database unchanged. The empty tree ID is computed without storing an object. The checker does not follow symlinks, expand submodules, execute document contents or visit linked URLs.
- Reports go to standard output and diagnostics to standard error. With `--github` and a configured `GITHUB_OUTPUT`, the checker appends only the numeric `files`, `issues` and `ignored` counts to that file. Keep the output file path under runner control.
- GitHub annotations escape percent signs, carriage returns and newlines. The file property also escapes colons and commas. The composite Action passes input values through environment variables and separate command arguments.

## Running in CI

Use a trusted Git installation, repository configuration and runner. The checker is not a sandbox. Pin third-party actions to reviewed commits, grant only `contents: read` when possible and avoid exposing secrets to untrusted changes. Paths and link targets can appear in logs and reports. Review them before sharing.

Installation, checkout, pre-commit setup and the disposable repositories created by tests have separate write and network requirements from a snapshot scan.
