#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""中英混排排版检查：把「看着别扭但说不出哪不对」的地方指出来。

用法:
    python scripts/typography_lint.py <文件或目录> [...]
    python scripts/typography_lint.py docs/ --fix        # 只修 T001 中英间距
    python scripts/typography_lint.py docs/ --json
    python scripts/typography_lint.py docs/ --ext .md,.txt

退出码: 0 无问题；1 存在问题（--fix 后仍有未修复项也算）。
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

CJK = re.compile(r"[\u4e00-\u9fff]")
LATIN_DIGIT = re.compile(r"[A-Za-z0-9]")
HALF_PUNCT = ",;:?!"
FULL_PUNCT = "，。；：？！"
DEFAULT_EXT = (".md", ".txt", ".rst", ".markdown")

RULES = {
    "T001": "汉字与字母/数字之间缺空格",
    "T002": "中文语境里用了半角标点",
    "T003": "英文/数字后面用了全角标点",
    "T004": "标点重复",
    "T005": "省略号用了三个点，应为 …",
    "T006": "破折号用了 --，应为 ——",
}


def split_code_spans(line: str) -> list:
    """把一行拆成 [(片段, 是否行内代码)]，行内代码不检查也不修。"""
    parts, i = [], 0
    while i < len(line):
        if line[i] == "`":
            j = line.find("`", i + 1)
            if j == -1:
                parts.append((line[i:], False))
                break
            parts.append((line[i:j + 1], True))
            i = j + 1
        else:
            j = line.find("`", i)
            if j == -1:
                parts.append((line[i:], False))
                break
            parts.append((line[i:j], False))
            i = j
    return parts


def check_segment(seg: str) -> list:
    """返回 [(列号, 规则, 片段)]。"""
    hits = []
    for i in range(len(seg) - 1):
        a, b = seg[i], seg[i + 1]
        if (CJK.match(a) and LATIN_DIGIT.match(b)) or (LATIN_DIGIT.match(a) and CJK.match(b)):
            hits.append((i + 1, "T001", seg[max(0, i - 6):i + 7]))
    for i, ch in enumerate(seg):
        prev = seg[i - 1] if i else ""
        nxt = seg[i + 1] if i + 1 < len(seg) else ""
        if ch in HALF_PUNCT and CJK.match(prev or " "):
            hits.append((i + 1, "T002", seg[max(0, i - 8):i + 6]))
        elif ch == "." and CJK.match(prev or " ") and (not nxt or CJK.match(nxt) or nxt in "」』）"):
            hits.append((i + 1, "T002", seg[max(0, i - 8):i + 6]))
        if ch in FULL_PUNCT and LATIN_DIGIT.match(prev or " "):
            hits.append((i + 1, "T003", seg[max(0, i - 8):i + 6]))
    for m in re.finditer(r"([，。！？；：,;!?;:])\1+", seg):
        hits.append((m.start() + 1, "T004", m.group(0)))
    for m in re.finditer(r"(?<![.A-Za-z0-9_])\.\.\.(?![.A-Za-z0-9_])", seg):
        hits.append((m.start() + 1, "T005", seg[max(0, m.start() - 6):m.end() + 6]))
    for m in re.finditer(r"(?<![A-Za-z0-9_-])--(?![A-Za-z0-9_-])", seg):
        if CJK.search(seg):
            hits.append((m.start() + 1, "T006", seg[max(0, m.start() - 6):m.end() + 6]))
    return hits


def fix_spacing(seg: str) -> str:
    """在汉字与字母/数字之间补一个空格。"""
    out = []
    for i, ch in enumerate(seg):
        if i:
            a, b = seg[i - 1], ch
            if (CJK.match(a) and LATIN_DIGIT.match(b)) or (LATIN_DIGIT.match(a) and CJK.match(b)):
                out.append(" ")
        out.append(ch)
    return "".join(out)


def lint_file(path: Path, fix: bool) -> tuple:
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return [], [f"无法读取: {exc}"], False

    findings, changed = [], False
    out_lines = []
    in_fence = False

    for lineno, line in enumerate(text.splitlines(), 1):
        stripped = line.lstrip()
        if stripped.startswith("```") or stripped.startswith("~~~"):
            in_fence = not in_fence
            out_lines.append(line)
            continue
        if in_fence:
            out_lines.append(line)
            continue

        parts = split_code_spans(line)
        new_parts = []
        for seg, is_code in parts:
            if is_code:
                new_parts.append(seg)
                continue
            for col, rule, snippet in check_segment(seg):
                findings.append({
                    "file": str(path), "line": lineno, "col": col,
                    "rule": rule, "message": RULES[rule], "snippet": snippet.strip(),
                })
            if fix:
                fixed = fix_spacing(seg)
                if fixed != seg:
                    changed = True
                new_parts.append(fixed)
            else:
                new_parts.append(seg)
        out_lines.append("".join(new_parts))

    if fix and changed:
        original = text
        new_text = "\n".join(out_lines)
        if text.endswith("\n"):
            new_text += "\n"
        if new_text != original:
            path.write_text(new_text, encoding="utf-8", newline="\n")

    return findings, [], changed


def collect(paths: list, exts: tuple) -> list:
    files = []
    for p in paths:
        if p.is_dir():
            files += [f for f in sorted(p.rglob("*")) if f.is_file() and f.suffix.lower() in exts]
        elif p.is_file():
            files.append(p)
    return files


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    fix = "--fix" in argv
    as_json = "--json" in argv
    exts = DEFAULT_EXT
    targets = []
    skip_next = False
    for i, a in enumerate(argv):
        if skip_next:
            skip_next = False
            continue
        if a == "--ext" and i + 1 < len(argv):
            exts = tuple(x if x.startswith(".") else "." + x for x in argv[i + 1].split(","))
            skip_next = True
        elif not a.startswith("--"):
            targets.append(Path(a).expanduser())

    if not targets:
        print("用法: python scripts/typography_lint.py <文件或目录> [--fix] [--json] [--ext .md,.txt]",
              file=sys.stderr)
        return 2

    files = collect(targets, exts)
    if not files:
        print(f"未找到可检查的文件（扩展名 {', '.join(exts)}）", file=sys.stderr)
        return 2

    all_findings, errors, fixed_count = [], [], 0
    for f in files:
        found, errs, changed = lint_file(f, fix)
        all_findings += found
        errors += errs
        if changed:
            fixed_count += 1

    if as_json:
        print(json.dumps({"files": len(files), "fixed": fixed_count,
                          "findings": all_findings, "errors": errors},
                         ensure_ascii=False, indent=2))
    else:
        by_rule = {}
        for item in all_findings:
            by_rule[item["rule"]] = by_rule.get(item["rule"], 0) + 1
            rel = item["file"]
            print(f"{rel}:{item['line']}:{item['col']}  [{item['rule']}] {item['message']}")
            print(f"    {item['snippet']}")
        for e in errors:
            print(f"! {e}")
        print()
        print("—" * 52)
        print(f"文件 {len(files)} 个，问题 {len(all_findings)} 处"
              + (f"，已修复 {fixed_count} 个文件的间距" if fix else ""))
        if by_rule:
            print("分布: " + "  ".join(f"{k}×{v}" for k, v in sorted(by_rule.items())))
        if fix:
            print("提示: --fix 只处理 T001 中英间距；其余需人工判断")

    return 1 if all_findings else 0


if __name__ == "__main__":
    sys.exit(main())
