# Git Snapshot Check 使用手册

[English](usage.md) · [简体中文](usage.zh-CN.md) · [中文首页](README.zh-CN.md)

换到另一台电脑前，可以先检查别人克隆后真正会拿到的文件。只需要 Python 3.11+ 和 Git，无需第三方 Python 运行时依赖或 GitHub 账号。工具从本地 Git 对象读取快照，不切换分支，不改动索引或工作区。

## 安装与选择快照

在待检查的仓库中运行以下命令。第一条命令从开发分支安装。如果已有本工具源码，也可以在源码根目录运行 `python -m pip install .` 安装。

```shell
pip install git+https://github.com/Le1son/git-snapshot-check.git
git-snapshot-check all
git-snapshot-check links --staged --baseline HEAD
```

免安装时可将 [git_check.py](../src/git_check.py) 和[许可文件](../LICENSE)一起复制到常用工具目录，也可以在本工具的仓库根目录运行下列示例。macOS 和 Linux 上可将 `python` 换成 `python3`。

```shell
python src/git_check.py paths
python src/git_check.py links --staged
python src/git_check.py all --repo "../demo" --ref HEAD --json
```

| 参数 | 用途 |
| --- | --- |
| `paths`、`links`、`all` | 分别检查路径、Markdown 本地链接或两者，默认 `all`。 |
| `--repo DIR` | 检查指定目录所在的整个仓库。默认使用当前目录，传入子目录也会检查全仓库。 |
| `--ref REF` | 指定本地提交、标签或分支，默认 `HEAD`。 |
| `--staged` | 检查完整暂存快照，包括已跟踪但本次未改动的文件。与 `--ref` 互斥。 |
| `--baseline REF` | 对比本地可读取的基准版本，只报告新增问题。 |
| `--exclude PATTERN` | 跳过匹配的路径和源文档。可重复指定。 |
| `--json` | 将机器可读的报告写到标准输出。 |
| `--github` | 输出 GitHub Actions 标注、计数和任务摘要。 |
| `--sarif` | 将 SARIF 2.1.0 报告写到标准输出。`--json`、`--github` 和 `--sarif` 三者互斥。 |
| `-h`、`--help` | 查看命令帮助。 |

首次提交前用 `--staged` 并省略基线。空暂存区也可以检查。如果暂存区有未解决的合并冲突，请先解决冲突。

## 排除生成文件

用引号包住模式，避免命令行提前展开通配符。例如 `git-snapshot-check all --exclude "vendor/" --exclude "**/build/"` 会跳过根目录下的 vendor 目录和任意层级的 build 目录。Action 的可选输入 `exclude` 默认为空字符串，每行一条模式，忽略空白行。

需要团队共享规则时，在快照根目录添加普通文件 `.git-snapshot-check.toml`。

```toml
exclude = ["vendor/", "**/build/", "docs/draft?.md"]
```

工具只从所选版本或暂存区的 Git 对象读取配置。工作区中未暂存的修改、符号链接和基线自身的配置都不会生效。当前快照的配置和命令行模式合并后，同时应用于两份快照。配置文件编码不是有效 UTF-8、TOML 语法错误、存在未知键或 `exclude` 不是字符串列表时，返回退出码 `2`。

模式按仓库根目录相对路径完整匹配，区分大小写。开头的 `./` 和 `/` 可以省略。末尾的 `/` 匹配该目录下的所有路径。单段内用 `*` 匹配任意数量字符，`?` 匹配一个字符。用 `**` 跨目录匹配，`**/` 匹配零或多级目录。被排除的条目仍计入 `files`，可以作为链接目标。工具跳过这些条目的路径检查，也不会将它们作为 Markdown 源文档扫描。

## 为什么我能看到图片，别人却看不到

假设 README 第 8 行引用 `assets/demo.png`，你本地有这张图，但只暂存了 README。运行 `git-snapshot-check links --staged` 会得到类似结果。

```text
README.md:8  Target missing from snapshot  'assets/demo.png'
Snapshot has 2 files, 1 issues found.
```

`git add -N assets/demo.png` 仅登记添加意图，图片仍不会随普通的 `git commit` 提交。`--staged` 会报告这条断链，同时保留用 `git add` 真正暂存的零字节文件。

