# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Le1son
"""Check Git snapshots for cross-platform path hazards and broken local Markdown links."""
import argparse
from collections import Counter
import json
import os
import posixpath
import re
import subprocess
import sys
import unicodedata
from urllib.parse import quote, unquote


def git(repo, *args, data=None):
    # 部分克隆缺少对象时直接报错，避免检查触发后台下载。
    env = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_OPTIONAL_LOCKS="0")
    return subprocess.run(
        ["git", "-C", repo, *args], input=data, capture_output=True,
        check=True, env=env, timeout=60,
    ).stdout


def snapshot(repo, staged, ref):
    files = {}
    if staged:
        # 和空树比较可列出完整暂存快照，排除 git add -N，同时保留真正暂存的空文件。
        # 只计算空树 ID，不写入对象库，也不依赖 HEAD 或仓库的哈希算法。
        empty = git(repo, "hash-object", "-t", "tree", "--stdin", data=b"").strip().decode("ascii")
        rows = git(repo, "diff", "--cached", "--ita-invisible-in-index", "--raw", "-z",
                   "--no-abbrev", "--no-renames", "--no-relative", "--ignore-submodules=none",
                   empty, "--", ":/")
        # 禁用重命名检测后，每条记录由元数据和原始路径两个 NUL 分隔的字段组成。
        fields = iter(rows.split(b"\0"))
        for meta in fields:
            if not meta:
                continue
            _, mode, _, oid, status = meta.split()
            if status == b"U":
                raise ValueError("Unresolved merge conflict in staged index")
            path = next(fields)
            files[path.decode("utf-8")] = (mode, oid)
        return files

    tree = git(repo, "rev-parse", "--verify", "--end-of-options", ref + "^{tree}")
    rows = git(repo, "ls-tree", "--full-tree", "-rz", tree.strip().decode("ascii"))
    # 以 NUL 分隔路径，保留中文、制表符和换行符。文件内容只通过对象 ID 读取。
    for row in rows.split(b"\0"):
        if not row:
            continue
        meta, path = row.split(b"\t", 1)
        mode, _, oid = meta.split()
        files[path.decode("utf-8")] = (mode, oid)
    return files


RESERVED = re.compile(r"CON|PRN|AUX|NUL|(?:COM|LPT)[1-9¹²³]", re.I)


def path_issues(files):
    seen = {}
    checked = set()
    for path in files:
        parent = ""
        for name in path.split("/"):
            parent = posixpath.join(parent, name)
            if parent in checked:
                continue
            checked.add(parent)
            # 逐级检查才能发现 Docs/a 与 docs/b 的父目录冲突。
            key = unicodedata.normalize("NFC", parent.casefold())
            if key in seen:
                yield {"code": "collision", "path": parent, "other": seen[key]}
            else:
                seen[key] = parent
            if RESERVED.fullmatch(name.split(".", 1)[0].rstrip(" ")):
                yield {"code": "reserved", "path": parent}
            if name.endswith((" ", ".")) or re.search(r'[<>:"\\|?*\x00-\x1f]', name):
                yield {"code": "invalid-name", "path": parent}
            if len(name.encode("utf-16-le")) > 510 or len(name.encode("utf-8")) > 255:
                yield {"code": "long-name", "path": parent}


# 处理常见单行内联链接、图片和引用定义。尖括号允许空格，普通目标允许一层括号。
DEST = r'<([^>\n]+)>|((?:[^()\s<>]|\([^()\n]*\))+)'
INLINE = re.compile(r'\]\(\s*(?:' + DEST + r')\s*(?:["\x27][^\n]*?["\x27]\s*)?\)')
REFERENCE = re.compile(r'^ {0,3}\[[^\]]+\]:\s*(?:' + DEST + r')(?=\s|$)')


