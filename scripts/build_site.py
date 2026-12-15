#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_site.py — 课稿 md + SVG → docs/ 全站（可重跑、幂等）

源头永远是 book/*.md 与 assets/fig/*.svg；docs/ 是构建产物，不手改页面。
用法：python3 scripts/build_site.py
"""
from __future__ import annotations
import html, json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BOOK = ROOT / "book"
FIG = ROOT / "assets/fig"
DOCS = ROOT / "docs"
PAGES = DOCS / "p"
SECTIONS = ["一 解题", "二 经文", "三 韵读与句读", "四 字义与名物", "五 今译",
            "六 章旨", "七 辞脉", "八 分寸与边界", "九 存疑与异文", "十 跨典互证",
            "十一 双卡与图"]

CSS = """
:root{--paper:#f5efe2;--ink:#2b2620;--zhu:#a33a2b;--qing:#4a6a6a;--jin:#b08d57}
*{box-sizing:border-box}
body{margin:0;background:var(--paper);color:var(--ink);
 font-family:"Songti SC","Noto Serif CJK SC","Source Han Serif SC",serif;
 line-height:1.95;font-size:17px;-webkit-text-size-adjust:100%}
.wrap{max-width:760px;margin:0 auto;padding:28px 20px 64px}
header{border-bottom:1px solid var(--jin);padding-bottom:14px;margin-bottom:22px}
.kicker{font-size:12px;letter-spacing:.22em;color:var(--qing)}
h1{font-size:26px;line-height:1.45;margin:10px 0 6px;font-weight:600}
.sub{font-size:13px;color:var(--qing)}
blockquote{margin:14px 0;padding:10px 14px;border-left:3px solid var(--jin);
 background:#efe7d6;font-size:14px;color:var(--qing)}
nav.toc{font-size:13px;line-height:2.1;background:#eee6d4;padding:12px 16px;margin:18px 0 26px}
nav.toc a{color:var(--qing);text-decoration:none;margin-right:14px;white-space:nowrap}
h2{font-size:20px;margin:34px 0 12px;padding-left:12px;border-left:4px solid var(--zhu);font-weight:600}
p{margin:10px 0}
.l-jing{font-size:21px;line-height:2.15;letter-spacing:.04em}
.l-xun{color:#3a342c}
.l-ci{color:#43362f}
.l-jing-src{margin-left:0}
.tag{display:inline-block;min-width:2.2em;text-align:center;font-size:12px;
 padding:0 4px;margin-right:8px;border:1px solid currentColor;vertical-align:2px;
 font-family:serif;line-height:1.6}
.l-jing .tag{color:var(--zhu);background:#f2e0dc}
.l-xun .tag{color:var(--jin);background:#f0e6d2}
.l-ci .tag{color:var(--ink);background:#e6e0d2}
.l-jing2 .tag{color:var(--qing);background:#e8ece8}
code{font-family:"Menlo",monospace;font-size:13px;background:#e9e2d2;padding:1px 5px;color:var(--qing)}
strong{font-weight:700}
.fig{margin:24px 0;text-align:center}
.fig svg{width:100%;height:auto;max-width:760px}
.pager{display:flex;justify-content:space-between;border-top:1px solid var(--jin);
 margin-top:36px;padding-top:14px;font-size:14px;color:var(--qing)}
.pager a{color:var(--zhu);text-decoration:none}
footer{margin-top:30px;font-size:12px;color:var(--qing);text-align:center;line-height:2}
.card{border:1px solid var(--jin);padding:16px;margin:16px 0;background:#f0e9d9}
.card a{color:var(--zhu);text-decoration:none;font-size:19px}
.vol{font-size:14px;line-height:2;color:var(--qing)}
.notes{margin-top:38px;border-top:2px solid var(--jin);padding-top:14px}
.notes-h{font-size:19px;margin:0 0 6px;color:var(--zhu);font-weight:600}
.notes-lead{font-size:12.5px;color:var(--qing);line-height:1.85;margin:0 0 18px}
.note-row{margin:0 0 16px;padding:0 0 14px;border-bottom:1px dotted var(--jin)}
.note-yuan{font-size:19px;line-height:1.9;letter-spacing:.03em;color:var(--ink)}
.note-yuan .tag{color:var(--zhu);background:#f2e0dc}
.note-body{margin-top:5px;padding-left:14px;border-left:2px solid #ddd0b4;
 font-size:13px;line-height:1.85;color:#5a534a}
.note-body p{margin:3px 0}
.note-body b{font-weight:600;color:var(--qing);margin-right:6px;font-size:12px}
.note-xiao{font-size:13px}
"""

def parse_md(path: Path):
    text = path.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    if not m:
        raise ValueError(f"front matter 缺失：{path.name}")
    fm = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            fm[k.strip()] = v.strip()
    body = m.group(2)
    title = ""
    lead = ""
    secs: list[tuple[str, list[str]]] = []
    cur = None
    for line in body.splitlines():
        s = line.strip()
        if s.startswith("# ") and not title:
            title = s[2:].strip()
        elif s.startswith("> ") and cur is None:
            lead = s[2:].strip()
        elif s.startswith("## "):
            cur = s[3:].strip()
            secs.append((cur, []))
        elif s and cur:
            secs[-1][1].append(s)
    return fm, title, lead, secs

def inline(s: str) -> str:
    out = html.escape(s)
    out = re.sub(r"【(经|训|辞|境)】", lambda m: f"__TAG__{m.group(1)}__", out)
    out = re.sub(r"`([^`]+)`", r"<code>\1</code>", out)
    out = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", out)
    return re.sub(r"__TAG__(.)__", r'<span class="tag">\1</span>', out)

CLS = {"经": "l-jing", "训": "l-xun", "辞": "l-ci", "境": "l-jing2"}

def render_paras(paras):
    out = []
    for p in paras:
        tag = p[1] if p.startswith("【") else None
        cls = CLS.get(tag, "")
        out.append(f'<p class="{cls}">{inline(p)}</p>')
    return "\n".join(out)

def parse_notes(path: Path):
    """解析 book/notes/CCxxx.md → (凡例段, [(num, 原文, 释文, 小注, 校记), ...])"""
    text = path.read_text(encoding="utf-8")
    body = re.sub(r"^---\n.*?\n---\n", "", text, count=1, flags=re.S)
    fanli = ""
    m = re.search(r"^## 凡例$([\s\S]*?)(?=^## |\Z)", body, re.M)
    if m:
        fanli = " ".join(x.strip().removeprefix("【训】") for x in m.group(1).splitlines() if x.strip())
    rows = []
    for seg in re.finditer(r"^### (句[一二三四五六七八九十百]+)$([\s\S]*?)(?=^### |\Z)", body, re.M):
        blk = seg.group(2)
        get = lambda k: (re.search(r"^【" + k + r"】(.+)$", blk, re.M).group(1).strip()
                         if re.search(r"^【" + k + r"】(.+)$", blk, re.M) else "")
        rows.append((seg.group(1), get("原文"), get("释文"), get("小注"), get("校记")))
    if not rows:
        raise ValueError(f"逐句对照为空：{path.name}")
    for r in rows:
        if not all(r[1:]):
            raise ValueError(f"{path.name} {r[0]} 四行不齐：{r}")
    return fanli, rows

def notes_html(fanli, rows):
    out = ['<section class="notes" id="notes">',
           '<div class="notes-h">附录 · 小字注解（逐句对应）</div>',
           f'<p class="notes-lead">{inline(fanli)}</p>']
    for num, yuan, shi, zhu, ji in rows:
        out.append(f'<div class="note-row"><div class="note-yuan">{inline("【经】" + yuan)}</div>')
        out.append('<div class="note-body">')
        for k, v in [("释文", shi), ("小注", zhu), ("校记", ji)]:
            out.append(f'<p class="note-xiao"><b>{k}</b>{inline(v)}</p>')
        out.append('</div></div>')
    out.append('</section>')
    return "\n".join(out)

def page(fm, title, lead, secs, chapters, idx, notes=""):
    cid = fm["id"]
    toc = " ".join(f'<a href="#s{i}">{html.escape(s[0])}</a>' for i, s in enumerate(secs))
    body = []
    for i, (name, paras) in enumerate(secs):
        body.append(f'<h2 id="s{i}">{html.escape(name)}</h2>')
        body.append(render_paras(paras))
    svg = (FIG / fm["fig"].replace(".svg", "")).with_suffix(".svg")
    svg_html = svg.read_text(encoding="utf-8") if svg.exists() else ""
    prev = chapters[idx - 1] if idx > 0 else None
    nxt = chapters[idx + 1] if idx + 1 < len(chapters) else None
    pl = f'<a href="{prev["page"]}">← 上一篇 {prev["id"]}</a>' if prev else '<span>已是最前</span>'
    nl = f'<a href="{nxt["page"]}">下一课 {nxt["id"]} →</a>' if nxt else '<span>下一课：卷一第三段落（待成）</span>'
    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="description" content="{html.escape(fm['title'])} · 润泽说 道可道之楚辞">
<title>{html.escape(fm['title'])} · 道可道之楚辞</title>
<style>{CSS}</style></head><body><div class="wrap">
<header><div class="kicker">润泽说 · 道可道之楚辞 · v{html.escape(fm['version'])}</div>
<h1>{html.escape(title)}</h1>
<div class="sub">{html.escape(fm['vol'])}　·　课号 {cid}　·　十一节同构</div></header>
<blockquote>{inline(lead)}</blockquote>
<nav class="toc">{toc}</nav>
{chr(10).join(body)}
<div class="fig">{svg_html}</div>
{notes}
<div class="pager"><span>{pl}</span><span>{nl}</span></div>
<footer>底本 王逸《楚辞章句》 · 参校 洪兴祖《楚辞补注》<br>
正文 CC BY-NC-SA 4.0 · 经文属公有领域 · 本页由 scripts/build_site.py 生成，不手改<br>
润泽说 道可道之楚辞 v{html.escape(fm['version'])}（样张阶段：仅第一篇事例）</footer>
</div></body></html>
"""

def index(chapters, catalog, version):
    rows = []
    for v in catalog["volumes"]:
        rows.append(f'<div class="vol">卷{v["v"]:02d}　{html.escape(v["title"])}　—　{html.escape(v["status"])}</div>')
    cards = []
    for i, c in enumerate(chapters):
        cards.append(f'<div class="card"><a href="{c["page"]}">第 {i+1} 课 · {html.escape(c["id"])}　{html.escape(c["title"])}</a>'
                     f'<div class="sub">{c["verses"]} 句课文 · 十一节全备 · 少儿／成人双卡 · 手写 SVG 义理图一幅</div></div>')
        cards.append(f'<div class="card"><a href="{c["page"]}#notes">小字附录注解 · {html.escape(c["id"])}</a>'
                     f'<div class="sub">原文大字逐句列上，释文／小注／校记小字列下，{c["note_rows"]} 句逐句对应 · 经文一字不改，注不回灌</div></div>')
    cards_html = "\n".join(cards)
    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="description" content="润泽说 道可道之楚辞 · 系列书库入口">
<title>润泽说 道可道之楚辞</title>
<style>{CSS}</style></head><body><div class="wrap">
<header><div class="kicker">润泽说 · 道可道 · 唯有收录一部</div>
<h1>润泽说 道可道之楚辞</h1>
<div class="sub">风骚两源，缺其一，则补其一 · v{html.escape(version)} 样张阶段 · 已成 {catalog['count']} 课</div></header>
<blockquote>底本王逸《楚辞章句》十七卷，参校洪兴祖《楚辞补注》。十一节同构、四层分离【经】【训】【辞】【境】；经文一字不改，通释只在辞、境两层。</blockquote>
{cards_html}
<h2>十七卷规划</h2>
{chr(10).join(rows)}
<h2>两条规矩</h2>
<p>【境】<span class="tag">境</span><strong>辞三判</strong>：谁在说／说的是一件什么事／凭什么编在此卷。</p>
<p>【境】<span class="tag">境</span><strong>从名入，不从志入</strong>：每课至少落一件可指着说的名物。</p>
<p>【训】<span class="tag">训</span><strong>本音非叶</strong>：古音只标不改字，音值回指《屈宋古音义》与《韵补》。</p>
<footer>已成 {catalog['count']} 课 · 十七卷规划 · 未注册进总站 ONLINE_REPOS，不进书目总表<br>
正文 CC BY-NC-SA 4.0 · 构建代码 MIT · 本页由 scripts/build_site.py 生成</footer>
</div></body></html>
"""

def main():
    catalog = json.loads((BOOK / "chapters.json").read_text(encoding="utf-8"))
    version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    PAGES.mkdir(parents=True, exist_ok=True)
    chapters = catalog["chapters"]
    parsed = []
    for c in chapters:
        fm, title, lead, secs = parse_md(BOOK / c["file"])
        names = [s[0] for s in secs]
        assert names == SECTIONS, f"{c['id']} 十一节次序不符：{names}"
        note_path = BOOK / c["notes"]
        fanli, nrows = parse_notes(note_path)
        # 附录逐句原文合拢后，须与课稿【经】层逐字相同（不加不减不改）
        jing_paras = [p.removeprefix("【经】") for _, ps in secs for p in ps if p.startswith("【经】")]
        joined = "".join(r[1] for r in nrows)
        assert joined == "".join(jing_paras), f"{c['id']} 附录原文合拢与经文不符\n{joined}\n{jing_paras}"
        assert len(nrows) == c["note_rows"], f"{c['id']} 附录句数与 chapters.json 不符"
        nh = notes_html(fanli, nrows)
        (PAGES / f"{fm['id']}.html").write_text(page(fm, title, lead, secs, chapters, len(parsed), nh), encoding="utf-8")
        parsed.append((fm, secs, nrows))
    (DOCS / "index.html").write_text(index(chapters, catalog, version), encoding="utf-8")
    lines = ["# 润泽说 道可道之楚辞", "", f"版本: {version}（样张阶段）",
             "底本: 王逸《楚辞章句》十七卷；参校: 洪兴祖《楚辞补注》",
             "体例: 十一节同构 / 四层分离【经】【训】【辞】【境】 / 辞三判 / 从名入不从志入 / 本音非叶", ""]
    for c in chapters:
        lines.append(f"- {c['id']} {c['title']} ({c['vol']}, {c['sections']} 节, 页 {c['page']}, 小字附录 {c['notes']} {c['note_rows']} 句)")
    lines += ["", "附录: 每篇原文对应小字注解（原文大字／释文·小注·校记小字），注不回灌经文",
              "许可: 正文 CC BY-NC-SA 4.0；经文属公有领域；构建代码 MIT", ""]
    (DOCS / "llms.txt").write_text("\n".join(lines), encoding="utf-8")
    print(f"BUILD OK · {len(chapters)} 课 · 每课 {len(SECTIONS)} 节 · version {version}")
    for fm, secs, nrows in parsed:
        tags = {t: 0 for t in "经训辞境"}
        for _, ps in secs:
            for p in ps:
                if p.startswith("【") and p[1] in tags:
                    tags[p[1]] += 1
        print(f"  {fm['id']} {fm['title']} · 段落 {sum(len(p) for _, p in secs)} · 四层 {tags} · 小字附录 {len(nrows)} 句")

if __name__ == "__main__":
    main()
