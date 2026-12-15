# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Le1son
"""使用合成路径和隔离的临时 Git 仓库，不修改用户仓库或全局配置。"""
from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
import unittest
from urllib.parse import unquote

from git_check import encode_suggestion, local_links, main, path_issues

TOOL = Path(__file__).with_name("git_check.py").resolve()


class PackagingTests(unittest.TestCase):
    def test_package_metadata_and_entry_point(self):
        # 单文件入口依赖 src 映射，避免安装后命令找不到 git_check 模块。
        with (TOOL.parents[1] / "pyproject.toml").open("rb") as config:
            metadata = tomllib.load(config)
        project = metadata["project"]
        self.assertEqual(project["name"], "git-snapshot-check")
        self.assertEqual(project["requires-python"], ">=3.11")
        self.assertEqual(project["dependencies"], [])
        self.assertEqual(project["scripts"]["git-snapshot-check"], "git_check:main")
        self.assertEqual(metadata["tool"]["setuptools"]["package-dir"], {"": "src"})
        self.assertEqual(metadata["tool"]["setuptools"]["py-modules"], ["git_check"])


class PathTests(unittest.TestCase):
    def test_directory_collision(self):
        # 直接传入路径，Windows 也能验证无法同时落盘的文件名。
        self.assertEqual(list(path_issues(["Docs/a", "docs/b", "docs/c"])),
                         [{"code": "collision", "path": "docs", "other": "Docs"}])

    def test_unicode_forms(self):
        issues = list(path_issues(["café.txt", "cafe\u0301.txt"]))
        self.assertEqual(issues[0]["code"], "collision")

    def test_reserved_with_extension(self):
        paths = ["con.txt", "aux.tar.gz", "COM¹/a", "LPT9", "COM10", "auxiliary"]
        # 保留名在目录层时，应提示改目录名，保留其子文件。
        self.assertEqual([i["path"] for i in path_issues(paths)],
                         ["con.txt", "aux.tar.gz", "COM¹", "LPT9"])

    def test_invalid_names(self):
        paths = ["dir./file", "a ", "a:b", "a\\b", "a\tb", "a\nb"]
        self.assertEqual([i["code"] for i in path_issues(paths)], ["invalid-name"] * 6)

    def test_segment_limit(self):
        self.assertEqual(list(path_issues(["中" * 85, "a" * 255])), [])
        self.assertEqual(len(list(path_issues(["中" * 86, "a" * 256]))), 2)