def local_links(text):
    fence = ""
    in_comment = False
    for number, line in enumerate(text.splitlines(), 1):
        if fence:
            if re.fullmatch(r" {0,3}" + fence[0] + "{" + str(len(fence)) + r",}\s*", line):
                fence = ""
            continue
        start = re.match(r"^ {0,3}([`]{3,}|~{3,})", line)
        if start and not in_comment:
            fence = start[1]
            continue
        # 按出现顺序跳过代码和注释，保留注释两侧的正文及原始行号。
        if in_comment:
            _, closing, line = line.partition("-->")
            if not closing:
                continue
            in_comment = False
        visible = []
        cursor = 0
        for token in re.finditer(r"(`+).*?\1|<!--.*?(?:-->|$)", line):
            visible.append(line[cursor:token.start()])
            cursor = token.end()
            if token[1] is None and not token[0].endswith("-->"):
                in_comment = True
        visible.append(line[cursor:])
        line = " ".join(visible)
        if "[" not in line:
            continue
        for pattern in (INLINE, REFERENCE):
            for match in pattern.finditer(line):
                raw = match[1] or match[2]
                if raw.startswith("//") or re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", raw):
                    continue
                # 先去掉片段和查询参数，再解码，以保留文件名中的 %23 等字符。
                target = unquote(re.split(r"[?#]", raw, 1)[0])
                if target:
                    yield number, target


def destination(path, target):
    # 只在仓库路径空间内计算，根目录写法按仓库根解释。
    folder = "" if target.startswith("/") else posixpath.dirname(path)
    return posixpath.normpath(posixpath.join(folder, target.lstrip("/")))


def encode_suggestion(path):
    # 只转义会干扰链接解析的字符，文件名中的字面百分号也要能往返解码。
    return "".join(
        quote(c) if c.isspace() or ord(c) < 0x20 or ord(c) == 0x7F or c in "%#?()<>\"'\\"
        else c for c in path
    )


def link_issues(repo, files):
    names = set(files) | {"."}
    for path in files:
        folder = posixpath.dirname(path)
        while folder and folder not in names:
            names.add(folder)
            folder = posixpath.dirname(folder)
    folded = {name.casefold(): name for name in sorted(names)}
    docs = [(path, oid) for path, (mode, oid) in files.items()
            if mode.startswith(b"100") and path.lower().endswith((".md", ".markdown"))]
    # 按批读取已记录的普通文件，跳过符号链接。每次只处理一小组对象。
    for offset in range(0, len(docs), 32):
        group = docs[offset:offset + 32]
        request = b"".join(oid + b"\n" for _, oid in group)
        block = git(repo, "cat-file", "--batch", data=request)
        cursor = 0
        for path, oid in group:
            end = block.index(b"\n", cursor)
            header = block[cursor:end].split()
            if header[:2] != [oid, b"blob"]:
                raise ValueError("Cannot read document blob. Check that all Git objects are available locally.")
            cursor = end + 1 + int(header[2]) + 1
            try:
                text = block[end + 1:cursor - 1].decode("utf-8-sig")
            except UnicodeDecodeError as exc:
                raise ValueError(f"Document is not valid UTF-8: {path!r}") from exc
            for number, target in local_links(text):
                dest = destination(path, target)
                if dest in names:
                    continue
                issue = {"path": path, "line": number, "target": target}
                if dest == ".." or dest.startswith("../"):
                    yield dict(issue, code="outside")
                elif dest.casefold() in folded:
                    yield dict(issue, code="case", expected=folded[dest.casefold()])
                else:
                    yield dict(issue, code="missing")


def scan(repo, files, check):
    if check != "links":
        yield from path_issues(files)
    if check != "paths":
        yield from link_issues(repo, files)


def issue_key(issue):
    # 行号变化不代表新增问题。同一文件中的重复链接按出现次数抵扣。
    return tuple(sorted((k, v) for k, v in issue.items() if k != "line"))


def escape_command(value):
    # 工作流命令按行解析，先转义百分号，防止文件名里的转义序列被二次解释。
    return value.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


LABEL = {
    "collision": "Case or Unicode collision",
    "reserved": "Windows reserved name",
    "invalid-name": "Windows-incompatible character or suffix",
    "long-name": "Filename segment too long",
    "case": "Link case mismatch",
    "outside": "Link escapes repository",
    "missing": "Target missing from snapshot",
}


