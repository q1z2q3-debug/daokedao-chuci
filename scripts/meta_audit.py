#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""meta_audit.py — v0.55.0「通校可回指与离线验收元层」新增门禁（只读，标准库）

与 audit.py（每课 15 项硬判据）、full_audit.py（跨课跨层对账）分工：
本脚本只验升级批新增的元层产物：验收入口、稳定 ID、双向回指、许可与构建指纹、
自包含与附录一致性。不修改任何文件，不放网络请求与第三方依赖进验收链路。

用法：python3 scripts/meta_audit.py ；任一 FAIL 即非零退出。
"""
from __future__ import annotations
import csv, hashlib, json, re, sys, unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BOOK, DOCS, PAGES, AUD = ROOT / "book", ROOT / "docs", ROOT / "docs/p", ROOT / "docs/audit"
cat = json.loads((BOOK / "chapters.json").read_text(encoding="utf-8"))
ids = [c["id"] for c in cat["chapters"]]
ver = (ROOT / "VERSION").read_text(encoding="utf-8").strip()

results = []
def chk(name, ok, note=""):
    results.append((name, bool(ok), note))

vcsv = list(csv.DictReader((ROOT / "AUDIT-异文汇总.csv").open(encoding="utf-8-sig")))
rcsv = list(csv.DictReader((ROOT / "AUDIT-口径登记.csv").open(encoding="utf-8-sig")))
variants = (AUD / "variants.html").read_text(encoding="utf-8")
registers = (AUD / "registers.html").read_text(encoding="utf-8")
lic = (AUD / "license.html").read_text(encoding="utf-8")
report = (AUD / "index.html").read_text(encoding="utf-8")
build = json.loads((AUD / "BUILD.json").read_text(encoding="utf-8"))
idx = (DOCS / "index.html").read_text(encoding="utf-8")
BAD_RE = re.compile(r"<link\b|<script\s+src=|<img\s+src=|@import|url\(\s*['\"]?https?:")

# ---------- 1 单课页自包含与验收元层页脚 ----------
foot_keys = ["全库通校", "异文汇总 769", "口径登记 569", "许可与引用", "构建指纹",
             "audit 8148/8148", "full_audit 11974/11974", f"v{ver}"]
for c in cat["chapters"]:
    q = c["id"]
    hp = (DOCS / c["page"]).read_text(encoding="utf-8")
    chk("1 单课自包含", not BAD_RE.search(hp), q + " 外链运行时资源")
    chk("1 单课自包含", all(k in hp for k in foot_keys), q + " 页脚验收元层")
    chk("1 单课自包含", hp.count('class="note-row"') == c["note_rows"]
        and hp.count('<b>回指</b>') == c["note_rows"]
        and hp.count('<a href="#s8">') == c["note_rows"] + 1, q + " 逐句回指锚点（含目录 1 个）")
    chk("1 单课自包含", '<h2 id="s8">' in hp and '<section class="notes" id="notes">' in hp,
        q + " 第九节/附录锚点")
    chk("1 单课自包含", not re.search(r"display:none|hidden", hp), q + " 无折叠隐藏")

# ---------- 2 769 条异文：稳定 ID 与课页回跳 ----------
vids = re.findall(r'<tr id="(VAR-\d{4})">', variants)
backs = re.findall(r'href="\.\./p/(CC\d{3})\.html#notes"', variants)
chk("2 异文回指", len(vcsv) == 769 == len(vids), f"CSV {len(vcsv)} / 页面 {len(vids)}")
chk("2 异文回指", vids == [f"VAR-{i:04d}" for i in range(1, 770)], "VAR ID 连续")
chk("2 异文回指", len(backs) == 769 and all(b in ids for b in backs), "769 条课页回跳可达")
chk("2 异文回指", all((PAGES / f"{b}.html").exists() for b in backs), "回跳目标文件存在")
chk("2 异文回指", "不改经文" in variants and "不作叶韵改读" in variants, "异文边界说明")

# ---------- 3 569 项口径：分类与零正文改动 ----------
rids = re.findall(r'<tr id="(REG-\d{4})">', registers)
chk("3 口径分类", len(rcsv) == 569 == len(rids), f"CSV {len(rcsv)} / 页面 {len(rids)}")
chk("3 口径分类", rids == [f"REG-{i:04d}" for i in range(1, 570)], "REG ID 连续")
chk("3 口径分类", all(r["正文改动"] == "否" and r["首次发现版本"] == "v0.54.0" for r in rcsv),
    "正文改动=否 / 首次发现版本")
chk("3 口径分类", set(r["category"] for r in rcsv) ==
    {"register-backreference", "layer-label", "template-wording"}, "三类标签齐备")
queue = sum(1 for r in rcsv if r["status"].startswith("待"))
chk("3 口径分类", queue <= 71, f"人工复核队列 {queue} ≤ 71")
chk("3 口径分类", "不是异文" in registers and "不代表经文错误" in registers, "非异文声明")
chk("3 口径分类", f"v{ver}" in report and "8148/8148" in report and "11974/11974" in report
    and "769" in report and "569" in report, "报告入口关键数字")
chk("3 口径分类", "复现命令" in report and "python3 scripts/audit.py" in report, "复现命令")

# ---------- 4 许可与首页入口 ----------
chk("4 许可与入口", all(k in lic for k in ["CC BY-NC-SA 4.0", "公有领域", "MIT", "推荐引用格式", "不做什么"]),
    "许可页四层与引用")
chk("4 许可与入口", "不自动伪造 DOI、ISBN" in lic, "不伪造出版标识")
chk("4 许可与入口", all(f'audit/{p}' in idx for p in
    ["index.html", "variants.html", "registers.html", "license.html", "BUILD.json"]), "首页五入口")

# ---------- 5 4238 逐句原文合拢与小注回指 ----------
nrows_all, jing_diff, zhu_bad = 0, [], []
for c in cat["chapters"]:
    q, d = c["id"], None
    md = (BOOK / c["file"]).read_text(encoding="utf-8")
    nt = (BOOK / c["notes"]).read_text(encoding="utf-8")
    sec = {m.group(1): m.group(2) for m in re.finditer(r"^## (.+)$([\s\S]*?)(?=^## |\Z)", md, re.M)}
    jing = "".join(l.removeprefix("【经】") for l in sec["二 经文"].splitlines() if l.startswith("【经】"))
    body = re.sub(r"^---\n.*?\n---\n", "", nt, count=1, flags=re.S)
    rows = re.findall(r"^### (句[^\n]+)$([\s\S]*?)(?=^### |\Z)", body, re.M)
    get = lambda b, k: (re.search(r"^【" + k + r"】(.+)$", b, re.M).group(1).strip()
                        if re.search(r"^【" + k + r"】(.+)$", b, re.M) else "")
    yuan = "".join(get(b, "原文") for _, b in rows)
    nrows_all += len(rows)
    if unicodedata.normalize("NFC", yuan) != unicodedata.normalize("NFC", jing) or yuan != jing:
        jing_diff.append(q)
    zhu_bad += [q + ":" + str(i) for i, (_, b) in enumerate(rows, 1)
                if not get(b, "小注").endswith("〔见课稿第四节·底本注语辑录〕")]
chk("5 附录一致性", nrows_all == 4238, f"逐句单元 {nrows_all}")
chk("5 附录一致性", not jing_diff, f"原文合拢差异 {jing_diff[:5]}")
chk("5 附录一致性", not zhu_bad, f"小注回指缺 {zhu_bad[:5]}")

# ---------- 6 构建指纹 ----------
chk("6 构建指纹", build["version"] == ver and build["stage"].startswith("样张阶段"), "版本/阶段")
chk("6 构建指纹", all(k in build for k in
    ["commit", "built_at", "python", "os", "commands", "script_sha256_16", "input_sha256_16",
     "audit", "full_audit", "counts", "known_failures_or_skips"]), "字段齐备")
chk("6 构建指纹", build["audit"]["pass"] == build["audit"]["total"] == 8148
    and build["audit"]["exit_code"] == 0, "audit 8148/8148 rc0")
chk("6 构建指纹", build["full_audit"]["pass"] == build["full_audit"]["total"] == 11974
    and build["full_audit"]["exit_code"] == 0, "full_audit 11974/11974 rc0")
chk("6 构建指纹", build["counts"] == {"chapters": 543, "volumes": 17, "jing_lines": 2915,
    "note_rows": 4238, "variants": 769, "registers": 569,
    "html_pages": len(list(DOCS.rglob("*.html")))}, "counts 与实际一致")
sha_ok = all(hashlib.sha256((ROOT / p).read_bytes()).hexdigest()[:16] == h
             for p, h in {**build["script_sha256_16"], **build["input_sha256_16"]}.items())
chk("6 构建指纹", sha_ok, "脚本/输入哈希一致")
chk("6 构建指纹", build["known_failures_or_skips"] == [], "无已知失败/跳过")

# ---------- 7 验收入口页自包含与站内链接 ----------
for name in ["index.html", "variants.html", "registers.html", "license.html"]:
    s = (AUD / name).read_text(encoding="utf-8")
    chk("7 入口页", not BAD_RE.search(s), name + " 零外链运行时资源")
    chk("7 入口页", f"v{ver}" in s, name + " 版本同号")
htmls = {p: p.read_text(encoding="utf-8") for p in DOCS.rglob("*.html")}
bad_links, bad_anchors = [], []
for p, s in htmls.items():
    for h in re.findall(r'href="([^"]+)"', s):
        if h.startswith(("http:", "https:", "mailto:")):
            continue
        if h.startswith("#"):
            if f'id="{h[1:]}"' not in s:
                bad_anchors.append((p.name, h))
            continue
        target = h.split("#")[0]
        if target and not (p.parent / target).resolve().exists():
            bad_links.append((p.name, h))
        anchor = h.split("#")[1] if "#" in h else ""
        if anchor and anchor != "notes":
            tgt = (p.parent / target).resolve()
            if tgt.exists() and tgt.suffix == ".html" and f'id="{anchor}"' not in tgt.read_text(encoding="utf-8"):
                bad_anchors.append((p.name, h))
chk("7 入口页", not bad_links, f"站内链接断链 {len(bad_links)} · {bad_links[:5]}")
chk("7 入口页", not bad_anchors, f"站内锚点缺失 {len(bad_anchors)} · {bad_anchors[:5]}")

ok = all(r[1] for r in results)
groups = Counter(n.split(" ", 1)[0] + " " + n.split(" ", 1)[1] for n, _, _ in results)
for n, v, note in results:
    if not v:
        print(f"FAIL  {n}  · {note[:200]}")
print(f"\n总计 {sum(r[1] for r in results)}/{len(results)} 项 · "
      f"{'全部通过' if ok else '存在未通过项'} · 分组 " + " / ".join(f"{k}:{v}" for k, v in groups.items()))
sys.exit(0 if ok else 1)
