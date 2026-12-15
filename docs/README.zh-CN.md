# Git Snapshot Check

[![CI](https://github.com/Le1son/git-snapshot-check/actions/workflows/test.yml/badge.svg)](https://github.com/Le1son/git-snapshot-check/actions/workflows/test.yml)

[English](../README.md) · [简体中文](README.zh-CN.md) · [中文使用手册](usage.zh-CN.md) · [更新日志](../CHANGELOG.md) · [MIT 许可](../LICENSE)

**在别人克隆仓库之前，找出断链和文件名冲突。** Git Snapshot Check 直接从 Git 读取完整提交或暂存区快照。本机残留的未跟踪图片不会掩盖断链。只需 Git 和 Python 3.11+，运行时无需第三方 Python 包。

- 发现大小写或 Unicode 冲突、Windows 保留名、非法字符和过长的单段文件名。
- 检查 Markdown 本地链接和单行 HTML `<img src="…">` 图片。遇到无效 UTF-8 文档时报告 `non-utf8` 并继续扫描，链接使用反斜杠时报告 `backslash`。
- 与基线比较，按出现次数抵扣已有问题。文件内容完全一致且去向唯一时，给出替换路径建议。

例如，将 `docs/login.png` 改名并暂存，README 仍引用旧文件。运行 `git-snapshot-check all --staged --baseline HEAD` 就能定位到原链接。

```text
README.md:18  Target missing from snapshot  'docs/login.png'  Suggested path: docs/sign-in.png
Snapshot has 42 files, 1 new issues, 2 baseline issues ignored.
```

## 快速开始

从 GitHub 安装后，在待检查的仓库中运行。

```shell
pip install git+https://github.com/Le1son/git-snapshot-check.git
git-snapshot-check all
git-snapshot-check links --staged --baseline HEAD
git-snapshot-check all --exclude "vendor/" --exclude "**/generated/"
git-snapshot-check all --sarif > snapshot.sarif
```

要共享排除规则，在快照根目录的 `.git-snapshot-check.toml` 中写入 `exclude = ["vendor/", "**/generated/"]`。当前快照配置与所有 `--exclude` 参数合并后，同时用于当前快照和基线。被排除的文件仍计入总数，也可以作为链接目标。

**独立脚本。** 在源码仓库根目录运行以下命令，将 `../demo` 换成目标仓库。也可以一起复制 [git_check.py](../src/git_check.py) 和 [LICENSE](../LICENSE)，再调整脚本路径。

```shell
python src/git_check.py all --repo ../demo --staged
python src/git_check.py paths --repo ../demo --ref main --json
```

以上示例对应 `v0.2.0`（早期的 `v0.1.0` 尚不支持 pip 安装、移动建议、排除规则、SARIF、`working-directory` 和远端钩子）。也可使用 `@v0` 跟踪 `0.x` 版本，需要严格可复现时请固定到审核过的提交 SHA。

## 在 GitHub Actions 中使用

将以下工作流保存为 `.github/workflows/snapshot.yml`，对比拉取请求的合并预览和目标分支的基准提交。两份快照都要在本地可读。运行器需要 Bash、Git 和 Python 3.11+。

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
      - uses: Le1son/git-snapshot-check@v0.2.0
        id: snapshot
        with:
          check: all
          working-directory: .
          baseline: ${{ github.event.pull_request.base.sha }}
          exclude: |
            vendor/
            **/generated/
```

| 输入 | 默认值 | 用途 |
| --- | --- | --- |
| `check` | `all` | `paths` 检查路径，`links` 检查 Markdown 本地引用，`all` 同时检查两项。 |
| `ref` | `HEAD` | 要检查的本地提交、分支或标签。 |
| `baseline` | 空 | 指定本地基准版本后只报告新增问题，留空则报告所有问题。 |
| `exclude` | 空 | 相对仓库根目录的附加排除模式，每行一条，忽略空白行。 |
| `working-directory` | `.` | 要检查的本地仓库目录。空字符串同样使用 `.`。 |

发现需要处理的问题时，步骤会标注位置并失败。通过 `steps.snapshot.outputs.files` 读取快照条目数，`steps.snapshot.outputs.issues` 读取报告的问题数，`steps.snapshot.outputs.ignored` 读取基线抵扣数。如需在失败后读取计数，可在后续步骤设置 `if: always()`。检查未完成时可能没有输出。

设置了 `GITHUB_STEP_SUMMARY` 时，Action 会在任务摘要中追加统计和前 50 条问题。要接入 GitHub Code Scanning，请用 CLI 的 `--sarif` 参数生成报告，参照[上传示例](usage.zh-CN.md#接入-github-code-scanning)配置工作流。

## 接入 pre-commit

将以下仓库配置合入 `.pre-commit-config.yaml`，选择本机已安装的 Python 3.11+ 解释器，然后运行 `pre-commit install`。

```yaml
repos:
  - repo: https://github.com/Le1son/git-snapshot-check
    rev: v0.2.0
    hooks:
      - id: git-snapshot-check
        language_version: python3.12
```

钩子检查整个暂存快照，仅删除文件也会触发。如何忽略已有问题请见[中文使用手册](usage.zh-CN.md)。

## 退出码与范围

| 退出码 | 含义 |
| --- | --- |
| `0` | 无需报告的问题。 |
| `1` | 至少有一个问题需要处理。 |
| `2` | 参数无效或检查未完成。 |

首次提交前使用 `--staged` 并省略基线。工具只读检查 UTF-8 Markdown，跳过外部网址和标题锚点。路径检查用于提示迁移风险，无法模拟所有文件系统。

## 贡献与反馈

请阅读[贡献指南](../CONTRIBUTING.md)和[行为准则](../CODE_OF_CONDUCT.md)。[提交问题](https://github.com/Le1son/git-snapshot-check/issues/new/choose)时请附上最小复现示例和脱敏输出。安全漏洞请按[安全策略](../SECURITY.md)私下报告。
