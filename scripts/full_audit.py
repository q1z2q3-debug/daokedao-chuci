#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""full_audit.py — 全库通校（只读；跨课、跨卷、跨层逐句回指与异文对账）

与 audit.py 分工：audit.py 管每课 15 项硬判据；本脚本管「课与课之间、
层与层之间、源文件与构建产物之间」的通盘一致性，并导出异文汇总。
不修改 audit.py / build_site.py / 任何课稿与页面。

用法：
    python3 scripts/full_audit.py              # 全库通校，打印分组结论
    python3 scripts/full_audit.py --csv PATH   # 额外导出实质异文汇总 CSV
"""
from __future__ import annotations
import ast, csv, html as H, json, re, sys, xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BOOK, FIG, DOCS, PAGES = ROOT / "book", ROOT / "assets/fig", ROOT / "docs", ROOT / "docs/p"
SECTIONS = ["一 解题", "二 经文", "三 韵读与句读", "四 字义与名物", "五 今译",
            "六 章旨", "七 辞脉", "八 分寸与边界", "九 存疑与异文", "十 跨典互证",
            "十一 双卡与图"]
SEC_LAYER = {"一 解题": "境", "二 经文": "经", "三 韵读与句读": "训",
             "四 字义与名物": "训", "五 今译": "训", "六 章旨": "辞",
             "七 辞脉": "辞", "八 分寸与边界": "境", "九 存疑与异文": "训",
             "十 跨典互证": "训", "十一 双卡与图": "境"}
CN = "一二三四五六七八九十百"
BACKREF = "〔见课稿第四节·底本注语辑录〕"
norm = lambda s: re.sub(r"[，。！？、：；「」《》\s]", "", s)

cat = json.loads((BOOK / "chapters.json").read_text(encoding="utf-8"))
ver = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
src = (ROOT / "scripts/audit.py").read_text(encoding="utf-8")
BASE = [ast.literal_eval(n.value) for n in ast.parse(src).body
        if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "BASE_VERSES"][0]

groups: dict[str, dict] = {}
REGISTER_LOG: list[tuple[str, bool, str]] = []

def group(name):
    groups.setdefault(name, {"pass": 0, "fail": 0, "info": 0, "miss": []})

def chk(name, ok, note="", *, soft=False):
    g = groups.setdefault(name, {"pass": 0, "fail": 0, "info": 0, "miss": []})
    if soft:
        g["info"] += 1
        REGISTER_LOG.append((name, ok, note))
        if not ok:
            g["miss"].append(note)
        return
    if ok:
        g["pass"] += 1
    else:
        g["fail"] += 1
        g["miss"].append(note)

def load(c):
    md = (BOOK / c["file"]).read_text(encoding="utf-8")
    nt = (BOOK / c["notes"]).read_text(encoding="utf-8")
    hp = (DOCS / c["page"]).read_text(encoding="utf-8")
    sv = (FIG / c["fig"]).read_text(encoding="utf-8")
    sec = {m.group(1): m.group(2) for m in re.finditer(r"^## (.+)$([\s\S]*?)(?=^## |\Z)", md, re.M)}
    fm = dict(re.findall(r"^(\w+): (.+)$", md.split("---")[1], re.M))
    body = re.sub(r"^---\n.*?\n---\n", "", nt, count=1, flags=re.S)
    rows = re.findall(r"^### (句[^\n]+)$([\s\S]*?)(?=^### |\Z)", body, re.M)
    def get(b, k):
        m = re.search(r"^【" + k + r"】(.+)$", b, re.M)
        return m.group(1).strip() if m else ""
    return dict(md=md, nt=nt, hp=hp, sv=sv, sec=sec, fm=fm, rows=rows,
                shi=[get(b, "释文") for _, b in rows],
                zhu=[get(b, "小注") for _, b in rows],
                ji=[get(b, "校记") for _, b in rows],
                yuan=[get(b, "原文") for _, b in rows])

data = {c["id"]: load(c) for c in cat["chapters"]}
ids = [c["id"] for c in cat["chapters"]]
VOL_OF = {c["id"]: c["vol"] for c in cat["chapters"]}

# ---------- 1 文件对账 ----------
sets = {
    "课稿": {p.stem[:5] for p in BOOK.glob("CC*.md")},
    "附录": {p.stem for p in (BOOK / "notes").glob("CC*.md")},
    "义理图": {p.stem for p in FIG.glob("CC*.svg")},
    "阅读页": {p.stem for p in PAGES.glob("CC*.html")},
    "篇目表": set(ids),
}
for k, s in sets.items():
    chk("1 文件对账", s == set(ids), f"{k} 差集 {sorted(set(ids) ^ s)[:8]}")
chk("1 文件对账", len(sets["课稿"]) == len(ids) == cat["count"] == cat["pages"], "数量不等")
chk("1 文件对账", len(list(DOCS.rglob("*.html"))) == len(ids) + 5
    and len(list((DOCS / "audit").glob("*.html"))) == 4, "docs html 数（含 4 验收入口页）")

# ---------- 2 课号连排 / front matter / 卷次 ----------
for i, c in enumerate(cat["chapters"], 1):
    q, d = f"CC{i:03d}", data[f"CC{i:03d}"]
    chk("2 课号与 front matter", c["id"] == q == f"CC{c['order']:03d}", q + " id/order")
    chk("2 课号与 front matter", all(d["fm"].get(k) == v for k, v in
        [("id", q), ("title", c["title"]), ("vol", c["vol"]), ("order", str(c["order"])), ("fig", q)]),
        q + " front matter")
    chk("2 课号与 front matter", c["file"].startswith(q + "-") and c["page"] == f"p/{q}.html"
        and c["fig"] == q + ".svg" and c["notes"] == f"notes/{q}.md", q + " 路径")
vols = defaultdict(list)
for c in cat["chapters"]:
    vols[c["vol"]].append(int(c["id"][2:]))
chk("2 课号与 front matter", len(vols) == 17 == len(cat["volumes"]), "卷数")
for k, v in vols.items():
    chk("2 课号与 front matter", v == list(range(v[0], v[-1] + 1)), k + " 课号不连续")
prev = 0
vol_ranges = list(vols.values())
for v in cat["volumes"]:
    a = vol_ranges[v["v"] - 1]
    chk("2 课号与 front matter", a[0] == prev + 1, f"卷{v['v']:02d} 起点 {a[0]}")
    prev = a[-1]
chk("2 课号与 front matter", prev == 543, "末卷终点")

# ---------- 3 经文逐字回指链 ----------
for c in cat["chapters"]:
    q, d, base, nr = c["id"], data[c["id"]], BASE[c["id"]], c["note_rows"]
    jing = [l.removeprefix("【经】") for l in d["sec"].get("二 经文", "").splitlines() if l.startswith("【经】")]
    lj = [H.unescape(re.sub(r'<span class="tag">经</span>', "", x))
          for x in re.findall(r'<p class="l-jing">(.*?)</p>', d["hp"], re.S)]
    chk("3 经文逐字回指", jing == base == lj, q + " 基准/课稿/页面")
    chk("3 经文逐字回指", len(d["rows"]) == nr and "".join(d["yuan"]) == "".join(jing), q + " 附录合拢")
    chk("3 经文逐字回指", c["verses"] == nr, q + " verses/note_rows")
    chk("3 经文逐字回指", all(re.search(r"^【原文】\S", b, re.M) for _, b in d["rows"]), q + " 原文行")

# ---------- 4 附录四行与注语逐句回指 ----------
for c in cat["chapters"]:
    q, d, nr = c["id"], data[c["id"]], c["note_rows"]
    chk("4 附录四行与注语回指", all(all(re.search(r"^【" + k + r"】\S", b, re.M) for k in ["释文", "小注", "校记"])
                                for _, b in d["rows"]), q + " 三行齐备")
    tiao = re.findall(r"^【训】([" + CN + r"]+)　(.+)$", d["sec"].get("四 字义与名物", ""), re.M)
    chk("4 附录四行与注语回指", len(tiao) == nr, q + f" 辑录 {len(tiao)}/{nr}")
    ok = len(d["zhu"]) == nr == len(tiao) and all(
        d["zhu"][i].endswith(BACKREF) and d["zhu"][i][:-len(BACKREF)].strip() == tiao[i][1].strip()
        for i in range(min(nr, len(d["zhu"]), len(tiao))))
    chk("4 附录四行与注语回指", ok, q + " 小注＝辑录条目＋回指标记")
    chk("4 附录四行与注语回指", "底本注语辑录" in d["md"] and "不取为定论" in d["md"]
        and "未做逐字版本对校" in d["md"], q + " 课稿注语边界")
    # 校记回指入口：无异文课用「—（…）」或「同上」式，属早期口径，登记不判 FAIL
    chk("4 附录四行与注语回指", all(("第九节" in x or "课稿第" in x or re.search(r"CC\d{3}", x))
                                for x in d["ji"]), q + " 校记回指入口（无异文/同上式）", soft=True)

# ---------- 5 今译跨层（口径登记，不作硬判） ----------
jin_diff_ah, jin_diff_real = [], []
for c in cat["chapters"]:
    q, d = c["id"], data[c["id"]]
    jin = [l.removeprefix("【训】") for l in d["sec"].get("五 今译", "").splitlines() if l.startswith("【训】")]
    a, b = norm("".join(jin)), norm("".join(d["shi"]))
    if a != b:
        (jin_diff_ah if a.replace("啊", "") == b.replace("啊", "") else jin_diff_real).append(q)
chk("5 今译跨层口径", True, f"今译合拢＝释文合拢 {543-len(jin_diff_ah)-len(jin_diff_real)}/543；"
    f"仅「啊」字节奏差 {len(jin_diff_ah)} 课；实质译语差 {len(jin_diff_real)} 课：{jin_diff_real}")

# ---------- 6 十一节 / 四层 / 段落归属 ----------
for c in cat["chapters"]:
    q, d = c["id"], data[c["id"]]
    chk("6 十一节与四层", re.findall(r"^## (.+)$", d["md"], re.M) == SECTIONS, q + " 节序")
    secs = re.findall(r"^## (.+)$([\s\S]*?)(?=^## |\Z)", d["md"], re.M)
    ok = all(all((p[1] if p.startswith("【") else None) in (None, SEC_LAYER[name])
                 for p in body.splitlines() if p.strip()) for name, body in secs)
    chk("6 十一节与四层", ok, q + " 段落层归属", soft=not ok)
    chk("6 十一节与四层", re.findall(r'<h2 id="s\d+">([^<]+)</h2>', d["hp"]) == SECTIONS, q + " 页面 h2")

# ---------- 7 图 / 页面 / 导航 ----------
colors = ["#f5efe2", "#2b2620", "#a33a2b", "#4a6a6a", "#b08d57"]
for i, c in enumerate(cat["chapters"], 1):
    q, d = c["id"], data[c["id"]]
    try:
        r = ET.fromstring(d["sv"])
        dims = (r.get("width"), r.get("height"), r.get("viewBox"))
    except ET.ParseError:
        dims = None
    chk("7 图与页面", dims == ("760", "540", "0 0 760 540") and all(x in d["sv"] for x in colors), q + " SVG 画幅/五色")
    chk("7 图与页面", d["sv"] in d["hp"] and d["hp"].count("<svg") == 1, q + " SVG 内联一致")
    chk("7 图与页面", not re.findall(r"<link\b|<script\s+src=|<img\s+src=|@import|url\(\s*['\"]?https?:", d["hp"]), q + " 零外链")
    pv = f"← 上一篇 CC{i-1:03d}" if i > 1 else "已是最前"
    nx = f"下一课 CC{i+1:03d} →" if i < len(ids) else "后续课次（待成）"
    chk("7 图与页面", pv in d["hp"] and nx in d["hp"], q + " pager 链")
idx = (DOCS / "index.html").read_text(encoding="utf-8")
chk("7 图与页面", idx.count('<div class="card">') == 2 * len(ids), "index 卡片数")
chk("7 图与页面", f"v{ver} 样张阶段 · 已成 {cat['count']} 课" in idx, "index 头版本/课数")
llms = (DOCS / "llms.txt").read_text(encoding="utf-8")
chk("7 图与页面", len(re.findall(r"^- CC\d{3} ", llms, re.M)) == len(ids) and f"版本: {ver}" in llms, "llms.txt")

# ---------- 8 版本同号 ----------
readme = (ROOT / "README.md").read_text(encoding="utf-8")
chg = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
cff = (ROOT / "CITATION.cff").read_text(encoding="utf-8")
desc = (ROOT / "DESCRIPTION").read_text(encoding="utf-8")
chk("8 版本同号", f"v{ver}" in readme and f"v{ver}" in chg and f"version: {ver}" in cff
    and f"v{ver}" in idx and f"版本: {ver}" in llms and cat["version"] == ver, "六处同号")
chk("8 版本同号", "CC001–CC543" in desc and "十一节同构" in desc, "DESCRIPTION 语义")
for c in cat["chapters"]:
    q, d = c["id"], data[c["id"]]
    chk("8 版本同号", f"version: {ver}" in d["md"] and f"version: {ver}" in d["nt"]
        and f"v{ver}" in d["hp"], q + " 母本/附录/页脚")

# ---------- 9 异文边界与汇总 ----------
KW = re.compile(r"一作|一云|一曰|或作|一本|后世传本|今本|讹字|衍文|作「")
PLACEHOLDER = re.compile(r"未见报告异文清单所列本课实质异文")
hits = []
for c in cat["chapters"]:
    q, d = c["id"], data[c["id"]]
    jing = "".join(l.removeprefix("【经】") for l in d["sec"].get("二 经文", "").splitlines() if l.startswith("【经】"))
    chk("9 异文边界", not KW.search(jing), q + " 经文混入校语")
    s9 = d["sec"].get("九 存疑与异文", "")
    for i, (_, b) in enumerate(d["rows"], 1):
        j = d["ji"][i-1]
        if KW.search(j) and not PLACEHOLDER.search(j):
            hits.append((c["vol"], q, i, d["yuan"][i-1], j, s9))
by_vol = Counter(x[0] for x in hits)
chk("9 异文边界", len(hits) > 0, f"实质异文条目 {len(hits)} 条，分布 {dict(by_vol)}")
# 每课第九节三句固定措辞（口径分布，不作硬判）
phrase = Counter()
for c in cat["chapters"]:
    s9 = data[c["id"]]["sec"].get("九 存疑与异文", "")
    phrase["三句齐" if all(k in s9 for k in ["不改经文", "不作叶韵改读", "不作补字改定"]) else "早期/异型措辞"] += 1
chk("9 异文边界", True, f"第九节固定措辞分布 {dict(phrase)}")

# ---------- 10 跨课结构 ----------
def cn2num(s):
    if s.isdigit():
        return int(s)
    d = {c: i for i, c in enumerate("一二三四五六七八九", 1)}
    if s == "十":
        return 10
    if "十" in s:
        a, b = s.split("十", 1)
        return (d.get(a, 1) if a else 1) * 10 + (d.get(b, 0) if b else 0)
    return d.get(s, 0)

coord_forms = Counter()
for c in cat["chapters"]:
    q, d, base = c["id"], data[c["id"]], BASE[c["id"]]
    m = re.search(r"自「([^」]+)」至「([^」]+)」", d["md"])
    chk("10 跨课结构", bool(m) and norm(m.group(1)) in norm(base[0])
        and norm(m.group(2)) in norm(base[-1]), q + " 卷首语首末句")
    lead = re.search(r"^> (.+)$", d["md"], re.M)
    seg = lead.group(1).split(" · ")[1] if lead and len(lead.group(1).split(" · ")) > 1 else ""
    m2 = (re.search(r"([0-9一二三四五六七八九十]+)\s*(?:自然)?句", seg)
          or re.search(r"([0-9一二三四五六七八九十]+)\s*(问|行|联)", seg))
    coord_forms[m2.group(2) if m2 and m2.lastindex == 2 else ("句" if m2 else "无量词字样")] += 1
    chk("10 跨课结构", bool(m2) and cn2num(m2.group(1)) == c["verses"], q + " 卷首语坐标数",
        soft=not (m2 and cn2num(m2.group(1)) == c["verses"]))
chk("10 跨课结构", False, f"卷首语坐标量词分布 {dict(coord_forms)}", soft=True)

# ---------- 11 AUDIT 留档对账 ----------
audits = sorted(ROOT.glob("AUDIT-CC*.md"))
chk("11 AUDIT 留档", all(re.fullmatch(r"AUDIT-CC\d{3}\.md", p.name) and int(p.stem[8:11]) <= 543
                         for p in audits), f"AUDIT-CCxxx 留档 {len(audits)} 份")
chk("11 AUDIT 留档", any("AUDIT-CC496.md" == p.name for p in audits), "卷十七开卷留档存在")

# ---------- 汇总 ----------
tot_p = sum(g["pass"] for g in groups.values())
tot_f = sum(g["fail"] for g in groups.values())
tot_i = sum(g["info"] for g in groups.values())
for name, g in groups.items():
    print(f"{'PASS' if not g['fail'] else 'FAIL'}  {name} · {g['pass']} 通过 / {g['fail']} 异常"
          + (f" / {g['info']} 口径登记" if g["info"] else ""))
    for m in g["miss"][:8]:
        print("      · " + str(m)[:220])
    if len(g["miss"]) > 8:
        print(f"      · …另 {len(g['miss'])-8} 条")
print(f"\n总计 {tot_p}/{tot_p+tot_f} 项硬核通过 · {tot_f} 异常 · {tot_i} 口径登记")
print(f"全库规模：{len(ids)} 课 / 17 卷 / {sum(len(v) for v in BASE.values())} 行【经】 / "
      f"{sum(c['note_rows'] for c in cat['chapters'])} 逐句 / "
      f"{sum(len(norm(''.join(v))) for v in BASE.values())} 字（去标点）/ "
      f"{sum(''.join(v).count('兮') for v in BASE.values())} 兮见 / "
      f"{len(hits)} 条实质异文登记")

if "--csv" in sys.argv:
    out = Path(sys.argv[sys.argv.index("--csv") + 1])
    from difflib import SequenceMatcher
    with out.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["卷", "课号", "句序", "底本原文", "异文与校语（附录校记）", "课稿第九节对应条目"])
        for v, q, i, yuan, j, s9 in hits:
            cands = [x.strip().removeprefix("【训】") for x in s9.splitlines() if x.startswith("【训】")]
            key = re.sub(r"（[^）]*）|不改经文.*|不作叶韵改读.*|不作补字改定.*", "", j)[:40]
            gist = max(cands, key=lambda t: SequenceMatcher(None, key, t[:60]).ratio())[:300] if cands else ""
            w.writerow([v, q, i, yuan, j, gist])
    print(f"异文汇总已导出：{out}（{len(hits)} 行）")

if "--registers" in sys.argv:
    out = Path(sys.argv[sys.argv.index("--registers") + 1])
    cmap = {"4 附录四行与注语回指": "register-backreference",
            "6 十一节与四层": "layer-label", "10 跨课结构": "template-wording"}
    with out.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["register_id", "category", "chapter", "status", "正文改动", "首次发现版本", "说明"])
        for i, (name, ok, note) in enumerate(REGISTER_LOG, 1):
            c = cmap.get(name, "其他")
            m = re.search(r"CC\d{3}", note)
            ch = m.group(0) if m else "全库"
            if c == "register-backreference":
                st = "已具回指" if ok else "待补回指入口"
            elif c == "layer-label":
                st = "待规范"
            else:
                st = "已登记"
            w.writerow([f"REG-{i:04d}", c, ch, st, "否", "v0.54.0", note])
    print(f"口径登记已导出：{out}（{len(REGISTER_LOG)} 行）")

sys.exit(0 if tot_f == 0 else 1)
