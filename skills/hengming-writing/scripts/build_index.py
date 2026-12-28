#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成《衡明》索引与进度看板。

用法：
    python build_index.py            # 重新生成 衡明/索引.md 与 衡明/进度看板.md
    python build_index.py --check    # 只报告不一致，不写文件

读取：
    - 衡明/正文/卷X/*.md、序章.md、尾声.md、外传/*.md
    - 各文件头 > **时间** / **地点** / **人物** / **主线位置** / **本章节次**
输出：
    - 衡明/索引.md        章节总表 / 主要人物出场索引 / 道具与意象索引
    - 衡明/进度看板.md    各卷章数、汉字数、逐章字数、事实卡覆盖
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


# 主要人物 → 文件头“人物”行里可能出现的写法（严格整词匹配，不做子串匹配）
CHARACTERS = [
    ("陆辰（嘉靖帝／主角）", ["主角", "皇帝", "陆辰", "嘉靖帝", "嘉靖", "陈长生"]),
    ("陈芸娘", ["陈芸娘"]),
    ("沈清漪", ["沈清漪"]),
    ("方皇后", ["方皇后"]),
    ("陈念生", ["陈念生"]),
    ("陈芸生", ["陈芸生", "芸生"]),
    ("沈鹤龄", ["沈鹤龄"]),
    ("严嵩", ["严嵩"]),
    ("严世蕃", ["严世蕃"]),
    ("周守正", ["周守正"]),
    ("张居正", ["张居正"]),
    ("海瑞", ["海瑞"]),
    ("裕王", ["裕王", "朱载垕"]),
    ("景王", ["景王", "朱载圳"]),
    ("陈皇后", ["陈皇后"]),
    ("张皇后", ["张皇后"]),
    ("慈寿皇太后", ["慈寿皇太后"]),
    ("张璁", ["张璁"]),
    ("杨廷和", ["杨廷和"]),
    ("徐阶", ["徐阶"]),
    ("高拱", ["高拱"]),
    ("丁汝夔", ["丁汝夔"]),
    ("鲁守业", ["鲁守业"]),
    ("赵明理", ["赵明理"]),
    ("李守拙", ["李守拙"]),
    ("朱纨", ["朱纨"]),
    ("夏言", ["夏言"]),
    ("曾铣", ["曾铣"]),
    ("贺勇", ["贺勇"]),
    ("李二", ["李二"]),
    ("老河龟", ["老河龟"]),
    ("盐老虎", ["盐老虎"]),
    ("王铁山", ["王铁山"]),
    ("王石头", ["王石头"]),
    ("王小石", ["王小石"]),
]

# 道具 / 意象 / 制度关键词（用于反查出现在哪些章）
KEYWORDS = [
    ("护膝", ["护膝"]),
    ("私尺匣（尺匣）", ["私尺匣", "尺匣", "私尺"]),
    ("小册子（主角私记）", ["小册子"]),
    ("木梳", ["木梳"]),
    ("摇床", ["摇床"]),
    ("錾子", ["錾子"]),
    ("试炉录", ["试炉录"]),
    ("铁函", ["铁函"]),
    ("户帖", ["户帖"]),
    ("身契", ["身契"]),
    ("铜镜", ["铜镜"]),
    ("手炉", ["手炉"]),
    ("蜂窝煤／煤饼", ["蜂窝煤", "煤饼"]),
    ("算盘", ["算盘"]),
    ("粥", ["粥"]),
    ("铜尺", ["铜尺"]),
    ("官尺", ["官尺"]),
    ("定装弹药", ["定装"]),
    ("手榴弹", ["手榴弹"]),
    ("燧发枪", ["燧发枪"]),
    ("铁甲舰", ["铁甲舰"]),
    ("电报", ["电报"]),
    ("机要院", ["机要院"]),
    ("格物院", ["格物院"]),
    ("火器营", ["火器营"]),
    ("选锋营", ["选锋营"]),
]


def load_chapter(path, volume):
    text = path.read_text(encoding="utf-8-sig")
    title = ""
    meta = {}
    for line in text.splitlines():
        if line.startswith("# ") and not title:
            title = line[2:].strip()
        m = re.match(r"^>\s*\*\*(.+?)\*\*[：:]\s*(.*)$", line.strip())
        if m and m.group(1) not in meta:
            meta[m.group(1)] = m.group(2).strip()
    if "\n---\n" in text:
        body = text.split("\n---\n", 1)[1]
    else:
        body = text
    sections = re.findall(r"^##\s+(.*)$", body, flags=re.M)
    han = len(re.findall(r"[\u4e00-\u9fff]", body))
    rel = path.relative_to(ROOT).as_posix()
    if path.stem == "序章":
        short, label = "序章", "序章"
    elif path.stem == "尾声":
        short, label = "尾声", "尾声"
    else:
        m = re.search(r"第([一二三四五六七八九十]+)章", path.stem)
        if m:
            num = m.group(1)
            short = f"{volume}·第{num}章"
            label = f"{volume}·第{num}章　{title}"
        else:
            m = re.match(r"(\d{4})-(\d+)-(.+)", path.stem)
            short = f"{volume}·{m.group(1)}-{m.group(2)}" if m else f"{volume}·{path.stem}"
            label = f"{volume}·{title}"
    return {
        "path": path, "rel": rel, "volume": volume, "title": title,
        "meta": meta, "body": body, "sections": sections,
        "han": han, "short": short, "label": label,
    }


def collect():
    chapters = []
    p = ROOT / "正文" / "序章.md"
    if p.exists():
        chapters.append(load_chapter(p, ""))
    for vol in VOLUMES:
        d = ROOT / "正文" / vol
        if d.is_dir():
            for p in sorted(d.glob("*.md"), key=sort_key):
                chapters.append(load_chapter(p, vol))
    p = ROOT / "正文" / "尾声.md"
    if p.exists():
        chapters.append(load_chapter(p, ""))
    d = ROOT / "外传"
    if d.is_dir():
        for p in sorted(d.glob("*.md"), key=sort_key):
            chapters.append(load_chapter(p, "外传"))
    return chapters


def roster_tokens(meta):
    line = meta.get("人物", "")
    parts = re.split(r"[；;、]", line)
    out = []
    for tok in parts:
        tok = re.sub(r"[（(].*$", "", tok).strip()
        if tok:
            out.append(tok)
    return out


def build(chapters):
    main_chs = [c for c in chapters if c["volume"] != "外传"]
    waizhuan = [c for c in chapters if c["volume"] == "外传"]
    fixed = [c for c in main_chs if c["volume"] in VOLUMES]
    preface = [c for c in main_chs if c["volume"] not in VOLUMES]
    total_han = sum(c["han"] for c in main_chs)
    wz_han = sum(c["han"] for c in waizhuan)

    # 索引.md
    lines = ["# 索引", "",
             "> 由 `skills/hengming-writing/scripts/build_index.py` 自动生成，勿手改。",
             "> 章节顺序按现行命名：卷一至卷三 `第N章-标题.md`，卷四、卷五 `年份-序号-标题.md`。",
             "> 人物索引只认各章文件头 `**人物**：` 一行；道具索引按正文全文计数。", ""]

    lines += ["## 章节总表", "",
              "| 卷 | 章 | 时间 | 节数 | 汉字 | 地点 | 文件 |",
              "|---|---|---|---:|---:|---|---|"]
    for c in chapters:
        m = c["meta"]
        lines.append(
            f"| {c['volume'] or '—'} | {c['short'].replace(c['volume'] + '·', '')} | "
            f"{m.get('时间', '')} | {len(c['sections'])} | {c['han']} | "
            f"{m.get('地点', '')} | [{c['path'].name}]({c['rel']}) |")
    lines += ["", f"合计：正文（序章、尾声、卷一至卷五）{len(main_chs)} 篇，{total_han} 汉字；"
                  f"外传 {len(waizhuan)} 篇，{wz_han} 汉字。", ""]

    lines += ["## 主要人物出场索引", "",
              "| 人物 | 首次出场 | 出场章节 |",
              "|---|---|---|"]
    for disp, aliases in CHARACTERS:
        hits = []
        for c in fixed:
            toks = roster_tokens(c["meta"])
            if any(t == a or t.endswith(a) for t in toks for a in aliases):
                hits.append(c)
        if not hits:
            continue
        first = hits[0]["short"]
        cells = "、".join(f"[{c['short']}]({c['rel']})" for c in hits)
        lines.append(f"| {disp} | {first} | {cells} |")
    lines.append("")

    lines += ["## 道具与意象索引", "",
              "| 道具／意象 | 出现次数 | 出现章节（次数） |",
              "|---|---:|---|"]
    for disp, kws in KEYWORDS:
        hits = []
        total = 0
        for c in chapters:
            n = sum(c["body"].count(k) for k in kws)
            if n:
                total += n
                hits.append(f"[{c['short']}]({c['rel']})({n})")
        if total:
            lines.append(f"| {disp} | {total} | {'、'.join(hits)} |")
        else:
            lines.append(f"| {disp} | 0 | — |")
    lines.append("")

    index_md = "\n".join(lines)

    # 进度看板.md
    pl = ["# 进度看板", "",
          "> 由 `skills/hengming-writing/scripts/build_index.py` 自动生成，勿手改。",
          "> 章数、字数以 `正文/` 实际文件为准；计划章数见 `大纲/06-章节目录·全五卷.md`。", ""]
    pl += ["## 总览", "",
           f"- 正文（序章、尾声、卷一至卷五）：{len(main_chs)} 篇，{total_han} 汉字。",
           f"- 外传：{len(waizhuan)} 篇，{wz_han} 汉字。", ""]
    pl += ["| 卷 | 已写章数 | 汉字 | 事实卡 |",
           "|---|---:|---:|---|"]
    groups = [("序章／尾声", preface)]
    groups += [(vol, [c for c in fixed if c["volume"] == vol]) for vol in VOLUMES]
    groups.append(("外传", waizhuan))
    for name, group in groups:
        if not group:
            continue
        han = sum(c["han"] for c in group)
        if name == "外传":
            pl.append(f"| 外传 | {len(group)} | {han} | — |")
            continue
        cards = sum(1 for c in group if fact_card_path(c).exists())
        pl.append(f"| {name} | {len(group)} | {han} | {cards}/{len(group)} |")
    pl.append("")

    pl += ["## 逐章", "",
           "| 卷 | 章 | 汉字 | 节数 | 事实卡 | 文件 |",
           "|---|---|---:|---:|---|---|"]
    for c in main_chs:
        card = "有" if fact_card_path(c).exists() else "—"
        short = c["short"].split("·")[-1]
        pl.append(
            f"| {c['volume'] or '—'} | {short} | {c['han']} | {len(c['sections'])} | "
            f"{card} | [{c['path'].name}]({c['rel']}) |")
    pl.append("")
    board_md = "\n".join(pl)
    return index_md, board_md


def fact_card_path(c):
    if c["volume"] == "外传":
        return ROOT / "事实卡" / "（无）" / c["path"].name
    if c["path"].stem in ("序章", "尾声"):
        return ROOT / "事实卡" / f"{c['path'].stem}.md"
    return ROOT / "事实卡" / c["volume"] / c["path"].name


def main(argv):
    chapters = collect()
    if not chapters:
        print(f"找不到正文：{ROOT}")
        return 1
    index_md, board_md = build(chapters)
    index_path = ROOT / "索引.md"
    board_path = ROOT / "进度看板.md"
    if "--check" in argv:
        stale = []
        for p, content in ((index_path, index_md), (board_path, board_md)):
            old = p.read_text(encoding="utf-8-sig") if p.exists() else ""
            if old.replace("\r\n", "\n").strip() != content.strip():
                stale.append(p.name)
        if stale:
            print("需重新生成：" + "、".join(stale))
            return 1
        print("索引与进度看板均为最新。")
        return 0
    index_path.write_text(index_md, encoding="utf-8")
    board_path.write_text(board_md, encoding="utf-8")
    main_chs = [c for c in chapters if c["volume"] != "外传"]
    print(f"已生成 {index_path.name}、{board_path.name}（正文 {len(main_chs)} 篇，"
          f"{sum(c['han'] for c in main_chs)} 汉字）。")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
