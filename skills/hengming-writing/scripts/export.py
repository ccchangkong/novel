#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""导出《衡明》正文合集（Markdown 或纯文本）。

用法：
    python export.py                     # 输出 衡明/导出/衡明-正文合集.md
    python export.py --with-waizhuan     # 连外传一起导出
    python export.py --txt               # 输出纯文本 .txt
    python export.py --out 某路径.md

排序：序章 → 卷一 → 卷二 → 卷三 → 卷四 → 卷五 → 尾声（→ 外传）。
各章只取 `---` 之后的正文，去掉给作者看的文件头。
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3] / "衡明"
VOLUMES = ["卷一", "卷二", "卷三", "卷四", "卷五"]
CN_NUM = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5,
          "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}


def cn2int(s):
    if s == "十":
        return 10
    if s.startswith("十"):
        return 10 + CN_NUM.get(s[1], 0)
    if "十" in s:
        a, b = s.split("十", 1)
        return CN_NUM.get(a, 0) * 10 + (CN_NUM.get(b, 0) if b else 0)
    return CN_NUM.get(s, 99)


def sort_key(p):
    m = re.search(r"第([一二三四五六七八九十]+)章", p.name)
    if m:
        return (0, cn2int(m.group(1)), p.name)
    m = re.match(r"(\d{4})-(\d+)", p.name)
    if m:
        return (1, int(m.group(1)), int(m.group(2)), p.name)
    return (2, 0, p.name)


def load(path):
    text = path.read_text(encoding="utf-8-sig")
    title = ""
    for line in text.splitlines():
        if line.startswith("# "):
            title = line[2:].strip()
            break
    body = text.split("\n---\n", 1)[1] if "\n---\n" in text else text
    return title, body.strip()


def md_chapter(volume, index, path):
    title, body = load(path)
    m = re.search(r"第([一二三四五六七八九十]+)章", path.stem)
    if m:
        head = f"## 第{m.group(1)}章　{title}"
    elif path.stem in ("序章", "尾声"):
        head = f"## {path.stem}"
    else:
        mm = re.match(r"(\d{4})-(\d+)", path.stem)
        head = f"## {mm.group(1)}-{mm.group(2)}　{title}" if mm else f"## {title}"
    body = re.sub(r"^##\s+", "### ", body, flags=re.M)
    return head + "\n\n" + body.strip()


def txt_chapter(volume, index, path):
    title, body = load(path)
    m = re.search(r"第([一二三四五六七八九十]+)章", path.stem)
    if m:
        head = f"第{m.group(1)}章　{title}"
    elif path.stem in ("序章", "尾声"):
        head = path.stem
    else:
        mm = re.match(r"(\d{4})-(\d+)", path.stem)
        head = f"{mm.group(1)}-{mm.group(2)}　{title}" if mm else title
    body = re.sub(r"^#{2,3}\s*", "", body, flags=re.M)
    body = re.sub(r"\n---+\n", "\n\n", body)
    return head + "\n\n" + body.strip()


def main(argv):
    as_txt = "--txt" in argv
    with_w = "--with-waizhuan" in argv
    out = None
    if "--out" in argv:
        out = Path(argv[argv.index("--out") + 1])
    if out is None:
        out = ROOT / "导出" / ("衡明-正文合集.txt" if as_txt else "衡明-正文合集.md")

    parts = ["《衡明》正文合集" if as_txt else "# 《衡明》正文合集", ""]
    toc = []
    render = txt_chapter if as_txt else md_chapter
    groups = []
    for name in ("序章",):
        p = ROOT / "正文" / f"{name}.md"
        if p.exists():
            groups.append((None, [p]))
    for vol in VOLUMES:
        d = ROOT / "正文" / vol
        if d.is_dir():
            files = sorted(d.glob("*.md"), key=sort_key)
            if files:
                groups.append((vol, files))
    for name in ("尾声",):
        p = ROOT / "正文" / f"{name}.md"
        if p.exists():
            groups.append((None, [p]))
    if with_w:
        d = ROOT / "外传"
        if d.is_dir():
            files = sorted(d.glob("*.md"), key=sort_key)
            if files:
                groups.append(("外传", files))

    for vol, files in groups:
        if vol:
            parts.append(("# " if not as_txt else "=") + f" {vol}" + ("\n" if not as_txt else ""))
            parts.append("")
        for f in files:
            toc.append(f"- {vol + '·' if vol else ''}{f.stem}")
            parts.append(render(vol, len(files), f))
            parts.append("")
    if not as_txt:
        parts.insert(2, "## 目录\n\n" + "\n".join(toc) + "\n")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(parts).rstrip() + "\n", encoding="utf-8")
    try:
        shown = out.resolve().relative_to(ROOT.parent)
    except ValueError:
        shown = out
    print(f"已导出：{shown}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