def main(argv=None) -> int:
    # 重定向报告时仍使用 UTF-8，避免 Windows 默认代码页丢失文件名。
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("check", choices=["paths", "links", "all"], nargs="?", default="all")
    parser.add_argument("--repo", default=".", help="Local Git repository directory (default: current directory)")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--ref", default="HEAD", help="Commit, branch, or tag (default: HEAD)")
    source.add_argument("--staged", action="store_true", help="Check the entire staged snapshot")
    parser.add_argument("--baseline", metavar="REF", help="Report only issues introduced since REF")
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--github", action="store_true", help="Emit GitHub Actions file and line annotations")
    output.add_argument("--json", action="store_true", help="Print a JSON report")
    args = parser.parse_args(argv)
    try:
        files = snapshot(args.repo, args.staged, args.ref)
        previous = Counter()
        if args.baseline is not None:
            # 对比完整快照，才能发现删除图片导致未改动的 README 失效。
            base = snapshot(args.repo, False, args.baseline)
            previous.update(issue_key(i) for i in scan(args.repo, base, args.check))
        issues = []
        ignored = 0
        for issue in scan(args.repo, files, args.check):
            key = issue_key(issue)
            if previous[key]:
                previous[key] -= 1
                ignored += 1
            else:
                issues.append(issue)
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        print(f"Check failed; verify Git, ref, and UTF-8 encoding. {exc}", file=sys.stderr)
        return 2

    if args.baseline is not None and any(i["code"] == "missing" for i in issues):
        # 只在两份快照中都唯一、旧路径消失且新路径新增时提示。相同内容的副本不能证明去向。
        old_counts = Counter(oid for mode, oid in base.values() if mode.startswith(b"100"))
        new_counts = Counter(oid for mode, oid in files.values() if mode.startswith(b"100"))
        moved = {oid: path for path, (mode, oid) in files.items()
                 if mode.startswith(b"100") and path not in base and old_counts[oid] == new_counts[oid] == 1}
        for issue in issues:
            if issue["code"] != "missing":
                continue
            old = base.get(destination(issue["path"], issue["target"]))
            if old and old[0].startswith(b"100") and old[1] in moved:
                # 沿用原链接的起点，仅替换路径，不附加查询参数或片段。
                path = "/" + moved[old[1]]
                if not issue["target"].startswith("/"):
                    path = posixpath.relpath(path, posixpath.dirname("/" + issue["path"]))
                issue["suggestion"] = encode_suggestion(path)

    # 仅在 Action 明确提供输出文件时写入计数，不向后续步骤传递文档或路径。
    if args.github and os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output_file:
            print(f"files={len(files)}", file=output_file)
            print(f"issues={len(issues)}", file=output_file)
            print(f"ignored={ignored}", file=output_file)

    if args.json:
        report = {"files": len(files), "issues": issues}
        if args.baseline is not None:
            report.update(baseline=args.baseline, ignored=ignored)
        print(json.dumps(report))
    else:
        for issue in issues:
            location = ascii(issue["path"]) if not issue["path"].isprintable() else issue["path"]
            if "line" in issue:
                location += f":{issue['line']}"
            detail = " → ".join(repr(issue[k]) for k in ("target", "expected", "other") if k in issue)
            message = f"{LABEL[issue['code']]}  {detail}".rstrip()
            if "suggestion" in issue:
                message += f"  Suggested path: {issue['suggestion']}"
            if args.github:
                path = escape_command(issue["path"]).replace(":", "%3A").replace(",", "%2C")
                line = f",line={issue['line']}" if "line" in issue else ""
                print(f"::error file={path}{line}::{escape_command(message)}")
            else:
                print(f"{location}  {message}")
        if args.baseline is None:
            print(f"Snapshot has {len(files)} files, {len(issues)} issues found.")
        else:
            print(f"Snapshot has {len(files)} files, {len(issues)} new issues, {ignored} baseline issues ignored.")
    return 1 if issues else 0


if __name__ == "__main__":
    sys.exit(main())
