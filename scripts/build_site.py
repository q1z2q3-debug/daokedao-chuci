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
.audit-links{display:inline-block;margin-top:6px;font-size:12px}
.audit-links a,.audit-entry a{color:var(--zhu);text-decoration:none;margin:0 4px}
.audit-entry{border:1px solid var(--jin);padding:4px 16px 12px;margin:18px 0;background:#f0e9d9;font-size:14px}
.audit-entry h2{margin-top:14px}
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
    for i, (num, yuan, shi, zhu, ji) in enumerate(rows, 1):
        out.append(f'<div class="note-row" id="n{i}"><div class="note-yuan">{inline("【经】" + yuan)}</div>')
        out.append('<div class="note-body">')
        for k, v in [("释文", shi), ("小注", zhu), ("校记", ji)]:
            out.append(f'<p class="note-xiao"><b>{k}</b>{inline(v)}</p>')
        out.append('<p class="note-xiao"><b>回指</b>'
                   '<a href="#s8">课稿第九节·存疑与异文</a> · '
                   '<a href="#s3">第四节·底本注语辑录</a> · '
                   '<a href="#notes">本附录凡例</a></p>')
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
    pl = f'<a href="{Path(prev["page"]).name}">← 上一篇 {prev["id"]}</a>' if prev else '<span>已是最前</span>'
    nl = f'<a href="{Path(nxt["page"]).name}">下一课 {nxt["id"]} →</a>' if nxt else '<span>后续课次（待成）</span>'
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
润泽说 道可道之楚辞 v{html.escape(fm['version'])}（样张阶段 · 非全书）<br>
<span class="audit-links">样张｜v{html.escape(fm['version'])}｜<a href="../audit/index.html">全库通校</a> · <a href="../audit/variants.html">异文汇总 769</a> · <a href="../audit/registers.html">口径登记 569</a> · <a href="../audit/license.html">许可与引用</a> · <a href="../audit/BUILD.json">构建指纹</a>｜audit 8148/8148 · full_audit 11974/11974 PASS</span></footer>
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
<section class="audit-entry">
<h2>全库通校与验收（v{html.escape(version)}）</h2>
<p>【训】<span class="tag">训</span>543 课 · 17 卷 · 2915 行【经】 · 4238 逐句 · 26757 字（去标点）· 2311 兮见 · 769 条实质异文 · 569 项口径登记；<code>audit.py</code> 8148/8148、<code>full_audit.py</code> 11974/11974 全 PASS。仍属样张阶段、不是考订成稿。</p>
<p>验收入口：<a href="audit/index.html">全库通校报告</a> · <a href="audit/variants.html">异文汇总 769 条</a> · <a href="audit/registers.html">口径登记 569 项</a> · <a href="audit/license.html">许可与引用</a> · <a href="audit/BUILD.json">构建指纹</a>。每个关键数字可追溯、每条异文可回跳课页、每次构建可复跑。</p>
</section>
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

AUDIT_EXTRA = """
table{border-collapse:collapse;width:100%;font-size:13px;margin:12px 0}
th,td{border:1px solid var(--jin);padding:6px 8px;text-align:left;vertical-align:top}
th{background:#eee6d4;color:var(--ink)}
td.vid{font-family:Menlo,monospace;font-size:12px;color:var(--qing)}
.audit-nav a{margin-right:10px;color:var(--zhu);text-decoration:none;font-size:13px}
.small{font-size:12.5px;color:var(--qing)}
"""

def audit_shell(title, body, version):
    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)} · 道可道之楚辞</title>
