# Git Snapshot Check

[![自动测试](https://github.com/Le1son/git-snapshot-check/actions/workflows/test.yml/badge.svg)](https://github.com/Le1son/git-snapshot-check/actions/workflows/test.yml) · [使用手册](docs/usage.md) · [MIT 许可](LICENSE)

**只改了图片名，哪几篇文档会失效？** 这个工具直接读取 Git 提交或暂存区，找出断开的 Markdown 引用和跨系统文件名冲突。支持 Python 3.11+ 与 Git，无需安装第三方 Python 包。

假设有人将 `docs/login.png` 改成了 `docs/sign-in.png`，但 README 仍在引用旧文件。即使 README 没出现在改动列表里，工具也能定位到原文。

```text
README.md:18  目标未收录  'docs/login.png'  建议路径：docs/sign-in.png
快照共 42 个文件，新增 1 个问题，忽略 2 个已有问题。
```

上面展示的是当前源码的输出。已发布的 `v0.1.0` 会报告断链，尚不提供路径建议。只有内容完全一致、去向唯一时才给出[替换路径建议](docs/usage.md#图片或文档改名后怎样修复)。用 `--baseline` 比较两份完整快照时，历史问题会按出现次数抵扣。移动几行文字不会重复告警，新增的第二条坏链接仍会被报告。

## 快速试用

在安装了 Python 3.11+ 和 Git 的终端运行以下命令。可按系统情况将 `python` 替换为 `python3`。

```shell
git clone https://github.com/Le1son/git-snapshot-check.git
cd git-snapshot-check
python src/git_check.py all
python src/test_git_check.py
```

检查其他本地仓库时，将下方 `../demo` 换成目标目录。可以单独复制 [git_check.py](src/git_check.py) 和 [LICENSE](LICENSE) 使用。

```shell
# 对比暂存区和上次提交，包括本次没有改动的文档
python src/git_check.py links --repo ../demo --staged --baseline HEAD

# 按指定版本检查 Windows 保留名、大小写或 Unicode 冲突，输出 JSON
python src/git_check.py paths --repo ../demo --ref main --json
```

## 在拉取请求中使用

将以下内容保存到目标仓库的 `.github/workflows/snapshot.yml`。示例使用合并预览和它的父提交，无需把本工具复制进业务仓库。

```yaml
name: 检查路径和链接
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
      - uses: Le1son/git-snapshot-check@v0.1.0
        id: snapshot
        with:
          check: all
          baseline: ${{ github.event.pull_request.base.sha }}
```

| 输入参数 | 默认值 | 行为 |
| --- | --- | --- |
| `check` | `all` | 选 `paths` 检查路径，选 `links` 检查链接，选 `all` 同时检查 |
| `ref` | `HEAD` | 指定已检出的仓库中可读取的提交、标签或分支 |
| `baseline` | 空 | 留空报告所有问题，填写本地版本后只报告新增问题 |
| `working-directory` | `.` | 需要检查的本地 Git 仓库目录（当前源码支持，`v0.1.0` 尚未提供） |

Action 依赖运行器上的 Bash、Git 和 Python 3.11+。在后续步骤中可读取 `steps.snapshot.outputs.files`、`issues` 和 `ignored`，分别代表文件条目数、报告的问题数和忽略的旧问题数。发现问题时步骤会失败并标记文件位置。需要在失败后读取输出时，可在后续步骤加上 `if: always()`。

## 范围与反馈

- 命令行退出码为 `0` 表示未发现问题，`1` 表示发现问题，`2` 表示检查未完成。首次提交前使用 `--staged` 并省略基准版本。
- 仅检查常用 Markdown 文件引用，不访问外部网址，不校验标题锚点。名称规则用于提示风险，无法模拟所有文件系统。详见[检查范围与本地钩子](docs/usage.md)。
- [提交问题](https://github.com/Le1son/git-snapshot-check/issues/new)时，请提供能复现问题的最小目录结构、命令、预期结果和实际输出。请先移除个人路径、私有仓库地址和凭据。
