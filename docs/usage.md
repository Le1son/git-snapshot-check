# Git 迁移检查

[返回项目首页](../README.md) · [脚本](../src/git_check.py) · [测试](../src/test_git_check.py)

换到另一台电脑前，可以先检查别人克隆后真正会拿到的文件。只需要 Python 3.11+ 和 Git。将 [git_check.py](../src/git_check.py) 单独复制到常用工具目录即可检查其他仓库。无需安装依赖或登录 GitHub。

## 三种用法

在本工具的仓库根目录运行。macOS 和 Linux 上可将 `python` 换为 `python3`。

```shell
# 核对已提交的路径，适合在 Linux 上提前发现 Windows 文件名问题
python src/git_check.py paths

# 提交前检查整个暂存快照，包括已跟踪但本次未改动的文档
python src/git_check.py links --staged

# 检查另一个本地仓库的指定提交，同时输出两项检查的机器可读结果
python src/git_check.py all --repo "../demo" --ref HEAD --json
```

不带参数时检查当前仓库的 HEAD。可以传入本地分支、标签或提交号。首次提交前用 `--staged`，它和 `--ref` 互斥。工具只读取 Git 快照，不切换分支，不暂存或改写文件。

## 为什么我能看到图片，别人却看不到

假设 README 第 8 行引用 `assets/demo.png`，你本地有这张图，但只暂存了 README。运行 `links --staged` 会得到类似结果。

```text
README.md:8  目标未收录  'assets/demo.png'
快照共 2 个文件，发现 1 个问题。
```

`git add -N assets/demo.png` 仅登记添加意图，图片仍不会随普通的 `git commit` 提交。`--staged` 会报告这条断链，同时保留用 `git add` 真正暂存的零字节文件。

先用 `git status --short` 和 `git check-ignore -v assets/demo.png` 确认原因。若图片适合公开，单独暂存图片，再运行相同检查。若图片需要保密，改用脱敏示例或删除引用。

| 问题代码 | 如何处理 |
| --- | --- |
| `collision` | 两个路径在忽略大小写或 Unicode 规范化后相同。统一父目录拼写或将文件改成不同名称。 |
| `reserved`、`invalid-name` | 改掉 Windows 保留名、非法字符、尾部空格或句点。 |
| `long-name` | 缩短单段名称。检查采用 255 个 UTF-8 字节或 255 个 UTF-16 代码单元的保守阈值。 |
| `case` | 使用报告中 `expected` 给出的仓库根相对路径核对大小写，按文档位置调整相对路径。 |
| `missing`、`outside` | 核对目标是否已加入快照，是否意外指向了仓库之外。 |

## 在老项目中只报告新增问题

仓库里已有失效链接时，每次提交都要求清零会妨碍无关改动。用 `--baseline` 指定一个本地可读取的历史版本，即可只检查本次引入的问题。

```shell
# 提交前，将暂存区对比当前提交
python src/git_check.py links --staged --baseline HEAD

# 评审时，从当前提交中筛出相对本地 main 分支新增的问题
python src/git_check.py all --ref HEAD --baseline main --json
```

举例，主分支已有一条坏链接，这次只把图片改名，引用它的文档没有改动。两份快照都会完整检查。报告会过滤原有的坏链接，指出需要同步更新的图片引用。

```text
README.md:8  目标未收录  'assets/demo.png'
快照共 4 个文件，新增 1 个问题，忽略 1 个已有问题。
```

- 按问题类型、源路径、目标和相关路径匹配，忽略行号变化。同一引用按出现次数抵扣，多出的引用会保留。若文档改名，其中的问题会视为新增。
- JSON 模式额外返回 `baseline` 和 `ignored`。只有旧问题时退出码为 0。基准版本不存在或不可读时退出码为 2，请先确认本地有该提交。
- `--github` 会把问题输出为 GitHub Actions 文件标注，有行号时定位到源文档。不能与 `--json` 同用。浅克隆时请确保包含目标分支的基准提交。

## 图片或文档改名后怎样修复

开启 `--baseline` 后，如果引用的旧文件被移走，建议路径会沿用原链接的写法。以 `/` 开头的链接仍从仓库根目录出发，例如 `/docs/说明.md` 移到根目录并改名后，建议为 `/intro.md`。其余链接按当前文档所在目录计算相对路径。比如 `docs/guide.md` 仍在引用 `../login.png`，图片实际已移动到 `docs/images/sign in.png`，输出如下。

```text
docs/guide.md:2  目标未收录  '../login.png'  建议路径：images/sign%20in.png
```

将原链接的路径部分替换为建议值即可。原来的查询参数和章节锚点请单独保留并核对。工具不修改文档，发现断链时仍返回退出码 1。

只有旧路径消失、新路径出现，且文件内容在两个快照中完全相同、各自唯一时才给出建议。文件有多份副本、同时修改了内容或没有指定基准时，报告会省略建议。

JSON 中的 `suggestion` 与文本报告使用相同的路径。仅对空白字符、ASCII 控制字符（U+0000 至 U+001F 和 U+007F）以及 `%#?()<>"'\` 中的字符按 UTF-8 做百分号编码。中文等其余字符保持原样，例如 `登录 #1%.png` 写作 `登录%20%231%25.png`。

## 可选的提交前检查

如果项目已经使用 pre-commit，可将脚本复制到 `tools/git_check.py` 并保留许可声明，将下列本地钩子合入项目配置。首次提交前先去掉 `--baseline HEAD`。此示例需要环境中已有 Python 和 Git。

```yaml
repos:
  - repo: local
    hooks:
      - id: git-snapshot-check
        name: 检查暂存区新增的路径与链接问题
        entry: python tools/git_check.py all --staged --baseline HEAD
        language: system
        pass_filenames: false
        always_run: true
```

即使只删除了一个附件也要执行检查，因此不按变更文件列表过滤。已有其他钩子时保留它们。

## 检查范围

- 路径逐级比较，能发现 `Docs/a.md` 和 `docs/b.md` 这类目录差异。大小写折叠属于迁移风险提示，不能模拟所有文件系统。工具不计算目标机器上的完整绝对路径长度。
- 读取 UTF-8 的普通 `.md` 和 `.markdown` 文件，检查常见单行内联链接、图片和引用定义。支持以仓库根为起点的斜线、中文、百分号编码和目录。忽略网络地址、查询参数、章节锚点、常见围栏代码、行内代码和 HTML 注释。
- 不跟随符号链接，不展开子模块。仅检查目标路径是否存在。复杂嵌套、多行语法、HTML、缩进代码块和转义字符可能误报或漏报。请在对象完整的本地仓库运行。
- 退出码 `0` 表示未发现问题，`1` 表示有检查结果需要处理，`2` 表示检查未能完成。JSON 的 `files` 是快照条目总数，`issues` 为问题列表。错误写到标准错误。分享报告前请核对其中的路径。

## 复现与反馈

```shell
python src/test_git_check.py -v
```

测试用本地临时仓库构造漏提交、版本差异和符号链接，无需真实业务文件。反馈问题时请提供操作系统、Python 和 Git 版本、运行命令、最小目录结构、预期结果及脱敏后的实际输出。