先用 `git status --short` 和 `git check-ignore -v assets/demo.png` 确认原因。若图片适合公开，单独暂存图片，再运行相同检查。若图片需要保密，改用脱敏示例或删除引用。

## 问题代码

| 问题代码 | 含义与处理方式 |
| --- | --- |
| `collision` | 两个路径经大小写折叠和 Unicode NFC 规范化后相同。检查 `Docs/a.md` 和 `docs/b.md` 这类父目录拼写差异，统一目录名或给文件改名。 |
| `reserved` | 修改 `CON.txt`、`LPT1` 等 Windows 保留名，父目录也需要检查。 |
| `invalid-name` | 去掉 Windows 不支持的字符、控制字符、尾部空格或句点。 |
| `long-name` | 缩短单段名称。检查采用 255 个 UTF-8 字节或 255 个 UTF-16 代码单元的保守阈值。 |
| `case` | 使用报告中 `expected` 给出的仓库根相对路径核对大小写，按文档位置调整相对路径。 |
| `outside` | 规范化后的路径超出仓库，核对 `../` 的层级。 |
| `missing` | 核对目标拼写，确认文件或目录已加入所选快照。 |
| `non-utf8` | 将 Markdown 文档另存为 UTF-8。工具只报告该文档的路径和问题代码，继续检查其他文档。 |
| `backslash` | 将本地链接的反斜杠改为正斜杠。仅在替换后能精确命中目标时提供 `suggestion`，无需基线。 |

## 在老项目中只报告新增问题

```shell
git-snapshot-check links --staged --baseline HEAD
git-snapshot-check all --ref HEAD --baseline main --json
```

第一条命令对比暂存区与当前提交，第二条命令对比当前提交与本地 `main` 分支。两份快照都会完整检查。即使只删除图片，引用图片的 README 没有改动，也能发现断链。

按问题类型、源路径、目标和相关路径匹配，忽略行号变化。若文档改名，其中的问题会视为新增。同一引用按出现次数抵扣，基线中只有一条坏链接时，新增的第二条仍会保留。

### 报告与退出码

例如，基线中已有一个问题，本次又漏了一张图片。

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

`files` 是快照条目总数，`issues` 是抵扣后剩余的问题列表。路径问题含 `path` 和 `code`，路径冲突另有 `other`。链接问题另含源文档行号 `line` 和解码后的 `target`。大小写不符时提供 `expected`，精确移动或反斜杠问题可能提供 `suggestion`。只有指定基线才返回 `baseline` 和 `ignored`。

- `0` 表示无需处理问题，包括全部问题已被基线抵扣的情况。
- `1` 表示发现需要处理的问题。
- `2` 表示检查未完成，例如版本不可读或配置无效。错误写到标准错误。

