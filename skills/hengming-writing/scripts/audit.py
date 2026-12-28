#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《衡明》项目体检（只读，不改任何文件）。

用法：
    python audit.py
    python audit.py --strict    # 有警告也返回 1

检查项：
1. 正文命名与文件头字段是否齐全（时间／地点／人物／主线位置／本章节次）；
2. 文内 md 链接是否都能落到实际文件；
3. 大纲/05 的“已写正文”是否覆盖全部正文文件；
4. 章节命名规范（卷一至卷三 第N章-标题.md；卷四、卷五 年份-序号-标题.md）；
5. 章内节序列连续；每章汉字数；
6. 跨章长句重复（>=16 个汉字）；
7. 索引／进度看板是否落后于正文（需重跑 build_index.py）；
8. 事实卡覆盖情况（提示，不算错误）。
"""
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3] / "衡明"
REPO = ROOT.parent
REQUIRED = ("时间", "地点", "人物", "主线位置")
VOLUMES = ["卷一", "卷二", "卷三", "卷四", "卷五"]


def cn2int(s):
    cn = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5,
          "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}
    if s == "十":
        return 10
    if s.startswith("十"):
        return 10 + cn.get(s[1], 0)
    if "十" in s:
        a, b = s.split("十", 1)
        return cn.get(a, 0) * 10 + (cn.get(b, 0) if b else 0)
    return cn.get(s, 99)


def body_of(text):
    return text.split("\n---\n", 1)[1] if "\n---\n" in text else text


def main(argv):
    errors, warns = [], []
    chapters = []
    for name in ("序章", "尾声"):
        p = ROOT / "正文" / f"{name}.md"
        if p.exists():
            chapters.append((None, p))
    for vol in VOLUMES:
        d = ROOT / "正文" / vol
        if d.is_dir():
            for p in sorted(d.glob("*.md")):
                chapters.append((vol, p))

    # 1/4/5 命名、文件头、节序、字数
    for vol, p in chapters:
        if vol in ("卷一", "卷二", "卷三"):
            if not re.fullmatch(r"第[一二三四五六七八九十]+章-.+\.md", p.name):
                errors.append(f"命名不符：{p.relative_to(ROOT)}（卷一至卷三应为 第N章-标题.md）")
        elif vol in ("卷四", "卷五"):
            if not re.fullmatch(r"\d{4}-\d{2}-.+\.md", p.name):
                errors.append(f"命名不符：{p.relative_to(ROOT)}（卷四、卷五应为 年份-序号-标题.md）")
        text = p.read_text(encoding="utf-8-sig")
        body = body_of(text)
        header = text[:len(text) - len(body)]
        required = list(REQUIRED)
        if vol is not None and re.search(r"^##\s*一、", body, flags=re.M):
            required.append("本章节次")
        for field in required:
            if not re.search(rf"^>\s*\*\*{field}\*\*[：:]", header, flags=re.M):
                errors.append(f"缺文件头 **{field}**：{p.relative_to(ROOT)}")
        secs = re.findall(r"^##\s*([一二三四五六七八九十]+)、", body, flags=re.M)
        nums = [cn2int(s) for s in secs]
        if nums and nums != list(range(1, len(nums) + 1)):
            warns.append(f"节序不连续（{nums}）：{p.relative_to(ROOT)}")

    # 2 链接检查
    md_files = [REPO / "README.md", ROOT / "大纲精简版.md", ROOT / "索引.md",
                ROOT / "进度看板.md"]
    md_files += sorted((ROOT / "大纲").glob("*.md"))
    md_files += sorted((ROOT / "角色卡").glob("*.md"))
    md_files += sorted((ROOT / "事实卡").rglob("*.md"))
    for f in md_files:
        if not f.exists():
            continue
        t = f.read_text(encoding="utf-8-sig")
        for target in re.findall(r"\]\(([^)]+)\)", t):
            if target.startswith(("http://", "https://", "#")):
                continue
            target = target.split("#", 1)[0].strip()
            if not target:
                continue
            if not (f.parent / target).exists():
                errors.append(f"断链：{f.relative_to(REPO)} → {target}")

    # 3 05 已写正文覆盖
    summary = ROOT / "大纲" / "05-外传与总结.md"
    if summary.exists():
        t = summary.read_text(encoding="utf-8-sig")
        linked = set()
        for target in re.findall(r"\]\((\.\./正文/[^)]+)\)", t):
            linked.add((summary.parent / target).resolve())
        actual = {p.resolve() for vol, p in chapters}
        for p in sorted(actual - linked):
            warns.append(f"05 已写正文未收录：{p.relative_to(ROOT)}")

    # 6 跨章长句重复
    sent_map = defaultdict(set)
    for vol, p in chapters:
        body = body_of(p.read_text(encoding="utf-8-sig"))
        for seg in re.split(r"[。！？!?\n]", body):
            seg = seg.strip("“”\"'‘’ ")
            seg = re.sub(r"\s+", "", seg)
            if len(re.findall(r"[\u4e00-\u9fff]", seg)) >= 16:
                sent_map[seg].add(p.relative_to(ROOT).as_posix())
    dups = [(s, ps) for s, ps in sent_map.items() if len(ps) > 1]
    if dups:
        warns.append(f"跨章重复长句 {len(dups)} 条（举 3 条）：")
        for s, ps in dups[:3]:
            warns.append(f"  “{s[:28]}…” 见于 {', '.join(sorted(ps))}")

    # 7 索引是否最新
    idx_script = Path(__file__).resolve().parent / "build_index.py"
    r = subprocess.run([sys.executable, str(idx_script), "--check"],
                       capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        warns.append("索引/进度看板落后于正文，请运行 build_index.py 重新生成。")

    # 8 事实卡覆盖
    missing_cards = []
    for vol, p in chapters:
        card = (ROOT / "事实卡" / f"{p.stem}.md" if vol is None
                else ROOT / "事实卡" / vol / p.name)
        if not card.exists():
            missing_cards.append(f"{vol or ''}{p.stem}".strip("/"))
    if missing_cards:
        warns.append(f"事实卡待补 {len(missing_cards)} 篇（不阻断）："
                     + "、".join(missing_cards[:12])
                     + ("…" if len(missing_cards) > 12 else ""))

    total = sum(len(re.findall(r"[\u4e00-\u9fff]", body_of(p.read_text(encoding='utf-8-sig'))))
                for vol, p in chapters)
    print(f"正文 {len(chapters)} 篇，{total} 汉字。")
    if errors:
        print(f"\n[错误] {len(errors)} 条：")
        for e in errors:
            print("  - " + e)
    if warns:
        print(f"\n[提示] {len(warns)} 条：")
        for w in warns:
            print("  - " + w)
    if not errors and not warns:
        print("全部通过。")
    if errors:
        return 1
    if "--strict" in argv and warns:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
