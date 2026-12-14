#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""衡明正文机械检查。

用法：
    python check.py 正文/卷一
    python check.py 正文/卷一/第八章-炸膛.md

检查项：
1. 汉字数、节数、引号开头行占比（整卷 >55% 提示）；
2. 连续纯台词段（只含“……”的行，>=5 轮提示，规则上限 4 轮）；
3. 退场/停顿口癖与动作模板频次（按卷合计，对照 对话去AI味.md 的频率上限）；
4. 禁用称呼（大人 / 臣妾 / 老板娘）。
只报数，不改稿。阈值针对整卷，传入单章时频次仅作参考。
"""
import re
import sys
from collections import Counter
from pathlib import Path

TICS = {
    "退出去": 15,
    "看了一会儿": 8,
    "停了一下": 5,
    "没有立刻": 8,
    "笑了一下": 10,
    "低下去": 10,
    "又停住": 4,
    "走到门口": 8,
    "回头": 12,
    "愣了一下": 5,
    "看了很久": 5,
    "把笔搁下": 4,
    "手停在": 2,
    "按住被风吹起的纸": 2,
}

BANNED = ("大人", "臣妾", "老板娘")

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


def load_body(path):
    text = path.read_text(encoding="utf-8-sig")
    parts = re.split(r"\n---\n", text, maxsplit=1)
    return parts[1] if len(parts) == 2 else text


def content_lines(body):
    out = []
    for raw in body.splitlines():
        line = raw.strip()
        if not line or line == "---" or line.startswith("#"):
            continue
        if line.startswith("（") and line.endswith("完）"):
            continue
        out.append(line)
    return out


def analyze(path):
    body = load_body(path)
    lines = content_lines(body)
    han = len(re.findall(r"[\u4e00-\u9fff]", body))
    sections = len(re.findall(r"^##\s+", body, flags=re.M))
    speech = sum(1 for ln in lines if ln.startswith("“"))
    ratio = speech / len(lines) if lines else 0.0

    max_run = 0
    long_runs = 0
    run = 0
    for ln in lines:
        pure_quote = bool(re.fullmatch(r"“[^”]*”", ln))
        if pure_quote:
            run += 1
            max_run = max(max_run, run)
        else:
            if run >= 5:
                long_runs += 1
            run = 0
    if run >= 5:
        long_runs += 1

    tic_counts = {k: body.count(k) for k in TICS}
    banned = {k: body.count(k) for k in BANNED}
    return {
        "path": path,
        "han": han,
        "sections": sections,
        "lines": len(lines),
        "ratio": ratio,
        "max_run": max_run,
        "long_runs": long_runs,
        "tics": tic_counts,
        "banned": banned,
    }


def collect(targets):
    files = []
    for t in targets:
        p = Path(t)
        if p.is_dir():
            files.extend(sorted(p.glob("*.md"), key=sort_key))
        elif p.is_file():
            files.append(p)
        else:
            print(f"找不到：{p}")
    return files


def main(argv):
    targets = argv[1:] or [str(Path.cwd())]
    files = collect(targets)
    if not files:
        print("没有找到 md 文件。")
        return 0

    results = [analyze(p) for p in files]
    total_tics = Counter()
    total_banned = Counter()
    for r in results:
        total_tics.update(r["tics"])
        total_banned.update(r["banned"])

    print("== 衡明正文机械检查 ==")
    print(f"{'文件':<24}{'汉字':>6}{'节':>3}{'引号行%':>9}{'最长纯台词':>10}{'纯台词段>=5':>12}")
    for r in results:
        print(f"{r['path'].name:<24}{r['han']:>6}{r['sections']:>3}"
              f"{r['ratio']*100:>8.0f}%{r['max_run']:>10}{r['long_runs']:>12}")

    total_han = sum(r["han"] for r in results)
    print(f"\n合计：{len(results)} 个文件，{total_han} 汉字")

    warn = False
    print("\n-- 对话形态 --")
    for r in results:
        notes = []
        if r["ratio"] > 0.55:
            notes.append(f"引号开头行占 {r['ratio']*100:.0f}%（整卷上限 55%）")
        if r["long_runs"]:
            notes.append(f"纯台词段 >=5 轮 {r['long_runs']} 段（最长 {r['max_run']} 轮，规则上限 4 轮）")
        if notes:
            warn = True
            print(f"[提示] {r['path'].name}：" + "；".join(notes))
    if not any(r["ratio"] > 0.55 or r["long_runs"] for r in results):
        print("未超提示线。")

    print("\n-- 口癖/动作模板（按本次传入文件合计）--")
    tic_warn = False
    for k, limit in TICS.items():
        n = total_tics.get(k, 0)
        flag = ""
        if n > limit:
            flag = f"  [超上限 {limit}]"
            tic_warn = True
        print(f"{k:<10} {n:>4}{flag}")
    if not tic_warn:
        print("均在上限内。")

    print("\n-- 禁用称呼 --")
    bad = {k: v for k, v in total_banned.items() if v}
    if bad:
        warn = True
        for k, v in bad.items():
            print(f"[提示] “{k}” {v} 处。")
    else:
        print("未出现大人／臣妾／老板娘。")

    print("\n提示：脚本只报数，不改稿；引号行占比和口癖上限针对整卷，传给单章时频次仅供参考。")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