`--github` 会把问题输出为 GitHub Actions 文件标注，有行号时定位到源文档。若设置了 `GITHUB_OUTPUT`，工具会向该文件追加 `files`、`issues` 和 `ignored` 三项计数。拉取请求的配置见[工作流示例](README.zh-CN.md#在-github-actions-中使用)。浅克隆时请确保本地有待检查的提交和基准提交。

设置 `GITHUB_STEP_SUMMARY` 后，`--github` 会在任务摘要中追加计数和问题表格，最多列出前 50 条并注明剩余条数。此限制仅影响摘要。

## 接入 GitHub Code Scanning

运行 `git-snapshot-check all --sarif > snapshot.sarif` 导出全部规则和抵扣后的问题，包含路径、可用的行号和修复建议。组合 Action 已使用 `--github`，需要 SARIF 时可在单独的工作流中调用 CLI。以下示例适用于已启用 Code Scanning 的仓库。无问题时照常上传空结果，退出码为 `1` 时先上传再让任务失败，退出码为 `2` 时直接停止，避免上传不完整报告。

```yaml
name: Snapshot code scanning
on: push
permissions:
  contents: read
  security-events: write
jobs:
  scan:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1
        with:
          persist-credentials: false
      - uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0
        with:
          python-version: '3.12'
      - name: Check snapshot
        id: snapshot
        shell: bash
        run: |
          python -m pip install git+https://github.com/Le1son/git-snapshot-check.git
          status=0
          git-snapshot-check all --sarif > snapshot.sarif || status=$?
          if (( status > 1 )); then exit "$status"; fi
          echo "status=$status" >> "$GITHUB_OUTPUT"
      - uses: github/codeql-action/upload-sarif@v4
        with:
          sarif_file: snapshot.sarif
      - name: Fail on reported findings
        if: steps.snapshot.outputs.status == '1'
        run: exit 1
```

## 图片或文档改名后怎样修复

假设 `docs/guide.md` 仍在引用 `../login.png?raw=1#top`，图片已移动到 `docs/images/sign in.png`。使用 `--baseline HEAD --staged` 时，输出中会包含建议路径。

```text
docs/guide.md:2  Target missing from snapshot  '../login.png'  Suggested path: images/sign%20in.png
```

将原链接的路径部分替换为建议值即可。原来的查询参数和章节锚点请单独保留并核对。工具不修改文档，仍按 `missing` 报告断链并返回退出码 `1`。

只有指定基线、旧路径消失、新路径出现，且普通文件内容在两个快照中完全相同、各自唯一时才给出移动建议。文件有多份副本或同时修改了内容时，报告会省略建议。以 `/` 开头的链接仍从仓库根目录出发，例如 `/docs/说明.md` 移到根目录并改名后，建议为 `/intro.md`。其余链接按当前文档所在目录计算相对路径。

JSON 中的 `suggestion` 与文本报告使用相同的路径。仅对空白字符、ASCII 控制字符（U+0000 至 U+001F 和 U+007F）以及 `%#?()<>"'\` 中的字符按 UTF-8 做百分号编码。中文等其余字符保持原样，例如 `登录 #1%.png` 写作 `登录%20%231%25.png`。

## 接入 pre-commit

如果项目已经使用 pre-commit，将以下仓库条目合入 `.pre-commit-config.yaml`。选择本机已有的 Python 3.11+。为保证结果可复现，建议将 `main` 换成已审核且包含钩子的提交 SHA。`v0.1.0` 还没有这个钩子。

```yaml
repos:
  - repo: https://github.com/Le1son/git-snapshot-check
    rev: main
    hooks:
      - id: git-snapshot-check
        language_version: python3.12
```

运行 `pre-commit install` 安装钩子，再用 `pre-commit run git-snapshot-check --all-files` 试跑。钩子不按文件名过滤，即使只删除一个附件，也会检查整个暂存快照。只关心新增问题时，可在钩子的 `language_version` 同级加上 `args: [--baseline, HEAD]`。首次提交前请省略该参数。

如需本地钩子，可将脚本和许可文件复制到 `tools/`，改用以下配置。此示例需要环境中已有 Python 和 Git，首次提交前先去掉 `--baseline HEAD`。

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

## 检查范围

- 路径逐级比较。大小写折叠属于迁移风险提示，不能模拟所有文件系统。工具不计算目标机器上的完整绝对路径长度。
- 读取 UTF-8 的普通 `.md` 和 `.markdown` 文件，检查常见单行内联链接、图片和引用定义。支持文件、目录和以仓库根为起点的斜线。先去掉查询参数和片段再做百分号解码，所以文件名中的 `#` 可以写成 `%23`。
- 单行 HTML `<img src="image.png">` 和 `<img src='image.png'>` 共用上述检查和移动建议。标签名和属性名不区分大小写，不支持无引号的地址和 `srcset`。
- 忽略网络地址、章节锚点、常见围栏代码、行内代码和 HTML 注释。复杂嵌套、多行语法、其他 HTML、缩进代码块和转义字符可能误报或漏报。
- 不跟随符号链接，不展开子模块。仅检查目标路径是否存在及拼写是否正确。请在所需对象完整的本地仓库运行。

## 本地测试与反馈

```shell
python -B src/test_git_check.py -v
python -B src/git_check.py all
```

[测试](../src/test_git_check.py)使用本地临时仓库构造漏提交、版本差异和符号链接。第二条命令检查已提交的快照。反馈问题时请提供操作系统、Python 和 Git 版本、运行命令、最小目录结构、预期结果及脱敏后的实际输出。详见[贡献指南](../CONTRIBUTING.md)。
