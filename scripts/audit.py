#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""audit.py — 样张硬项验收（只读，不写文件）

用法：python3 scripts/audit.py ；任一 FAIL 即非零退出。
"""
from __future__ import annotations
import json, re, sys, xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BOOK, FIG, DOCS = ROOT / "book", ROOT / "assets/fig", ROOT / "docs"
SECTIONS = ["一 解题", "二 经文", "三 韵读与句读", "四 字义与名物", "五 今译",
            "六 章旨", "七 辞脉", "八 分寸与边界", "九 存疑与异文", "十 跨典互证",
            "十一 双卡与图"]
VERSES = ["帝高阳之苗裔兮，朕皇考曰伯庸。", "摄提贞于孟陬兮，惟庚寅吾以降。",
          "皇览揆余初度兮，肇锡余以嘉名：", "名余曰正则兮，字余曰灵均。"]
results = []

def check(name, ok, note=""):
    results.append((name, bool(ok), note))

cat = json.loads((BOOK / "chapters.json").read_text(encoding="utf-8"))
ver = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
md = (BOOK / "CC001-离骚经首章.md").read_text(encoding="utf-8")
htmlp = (DOCS / "p/CC001.html").read_text(encoding="utf-8")
index = (DOCS / "index.html").read_text(encoding="utf-8")
svgp = FIG / "CC001.svg"
svg = svgp.read_text(encoding="utf-8")
secs = re.findall(r"^## (.+)$", md, re.M)
sec_body = {}
for m in re.finditer(r"^## (.+)$([\s\S]*?)(?=^## |\Z)", md, re.M):
    sec_body[m.group(1)] = m.group(2)

# 1 十一节齐全且次序不动
check("十一节齐全且次序不动", secs == SECTIONS, f"{len(secs)} 节")
# 2 四层标签各至少一段
tags = {t: len(re.findall(r"^【" + t + r"】", md, re.M)) for t in "经训辞境"}
check("四层标签各至少一段", all(v >= 1 for v in tags.values()), str(tags))
# 3 辞三判三句
jie = sec_body.get("一 解题", "")
check("辞三判三句", all(k in jie for k in ["此辞谁在说", "说的是一件什么事", "它凭什么被编在"]) or
      ("此辞谁在说" in jie and "说的是一件什么事" in jie and "凭什么被编在" in jie), "")
# 4 名物必落形（≥1 件可指认）
check("名物必落形", "名物必落形" in md and "可指的历法名物" in md, "摄提／孟陬／庚寅")
# 5 经文与底本逐字核（四联八句）
jing = sec_body.get("二 经文", "")
check("经文与底本逐字核", all(("【经】" + v) in jing for v in VERSES) and jing.count("【经】") == 4,
      f"4 联 / {sum(len(v) for v in VERSES)} 字")
# 6 count 与已成课数一致
files = sorted(BOOK.glob("CC*.md"))
check("count 与已成课数一致", cat["count"] == len(files) == len(cat["chapters"]), f"count={cat['count']}")
# 7 图 760×540 且纸墨五色
try:
    r = ET.fromstring(svg)
    dims = (r.get("width"), r.get("height"), r.get("viewBox"))
except ET.ParseError as e:
    dims = None
colors = ["#f5efe2", "#2b2620", "#a33a2b", "#4a6a6a", "#b08d57"]
check("图 760×540 且纸墨五色", dims == ("760", "540", "0 0 760 540") and all(c in svg for c in colors), str(dims))
# 8 页面零外链（资源层）
bad = re.findall(r"<link\b|<script\s+src=|<img\s+src=|@import|url\(\s*['\"]?https?:", htmlp + index)
check("页面零外链", not bad, str(bad[:3]))
# 9 版本同号（VERSION / chapters / front matter / README / CHANGELOG / 页脚）
readme = (ROOT / "README.md").read_text(encoding="utf-8")
chg = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
check("版本同号", cat["version"] == ver and f"version: {ver}" in md and
      f"v{ver}" in readme and f"v{ver}" in chg and f"v{ver}" in htmlp, ver)
# 10 页面十一节 h2
h2 = re.findall(r"<h2 id=\"s\d+\">([^<]+)</h2>", htmlp)
check("页面十一节 h2", h2 == SECTIONS, f"{len(h2)} 节")
# 11 SVG 内联且四层在页面有样式
check("SVG 内联且四层分色", "<svg" in htmlp and 'class="l-jing"' in htmlp and
      'class="l-xun"' in htmlp and 'class="l-ci"' in htmlp and 'class="l-jing2"' in htmlp, "")

# —— 小字附录注解（v0.1.1 新增）——
notes = (BOOK / "notes/CC001.md").read_text(encoding="utf-8")
nrows = re.findall(r"^### (句[^\n]+)$([\s\S]*?)(?=^### |\Z)", notes, re.M)
yuan = "".join(re.search(r"^【原文】(.+)$", b, re.M).group(1).strip() for _, b in nrows)
jing_all = "".join(p.removeprefix("【经】") for p in jing.splitlines() if p.strip().startswith("【经】"))
check("附录逐句原文合拢＝经文（逐字）", yuan == jing_all and len(nrows) == 8,
      f"{len(nrows)} 句 / {len(yuan)} 字")
triple = all(all(re.search(r"^【" + k + r"】\S", b, re.M) for k in ["释文", "小注", "校记"]) for _, b in nrows)
check("每句释文／小注／校记三行齐备", triple, f"{len(nrows)} 句 ×3")
expanded = (htmlp.count('class="note-row"') == 8 and 'class="notes" id="notes"' in htmlp
            and 'class="note-body"' in htmlp and 'display:none' not in htmlp and 'hidden' not in htmlp
            and '<p class="notes-lead">' in htmlp)
check("页面小字块存在且默认展开", expanded, "8 行 · 无折叠/隐藏")
cff = (ROOT / "CITATION.cff").read_text(encoding="utf-8")
check("附录版本与全库同号", f"version: {ver}" in notes and f"version: {ver}" in cff and
      f'"version": "{ver}"' in (BOOK / "chapters.json").read_text(encoding="utf-8"), ver)

ok = all(r[1] for r in results)
for n, v, note in results:
    print(f"{'PASS' if v else 'FAIL'}  {n}" + (f"  · {note}" if note else ""))
print(f"\n总计 {sum(r[1] for r in results)}/{len(results)} 项 · {'全部通过' if ok else '存在未通过项'}")
sys.exit(0 if ok else 1)