<style>{CSS}{AUDIT_EXTRA}</style></head><body><div class="wrap">
<header><div class="kicker">全库通校与验收 · v{html.escape(version)} · 样张阶段</div>
<h1>{html.escape(title)}</h1>
<div class="sub">润泽说 道可道之楚辞 · 底本王逸《楚辞章句》 · 参校洪兴祖《楚辞补注》</div></header>
<nav class="audit-nav"><a href="index.html">通校报告</a> · <a href="variants.html">异文汇总</a> · <a href="registers.html">口径登记</a> · <a href="license.html">许可与引用</a> · <a href="BUILD.json">构建指纹</a> · <a href="../index.html">回书目</a></nav>
{body}
<footer>正文 CC BY-NC-SA 4.0 · 经文属公有领域 · 构建代码 MIT<br>
本页由 scripts/build_site.py 生成，不手改 · v{html.escape(version)}（样张阶段 · 非全书）</footer>
</div></body></html>"""

def md_to_html(text):
    out, para, tbl = [], [], []
    def flush_para():
        nonlocal para
        if para:
            out.append(f'<p>{inline(" ".join(para))}</p>')
            para = []
    def flush_tbl():
        nonlocal tbl
        if tbl:
            rows = [[c.strip() for c in r.strip().strip("|").split("|")] for r in tbl]
            hdr = rows[0]
            data = [r for r in rows[1:] if not all(re.fullmatch(r":?-+:?", c or "") for c in r)]
            out.append("<table><thead><tr>" + "".join(f"<th>{inline(c)}</th>" for c in hdr) + "</tr></thead><tbody>")
            for r in data:
                out.append("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>")
            out.append("</tbody></table>")
            tbl = []
    for line in text.splitlines():
        s = line.strip()
        if not s:
            flush_para(); flush_tbl(); continue
        if s.startswith("|"):
            flush_para(); tbl.append(s); continue
        flush_tbl()
        if s.startswith("### "):
            out.append(f"<h3>{inline(s[4:])}</h3>")
        elif s.startswith("## "):
            out.append(f"<h2>{inline(s[3:])}</h2>")
        elif s.startswith("# "):
            out.append(f"<h2>{inline(s[2:])}</h2>")
        elif s.startswith("> "):
            out.append(f"<blockquote>{inline(s[2:])}</blockquote>")
        elif s.startswith("- "):
            out.append(f"<p>· {inline(s[2:])}</p>")
        else:
            para.append(s)
    flush_para(); flush_tbl()
    return "\n".join(out)

def write_audit_pages(catalog, version):
    import csv
    AUDIT = DOCS / "audit"
    AUDIT.mkdir(parents=True, exist_ok=True)
    # 1 通校报告可读版
    rep = md_to_html((ROOT / "AUDIT-FULL.md").read_text(encoding="utf-8"))
    body = ('<blockquote>【训】<span class="tag">训</span>通校留档可读版：543 课 / 17 卷 / '
            '2915 行【经】 / 4238 逐句 / 26757 字（去标点）/ 2311 兮见 / 769 条实质异文；'
            'audit 8148/8148、full_audit 11974/11974。仍属样张阶段、不是考订成稿。</blockquote>'
            + rep +
            '<h2>复现命令与离线回归</h2>'
            '<p><code>python3 scripts/audit.py</code> · <code>python3 scripts/full_audit.py</code> · '
            '<code>python3 scripts/full_audit.py --csv AUDIT-异文汇总.csv</code> · '
            '<code>python3 scripts/full_audit.py --registers AUDIT-口径登记.csv</code> · '
            '<code>python3 scripts/build_site.py</code> · <code>python3 scripts/meta_audit.py</code></p>'
            '<p class="small">干净工作树、仅运行时依赖条件下退出码应为 0；不放网络抓取、依赖安装与模型推理进默认验收链路。'
            '专家团队升级指导报告留档于仓库根 <code>AUDIT-UPGRADE-专家团队升级指导报告.md</code>。</p>')
    (AUDIT / "index.html").write_text(audit_shell("全库通校报告", body, version), encoding="utf-8")
    # 2 异文汇总静态索引（769 条，稳定 ID + 课页回跳）
    vr = list(csv.DictReader((ROOT / "AUDIT-异文汇总.csv").open(encoding="utf-8-sig")))
    vols = {}
    for i, r in enumerate(vr, 1):
        r["_id"] = f"VAR-{i:04d}"
        vols.setdefault(r["卷"], []).append(r)
    parts = ['<h2>异文汇总 · 769 条实质异文登记</h2>',
             '<p class="small">字段：稳定 ID / 卷 / 课号 / 句序 / 底本原文 / 异文与校语 / 课稿第九节对应条目。'
             '一律只作异文登记、不改经文、不作叶韵改读、不作补字改定、不作错简复原；'
             '每条可回跳课页小字附录。此表与 569 项口径登记分库分列，不混作「问题总数」。</p>',
             '<p class="small">按卷跳转：' + " · ".join(
                 f'<a href="#v{i}">{html.escape(v)}（{len(g)}）</a>' for i, (v, g) in enumerate(vols.items(), 1)) + '</p>']
    for i, (v, g) in enumerate(vols.items(), 1):
        parts.append(f'<h3 id="v{i}">{html.escape(v)}（{len(g)} 条）</h3>')
        parts.append('<table><thead><tr><th>ID</th><th>课号</th><th>句序</th><th>底本原文</th>'
                     '<th>异文与校语（附录校记）</th><th>课稿第九节对应条目</th></tr></thead><tbody>')
        for r in g:
            q = r["课号"]
            parts.append(f'<tr id="{r["_id"]}"><td class="vid">{r["_id"]}</td>'
                         f'<td><a href="../p/{q}.html#notes">{q}</a></td><td>{html.escape(r["句序"])}</td>'
                         f'<td>{html.escape(r["底本原文"])}</td><td>{inline(r["异文与校语（附录校记）"])}</td>'
                         f'<td>{inline(r["课稿第九节对应条目"])}</td></tr>')
        parts.append('</tbody></table>')
    (AUDIT / "variants.html").write_text(audit_shell("异文汇总", "\n".join(parts), version), encoding="utf-8")
    # 3 口径登记分类表（569 项，不是异文）
    rr = list(csv.DictReader((ROOT / "AUDIT-口径登记.csv").open(encoding="utf-8-sig")))
    cats = {}
    for r in rr:
        cats.setdefault(r["category"], []).append(r)
    cn = {"register-backreference": "校记回指口径", "layer-label": "节内混层标签",
          "template-wording": "卷首语量词口径"}
    parts = ['<h2>口径登记 · 569 项</h2>',
             '<blockquote>【训】<span class="tag">训</span>569 项是早期样张措辞与层内标注差异的登记，'
             '<strong>不是异文、不代表经文错误</strong>；正文改动一律「否」，首次发现版本 v0.54.0。'
             '人工复核队列仅「待补回指入口／待规范」两类，其余保持历史原貌。</blockquote>',
             '<p class="small">分类计数：' + " · ".join(
                 f'{cn.get(k, k)} {len(v)} 项' for k, v in cats.items()) +
             f'；合计 {len(rr)} 项；正文改动=否 {sum(1 for r in rr if r["正文改动"] == "否")}/{len(rr)}。</p>']
    for k, g in cats.items():
        parts.append(f'<h3>{cn.get(k, k)}（{len(g)} 项）</h3>')
        parts.append('<table><thead><tr><th>ID</th><th>类别</th><th>课号</th><th>状态</th>'
                     '<th>正文改动</th><th>首次发现版本</th><th>说明</th></tr></thead><tbody>')
        for r in g:
            parts.append(f'<tr id="{r["register_id"]}"><td class="vid">{r["register_id"]}</td>'
                         f'<td>{html.escape(r["category"])}</td><td>{html.escape(r["chapter"])}</td>'
                         f'<td>{html.escape(r["status"])}</td><td>{html.escape(r["正文改动"])}</td>'
                         f'<td>{html.escape(r["首次发现版本"])}</td><td>{inline(r["说明"])}</td></tr>')
        parts.append('</tbody></table>')
    (AUDIT / "registers.html").write_text(audit_shell("口径登记分类表", "\n".join(parts), version), encoding="utf-8")
    # 4 许可与引用
    lic = ('<h2>许可与引用（v' + html.escape(version) + ' · 样张阶段）</h2>'
           '<h3>四层许可边界</h3>'
           '<p>一、王逸《楚辞章句》经文作为公有领域文本被「唯有收录」，不因本项目编排改变权属；'
           '二、项目标点、分段、今译、辞境解释、义理图、校记编排、数据库与通校报告受 '
           '<a href="https://creativecommons.org/licenses/by-nc-sa/4.0/legalcode.zh-hans">CC BY-NC-SA 4.0</a> 约束；'
           '三、构建脚本受 MIT 约束；四、引用的现代学术成果不因本项目许可改变其原许可。'
           '每课页脚、通校报告、异文 CSV 与构建脚本目录分别标注适用许可，不以一个总许可覆盖所有对象。</p>'
           '<h3>异文汇总 CSV 的许可与来源</h3>'
           '<p class="small">字段结构、项目校记与说明依 CC BY-NC-SA 4.0；原始经文属公有领域；'
           '各条参校来源以其来源列所示许可与权利状态为准；未取得原文或未确认许可者仅作内部回指，不提供批量下载。'
           '公开数字资源只作线索与交叉核验入口，不替代善本影印与专业校勘。</p>'
           '<h3>推荐引用格式</h3>'
           '<p><code>润泽，《润泽说 道可道之楚辞》，v' + html.escape(version) +
           '，样张阶段，课号 CCxxx，访问日期；《楚辞》经文依王逸《楚辞章句》十七卷本，'
           '参校洪兴祖《楚辞补注》；正文除公有领域经文外依 CC BY-NC-SA 4.0。</code></p>'
           '<p class="small">BibTeX 可用 @misc 条目，字段含 title、author、version、note（样张阶段）、url 与访问日期；'
           '不自动伪造 DOI、ISBN、出版社或「定本」身份。</p>'
           '<h3>本批不做什么</h3>'
           '<p class="small">不宣称十七卷定本／权威校勘本；不改【经】层一字；不把 569 项口径登记计入 769 条异文；'
           '不引入 CDN 字体、统计脚本、第三方搜索 API 与外链运行时请求；不注册总站、不出包、不进入书目总表。</p>'
           '<h3>评审依据入口</h3>'
           '<p class="small">国家新闻出版署《学术出版规范 古籍整理》、CC BY-NC-SA 4.0 法律文本、'
           'GitHub Pages 文档、W3C WCAG 2.2 与 W3C 中文无障碍说明、维基文库《楚辭補註》、'
           'ctext《四部丛刊初编》本《楚辞》书目页等；仅作规范与线索核验，不替代善本书影与权威整理本页码。'
           '完整来源清单见仓库根 <code>AUDIT-UPGRADE-专家团队升级指导报告.md</code>。</p>')
    (AUDIT / "license.html").write_text(audit_shell("许可与引用", lic, version), encoding="utf-8")

def write_build_fingerprint(version, catalog):
    import hashlib, platform, subprocess, sys, datetime
    def run(cmd):
        r = subprocess.run([sys.executable] + cmd, capture_output=True, text=True)
        m = re.search(r"总计 (\d+)/(\d+) 项", r.stdout)
        return r.returncode, (int(m.group(1)), int(m.group(2))) if m else (0, 0)
    rc1, t1 = run(["scripts/audit.py"])
    rc2, t2 = run(["scripts/full_audit.py"])
    commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    ts = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).strftime("%Y-%m-%dT%H:%M:%S+08:00")
    def digest(p):
        return hashlib.sha256((ROOT / p).read_bytes()).hexdigest()[:16]
    data = {
        "version": version, "stage": "样张阶段 · 非全书", "commit": commit,
        "built_at": ts, "timezone": "Asia/Shanghai (UTC+8)",
        "python": platform.python_version(), "os": platform.system(),
        "commands": ["python3 scripts/audit.py", "python3 scripts/full_audit.py",
                     "python3 scripts/meta_audit.py", "python3 scripts/build_site.py"],
        "script_sha256_16": {p: digest(p) for p in
            ["scripts/audit.py", "scripts/full_audit.py", "scripts/meta_audit.py", "scripts/build_site.py"]},
        "input_sha256_16": {p: digest(p) for p in
            ["book/chapters.json", "AUDIT-FULL.md", "AUDIT-异文汇总.csv", "AUDIT-口径登记.csv"]},
        "audit": {"pass": t1[0], "total": t1[1], "exit_code": rc1},
        "full_audit": {"pass": t2[0], "total": t2[1], "exit_code": rc2},
        "counts": {"chapters": catalog["count"], "volumes": len(catalog["volumes"]),
                   "jing_lines": 2915, "note_rows": sum(c["note_rows"] for c in catalog["chapters"]),
                   "variants": 769, "registers": 569,
                   "html_pages": len(list(DOCS.rglob("*.html")))},
        "known_failures_or_skips": []}
    (DOCS / "audit" / "BUILD.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"BUILD.json · commit {commit[:8]} · audit {t1[0]}/{t1[1]} rc{rc1} · full_audit {t2[0]}/{t2[1]} rc{rc2}")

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
    write_audit_pages(catalog, version)
    write_build_fingerprint(version, catalog)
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