class MarkdownTests(unittest.TestCase):
    def test_suggestion_round_trip(self):
        # 用合成路径覆盖 Windows 不允许落盘的字符及多字节空白。
        path = "图/%23#?()<>\"'\\\t\x01\x7f\u3000.png"
        encoded = encode_suggestion(path)
        self.assertEqual(encoded, "图/%2523%23%3F%28%29%3C%3E%22%27%5C%09%01%7F%E3%80%80.png")
        self.assertEqual(unquote(encoded), path)

    def test_examples_and_external_links(self):
        doc = ("`[假](demo)` [站](https://example.org) [节](#标题)\n"
               "~~~~text\n[x](hidden)\n~~~\n[x](still-hidden)\n~~~~\n"
               "```md\n[x](demo)\n```\n[图](//example.org/a) [真](a.md)")
        self.assertEqual(list(local_links(doc)), [(10, "a.md")])

    def test_html_comments_keep_visible_links(self):
        doc = ("[前](a) <!-- [假](x) --> [后](b) <!--\n"
               "```\n![图](hidden)\n--> [真](c) <!-- [假](y) --> [末](d)")
        self.assertEqual(list(local_links(doc)), [(1, "a"), (1, "b"), (4, "c"), (4, "d")])

    def test_comment_example_in_code_does_not_hide_text(self):
        doc = "`<!--` [真](a)\n```html\n<!--\n```\n[真](b)"
        self.assertEqual(list(local_links(doc)), [(1, "a"), (5, "b")])

    def test_unclosed_comment(self):
        self.assertEqual(list(local_links("<!--\n[假](x)\n[假](y)")), [])

    def test_encoded_and_reference(self):
        doc = '[说明](<入 门.md> "标题") ![图](a%23b(1).png?raw=1#x)\n[地址]: a%20b.md'
        self.assertEqual(list(local_links(doc)), [(1, "入 门.md"), (1, "a#b(1).png"), (2, "a b.md")])


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.repo = Path(temp.name) / "示例 仓库"
        self.repo.mkdir()
        # 不继承调用方的索引、钩子、用户配置或提交身份。
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.pop("GITHUB_OUTPUT", None)
        self.env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
                        PYTHONIOENCODING="utf-8")
        self.git("init", "-q", "--template=")
        (self.repo / "docs").mkdir()
        (self.repo / "docs/说明.md").write_text("[上级](../README.md)", encoding="utf-8")
        self.readme = self.repo / "README.md"
        self.readme.write_text("[说明](/docs/说明.md#用法) [目录](docs/)", encoding="utf-8")
        self.git("add", ".")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.org", "commit", "-qm", "初始")

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.repo, env=self.env, check=True,
                              capture_output=True, timeout=20).stdout

    def check(self, *args, status=0):
        result = subprocess.run([sys.executable, "-B", str(TOOL), "--repo", str(self.repo),
                                 "--json", *args], capture_output=True, encoding="utf-8",
                                env=self.env, timeout=20)
        self.assertEqual(result.returncode, status, result.stderr or result.stdout)
        return json.loads(result.stdout) if status != 2 else result.stderr

    def test_index_is_not_worktree(self):
        self.readme.write_text("说明\n![截图](logo.png)", encoding="utf-8")
        self.git("add", "README.md")
        # 磁盘上有图片，暂存区却没有。再修改工作区也不能改变已暂存的文档。
        (self.repo / "logo.png").write_bytes(b"demo")
        self.readme.write_text("本地修改", encoding="utf-8")
        before = self.git("status", "--porcelain")
        self.assertEqual(self.check("--ref", "HEAD"), {"files": 2, "issues": []})
        self.assertEqual(self.check("links", "--staged", status=1)["issues"],
                         [{"path": "README.md", "line": 2, "code": "missing", "target": "logo.png"}])
        self.assertEqual(self.git("status", "--porcelain"), before)
        self.git("add", "logo.png")
        self.assertEqual(self.check("--staged")["issues"], [])

    def test_intent_to_add_is_not_staged(self):
        # 两种索引条目可能具有相同的空对象 ID，只有真正暂存的空文件应进入快照。
        self.readme.write_text("![图](logo.png) [空](empty.txt)", encoding="utf-8")
        (self.repo / "empty.txt").touch()
        (self.repo / "logo.png").write_bytes(b"image")
        self.git("add", "README.md", "empty.txt")
        self.git("add", "-N", "logo.png")
        before = self.git("status", "--porcelain")
        result = self.check("--staged", "--baseline", "HEAD", status=1)
        self.assertEqual(result["files"], 3)
        self.assertEqual(result["issues"], [
            {"path": "README.md", "line": 1, "code": "missing", "target": "logo.png"}
        ])
        self.assertEqual(self.git("status", "--porcelain"), before)
        self.git("add", "logo.png")
        self.assertEqual(self.check("--staged"), {"files": 4, "issues": []})

    def test_empty_staged_before_first_commit(self):
        # 刚初始化的仓库既没有 HEAD，也可能还没有索引文件。
        self.repo = self.repo.parent / "empty"
        self.repo.mkdir()
        self.git("init", "-q", "--template=")
        self.assertEqual(self.check("--staged"), {"files": 0, "issues": []})

    def test_staged_before_first_commit(self):
        # 首次提交没有 HEAD，也要区分意向添加和实际进入提交的文件。
        self.repo = self.repo.parent / "first"
        self.repo.mkdir()
        self.git("init", "-q", "--template=")
        (self.repo / "README.md").write_text("![图](logo.png)", encoding="utf-8")
        (self.repo / "logo.png").write_bytes(b"image")
        self.git("add", "README.md")
        self.git("add", "-N", "logo.png")
        result = self.check("links", "--staged", status=1)
        self.assertEqual(result["files"], 1)
        self.assertEqual(result["issues"][0]["target"], "logo.png")

    def test_staged_merge_conflict(self):
        # 构造未解决的冲突，避免把任意一方当作即将提交的内容。
        oid = self.git("rev-parse", "HEAD:README.md").strip()
        subprocess.run(["git", "update-index", "--index-info"], cwd=self.repo, env=self.env,
                       input=b"100644 " + oid + b" 2\tconflict.md\n", check=True)
        self.assertIn("Unresolved merge conflict in staged index", self.check("--staged", status=2))

    def test_case_and_escape(self):
        self.readme.write_text("[错](Docs/说明.md) [越界](%2e%2e/file)", encoding="utf-8")
        self.git("add", "README.md")
        issues = self.check("--staged", status=1)["issues"]
        self.assertEqual([item["code"] for item in issues], ["case", "outside"])
        self.assertEqual(issues[0]["expected"], "docs/说明.md")
        self.assertEqual(self.check("paths", "--staged")["issues"], [])

    def test_main_paths(self):
        # 嵌入调用时，捕获输出的内存流没有 reconfigure 方法。
        with redirect_stdout(StringIO()) as output:
            status = main(["paths", "--repo", str(self.repo), "--json"])
        self.assertEqual(status, 0)
        self.assertEqual(json.loads(output.getvalue()), {"files": 2, "issues": []})

    def test_subdirectory(self):
        self.repo = self.repo / "docs"
        for args in [[], ["--staged"]]:
            self.assertEqual(self.check(*args), {"files": 2, "issues": []})

    def test_version_is_pinned(self):
        self.readme.write_text("[缺失](absent)", encoding="utf-8")
        self.git("add", "README.md")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.org", "commit", "-qm", "改动")
        self.assertEqual(self.check("--ref", "HEAD~1")["issues"], [])
        self.assertEqual(self.check(status=1)["issues"][0]["target"], "absent")

    def test_symlink_blob_is_not_markdown(self):
        # 直接构造索引项，无需操作系统授予创建符号链接的权限。
        self.readme.write_text("[假](absent)", encoding="utf-8")
        oid = self.git("hash-object", "-w", "README.md").strip().decode("ascii")
        self.git("update-index", "--add", "--cacheinfo", f"120000,{oid},link.md")
        self.assertEqual(self.check("--staged"), {"files": 3, "issues": []})

    def test_invalid_ref(self):
        self.assertTrue(self.check("--ref", "no-such-branch", status=2))

    def test_non_utf8_doc(self):
        self.readme.write_bytes(b"\xff")
        self.git("add", "README.md")
        self.assertTrue(self.check("links", "--staged", status=2))
        self.assertEqual(self.check("paths", "--staged")["issues"], [])

    def test_deleted_target_breaks_unchanged_document(self):
        # 仅删除目标文件。若只扫描 diff 中的文档，这条回归就会被漏掉。
        self.git("rm", "docs/说明.md")
        report = self.check("links", "--baseline", "HEAD", "--staged", status=1)
        self.assertEqual(report["ignored"], 0)
        self.assertEqual([i["target"] for i in report["issues"]], ["/docs/说明.md", "docs/"])

    def test_baseline_counts_duplicates_and_ignores_line_moves(self):
        self.readme.write_text("[旧](absent)", encoding="utf-8")
        self.git("add", "README.md")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.org", "commit", "-qm", "历史问题")
        self.readme.write_text("开头\n[旧](absent)\n[重复](absent)", encoding="utf-8")
        self.git("add", "README.md")
        report = self.check("--baseline", "HEAD", "--staged", status=1)
        self.assertEqual(report["ignored"], 1)
        self.assertEqual([i["line"] for i in report["issues"]], [3])
        self.assertEqual(self.check("--baseline", "HEAD")["issues"], [])

    def test_changed_target_is_new(self):
        self.readme.write_text("[旧](a.png)", encoding="utf-8")
        self.git("add", "README.md")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.org", "commit", "-qm", "旧图片")
        self.readme.write_text("[新](b.png)", encoding="utf-8")
        self.git("add", "README.md")
        result = self.check("--baseline", "HEAD", "--staged", status=1)
        self.assertEqual(result["issues"][0]["target"], "b.png")
        self.assertEqual(result["ignored"], 0)

    def test_rename_suggests_relative_encoded_path(self):
        # 源文档不变，移动目标后工作区又被修改，建议仍须来自暂存区。
        (self.repo / "login.png").write_bytes(b"image")
        (self.repo / "docs/说明.md").write_text("![登录](../login.png?raw=1#top)", encoding="utf-8")
        self.git("add", ".")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.org", "commit", "-qm", "图片")
        self.git("mv", "login.png", "docs/登录 #1%.png")
        (self.repo / "docs/登录 #1%.png").write_bytes(b"local edit")
        issue = self.check("links", "--staged", "--baseline", "HEAD", status=1)["issues"][0]
        self.assertEqual(issue["code"], "missing")
        self.assertEqual(issue["path"], "docs/说明.md")
        self.assertEqual(issue["suggestion"], "登录%20%231%25.png")
        self.assertNotIn("suggestion", self.check("links", "--staged", status=1)["issues"][0])

    def test_move_with_multiple_copies_is_ambiguous(self):
        self.git("mv", "README.md", "new.md")
        (self.repo / "copy.md").write_bytes((self.repo / "new.md").read_bytes())
        self.git("add", "copy.md")
        issue = self.check("--staged", "--baseline", "HEAD", status=1)["issues"][0]
        self.assertNotIn("suggestion", issue)

    def test_duplicate_in_baseline_is_ambiguous(self):
        # 基准里有两个来源，当前只剩一个副本，也不能确定它来自哪个旧路径。
        (self.repo / "copy.md").write_bytes(self.readme.read_bytes())
        self.git("add", "copy.md")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.org", "commit", "-qm", "副本")
        self.git("rm", "copy.md")
        self.git("mv", "README.md", "new.md")
        issue = self.check("--staged", "--baseline", "HEAD", status=1)["issues"][0]
        self.assertNotIn("suggestion", issue)

    def test_changed_content_is_not_an_exact_move(self):
        self.git("mv", "README.md", "start.md")
        (self.repo / "start.md").write_text("其他文件", encoding="utf-8")
        self.git("add", "start.md")
        issue = self.check("--staged", "--baseline", "HEAD", status=1)["issues"][0]
        self.assertNotIn("suggestion", issue)

    def test_move_to_another_directory(self):
        self.git("mv", "docs/说明.md", "intro.md")
        issues = self.check("links", "--staged", "--baseline", "HEAD", status=1)["issues"]
        old_link = next(i for i in issues if i["target"] == "/docs/说明.md")
        self.assertEqual(old_link["suggestion"], "/intro.md")
        self.assertNotIn("suggestion", next(i for i in issues if i["target"] == "docs/"))

    def test_missing_baseline_fails_closed(self):
        self.assertTrue(self.check("--baseline", "no-such-ref", status=2))

    def test_github_annotation(self):
        # 逗号和百分号不能成为工作流参数分隔符，也不能生成第二条命令。
        (self.repo / "a,b%0A.md").write_text("标题\n[缺](demo%0A.png)", encoding="utf-8")
        self.git("add", ".")
        result = subprocess.run([sys.executable, "-B", str(TOOL), "--repo", str(self.repo),
                                 "--github", "--staged"], capture_output=True, encoding="utf-8",
                                env=self.env, timeout=20)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("::error file=a%2Cb%250A.md,line=2::Target missing from snapshot", result.stdout)
        self.assertEqual(len(result.stdout.splitlines()), 2)

    def test_action_outputs(self):
        # 用独立的输出文件验证后续工作流可拿到计数，已有输出必须保留。
        output = self.repo / "outputs.txt"
        output.write_text("other=1\n", encoding="utf-8")
        self.env["GITHUB_OUTPUT"] = str(output)
        self.git("rm", "docs/说明.md")
        result = subprocess.run([sys.executable, "-B", str(TOOL), "--repo", str(self.repo),
                                 "--github", "--baseline", "HEAD", "--staged"],
                                capture_output=True, encoding="utf-8", env=self.env, timeout=20)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(output.read_text(encoding="utf-8").splitlines(),
                         ["other=1", "files=1", "issues=2", "ignored=0"])

    def test_batch_boundary(self):
        for i in range(33):
            (self.repo / f"p{i:02}.md").write_text("[首页](README.md)", encoding="utf-8")
        (self.repo / "z.md").write_text("[缺](lost)", encoding="utf-8")
        self.git("add", ".")
        self.assertEqual(self.check("--staged", status=1)["issues"][0]["path"], "z.md")


if __name__ == "__main__":
    unittest.main()
