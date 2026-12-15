#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""audit.py — 全库硬项验收（只读，不写文件；按 chapters.json 遍历，加课自动覆盖）

用法：python3 scripts/audit.py ；任一 FAIL 即非零退出。
独立底本核对基准 BASE_VERSES 写在脚本里，与课稿分离，避免自证。
"""
from __future__ import annotations
import json, re, sys, xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BOOK, FIG, DOCS = ROOT / "book", ROOT / "assets/fig", ROOT / "docs"
SECTIONS = ["一 解题", "二 经文", "三 韵读与句读", "四 字义与名物", "五 今译",
            "六 章旨", "七 辞脉", "八 分寸与边界", "九 存疑与异文", "十 跨典互证",
            "十一 双卡与图"]
# 独立底本基准（王逸《楚辞章句》本《离骚》经文，逐句；与课稿/附录分离）
BASE_VERSES = {
    "CC001": ["帝高阳之苗裔兮，朕皇考曰伯庸。", "摄提贞于孟陬兮，惟庚寅吾以降。",
              "皇览揆余初度兮，肇锡余以嘉名：", "名余曰正则兮，字余曰灵均。"],
    "CC002": ["纷吾既有此内美兮，又重之以修能。", "扈江离与辟芷兮，纫秋兰以为佩。",
              "汩余若将不及兮，恐年岁之不吾与。", "朝搴阰之木兰兮，夕揽洲之宿莽。"],
    "CC003": ["日月忽其不淹兮，春与秋其代序。", "惟草木之零落兮，恐美人之迟暮。",
              "不抚壮而弃秽兮，何不改此度？", "乘骐骥以驰骋兮，来吾道夫先路！"],
    "CC004": ["昔三后之纯粹兮，固众芳之所在。", "杂申椒与菌桂兮，岂惟纫夫蕙茝？", "彼尧舜之耿介兮，既遵道而得路。", "何桀纣之猖披兮，夫唯捷径以窘步。"],
    "CC005": ["惟夫党人之偷乐兮，路幽昧以险隘。", "岂余身之惮殃兮，恐皇舆之败绩。", "忽奔走以先后兮，及前王之踵武。", "荃不察余之中情兮，反信谗而齌怒。"],
    "CC006": ["余既不难夫离别兮，伤灵修之数化。", "余既滋兰之九畹兮，又树蕙之百亩。", "畦留夷与揭车兮，杂杜衡与芳芷。", "冀枝叶之峻茂兮，愿俟时乎吾将刈。"],
    "CC007": ["老冉冉其将至兮，恐修名之不立。", "朝饮木兰之坠露兮，夕餐秋菊之落英。", "苟余情其信姱以练要兮，长顑颔亦何伤。", "揽木根以结茝兮，贯薜荔之落蕊。"],
    "CC008": ["矫菌桂以纫蕙兮，索胡绳之纚纚。", "謇吾法夫前修兮，非世俗之所服。", "虽不周于今之人兮，愿依彭咸之遗则。", "长太息以掩涕兮，哀民生之多艰。"],
    "CC009": ["余虽好修姱以鞿羁兮，謇朝谇而夕替。", "既替余以蕙纕兮，又申之以揽茝。", "亦余心之所善兮，虽九死其犹未悔。", "怨灵修之浩荡兮，终不察夫民心。"],
    "CC010": ["众女嫉余之蛾眉兮，谣诼谓余以善淫。", "固时俗之工巧兮，偭规矩而改错。", "背绳墨以追曲兮，竞周容以为度。", "忳郁邑余侘傺兮，吾独穷困乎此时也。"],
    "CC011": ["宁溘死以流亡兮，余不忍为此态也！", "鸷鸟之不群兮，自前世而固然。", "何方圜之能周兮，夫孰异道而相安？", "屈心而抑志兮，忍尤而攘诟。"],
    "CC012": ["伏清白以死直兮，固前圣之所厚。", "悔相道之不察兮，延伫乎吾将反。", "回朕车以复路兮，及行迷之未远。", "步余马于兰皋兮，驰椒丘且焉止息。"],
    "CC013": ["进不入以离尤兮，退将复修吾初服。", "制芰荷以为衣兮，集芙蓉以为裳。", "不吾知其亦已兮，苟余情其信芳。", "高余冠之岌岌兮，长余佩之陆离。"],
    "CC014": ["芳与泽其杂糅兮，唯昭质其犹未亏。", "忽反顾以游目兮，将往观乎四荒。", "佩缤纷其繁饰兮，芳菲菲其弥章。", "民生各有所乐兮，余独好修以为常。"],
    "CC015": ["虽体解吾犹未变兮，岂余心之可惩？", "女媭之婵媛兮，申申其詈予。", "曰鮌婞直以亡身兮，终然夭乎羽之野。", "汝何博謇而好修兮，纷独有此姱节？"],
    "CC016": ["薋菉葹以盈室兮，判独离而不服。", "众不可户说兮，孰云察余之中情？", "世并举而好朋兮，夫何茕独而不予听？", "依前圣以节中兮，喟凭心而历兹。"],
    "CC017": ["济沅湘以南征兮，就重华而敶词。", "启《九辩》与《九歌》兮，夏康娱以自纵。", "不顾难以图后兮，五子用失乎家衖。", "羿淫游以佚畋兮，又好射夫封狐。"],
    "CC018": ["固乱流其鲜终兮，浞又贪夫厥家。", "浇身被服强圉兮，纵欲而不忍。", "日康娱而自忘兮，厥首用夫颠陨。", "夏桀之常违兮，乃遂焉而逢殃。"],
    "CC019": ["后辛之菹醢兮，殷宗用而不长。", "汤禹俨而祗敬兮，周论道而莫差。", "举贤而授能兮，循绳墨而不颇。", "皇天无私阿兮，览民德焉错辅。"],
    "CC020": ["夫维圣哲以茂行兮，苟得用此下土。", "瞻前而顾后兮，相观民之计极。", "夫孰非义而可用兮，孰非善而可服？", "阽余身而危死兮，览余初其犹未悔。"],
    "CC021": ["不量凿而正枘兮，固前修以菹醢。", "曾歔欷余郁邑兮，哀朕时之不当。", "揽茹蕙以掩涕兮，沾余襟之浪浪。", "跪敷衽以陈辞兮，耿吾既得此中正。"],
    "CC022": ["驷玉虬以乘鹥兮，溘埃风余上征。", "朝发轫于苍梧兮，夕余至乎县圃。", "欲少留此灵琐兮，日忽忽其将暮。", "吾令羲和弭节兮，望崦嵫而勿迫。"],
    "CC023": ["路漫漫其修远兮，吾将上下而求索。", "饮余马于咸池兮，总余辔乎扶桑。", "折若木以拂日兮，聊逍遥以相羊。", "前望舒使先驱兮，后飞廉使奔属。"],
    "CC024": ["鸾皇为余先戒兮，雷师告余以未具。", "吾令凤鸟飞腾兮，继之以日夜。", "飘风屯其相离兮，帅云霓而来御。", "纷总总其离合兮，斑陆离其上下。"],
    "CC025": ["吾令帝阍开关兮，倚阊阖而望予。", "时暧暧其将罢兮，结幽兰而延伫。", "世溷浊而不分兮，好蔽美而嫉妒。", "朝吾将济于白水兮，登阆风而绁马。"],
    "CC026": ["忽反顾以流涕兮，哀高丘之无女。", "溘吾游此春宫兮，折琼枝以继佩。", "及荣华之未落兮，相下女之可诒。", "吾令丰隆乘云兮，求宓妃之所在。"],
    "CC027": ["解佩纕以结言兮，吾令蹇修以为理。", "纷总总其离合兮，忽纬繣其难迁。", "夕归次于穷石兮，朝濯发乎洧盘。", "保厥美以骄傲兮，日康娱以淫游。"],
    "CC028": ["虽信美而无礼兮，来违弃而改求。", "览相观于四极兮，周流乎天余乃下。", "望瑶台之偃蹇兮，见有娀之佚女。", "吾令鸩为媒兮，鸩告余以不好。"],
    "CC029": ["雄鸠之鸣逝兮，余犹恶其佻巧。", "心犹豫而狐疑兮，欲自适而不可。", "凤皇既受诒兮，恐高辛之先我。", "欲远集而无所止兮，聊浮游以逍遥。"],
    "CC030": ["及少康之未家兮，留有虞之二姚。", "理弱而媒拙兮，恐导言之不固。", "世溷浊而嫉贤兮，好蔽美而称恶。", "闺中既以邃远兮，哲王又不寤。"],
    "CC031": ["怀朕情而不发兮，余焉能忍而与此终古！", "索藑茅以筳篿兮，命灵氛为余占之。", "曰两美其必合兮，孰信修而慕之？", "思九州之博大兮，岂唯是其有女？"],
    "CC032": ["曰勉远逝而无狐疑兮，孰求美而释女？", "何所独无芳草兮，尔何怀乎故宇？", "世幽昧以昡曜兮，孰云察余之善恶？", "民好恶其不同兮，惟此党人其独异。"],
    "CC033": ["户服艾以盈要兮，谓幽兰其不可佩。", "览察草木其犹未得兮，岂珵美之能当？", "苏粪壤以充帏兮，谓申椒其不芳。", "欲从灵氛之吉占兮，心犹豫而狐疑。"],
    "CC034": ["巫咸将夕降兮，怀椒糈而要之。", "百神翳其备降兮，九疑缤其并迎。", "皇剡剡其扬灵兮，告余以吉故。", "曰勉升降以上下兮，求榘矱之所同。"],
    "CC035": ["汤禹严而求合兮，挚咎繇而能调。", "苟中情其好修兮，又何必用夫行媒。", "说操筑于傅岩兮，武丁用而不疑。", "吕望之鼓刀兮，遭周文而得举。"],
    "CC036": ["宁戚之讴歌兮，齐桓闻以该辅。", "及年岁之未晏兮，时亦犹其未央。", "恐鹈鴂之先鸣兮，使夫百草为之不芳。", "何琼佩之偃蹇兮，众薆然而蔽之。"],
    "CC037": ["惟此党人之不谅兮，恐嫉妒而折之。", "时缤纷其变易兮，又何可以淹留。", "兰芷变而不芳兮，荃蕙化而为茅。", "何昔日之芳草兮，今直为此萧艾也。"],
    "CC038": ["岂其有他故兮，莫好修之害也。", "余以兰为可恃兮，羌无实而容长。", "委厥美以从俗兮，苟得列乎众芳。", "椒专佞以慢慆兮，樧又欲充夫佩帏。"],
    "CC039": ["固时俗之流从兮，又孰能无变化？", "览椒兰其若兹兮，又况揭车与江离。", "惟兹佩之可贵兮，委厥美而历兹。", "芳菲菲而难亏兮，芬至今犹未沬。"],
    "CC040": ["和调度以自娱兮，聊浮游而求女。", "及余饰之方壮兮，周流观乎上下。", "灵氛既告余以吉占兮，历吉日乎吾将行。", "折琼枝以为羞兮，精琼爢以为粻。"],
    "CC041": ["为余驾飞龙兮，杂瑶象以为车。", "何离心之可同兮，吾将远逝以自疏。", "邅吾道夫昆仑兮，路修远以周流。", "扬云霓之晻蔼兮，鸣玉鸾之啾啾。"],
    "CC042": ["朝发轫于天津兮，夕余至乎西极。", "凤皇翼其承旂兮，高翱翔之翼翼。", "忽吾行此流沙兮，遵赤水而容与。", "麾蛟龙使梁津兮，诏西皇使涉予。"],
    "CC043": ["路修远以多艰兮，腾众车使径待。", "路不周以左转兮，指西海以为期。", "屯余车其千乘兮，齐玉轪而并驰。", "驾八龙之婉婉兮，载云旗之委蛇。"],
    "CC044": ["抑志而弭节兮，神高驰之邈邈。", "奏《九歌》而舞《韶》兮，聊假日以媮乐。", "陟升皇之赫戏兮，忽临睨夫旧乡。", "仆夫悲余马怀兮，蜷局顾而不行。"],
    "CC045": ["国无人莫我知兮，又何怀乎故都！", "既莫足与为美政兮，吾将从彭咸之所居！"],
}
results = []

def check(name, ok, note=""):
    results.append((name, bool(ok), note))

cat = json.loads((BOOK / "chapters.json").read_text(encoding="utf-8"))
ver = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
readme = (ROOT / "README.md").read_text(encoding="utf-8")
chg = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
cff = (ROOT / "CITATION.cff").read_text(encoding="utf-8")
all_html = "".join(p.read_text(encoding="utf-8") for p in DOCS.rglob("*.html"))

# ---------- 全局 ----------
files = sorted(BOOK.glob("CC*.md"))
check("count 与已成课数一致", cat["count"] == len(files) == len(cat["chapters"]),
      f"count={cat['count']} / 课稿={len(files)}")
check("版本同号（全库）", cat["version"] == ver and f"v{ver}" in readme and f"v{ver}" in chg
      and f"version: {ver}" in cff and f"版本: {ver}" in (DOCS / "llms.txt").read_text(encoding="utf-8"), ver)
bad = re.findall(r"<link\b|<script\s+src=|<img\s+src=|@import|url\(\s*['\"]?https?:", all_html)
check("页面零外链（全站 html）", not bad, str(bad[:3]))

for c in cat["chapters"]:
    cid, q = c["id"], c["id"] + " "
    md = (BOOK / c["file"]).read_text(encoding="utf-8")
    htmlp = (DOCS / c["page"]).read_text(encoding="utf-8")
    notes = (BOOK / c["notes"]).read_text(encoding="utf-8")
    svg = (FIG / c["fig"]).read_text(encoding="utf-8")
    secs = re.findall(r"^## (.+)$", md, re.M)
    sec_body = {m.group(1): m.group(2) for m in re.finditer(r"^## (.+)$([\s\S]*?)(?=^## |\Z)", md, re.M)}
    jing = sec_body.get("二 经文", "")

    # 课稿本体
    check(q + "十一节齐全且次序不动", secs == SECTIONS, f"{len(secs)} 节")
    tags = {t: len(re.findall(r"^【" + t + r"】", md, re.M)) for t in "经训辞境"}
    check(q + "四层标签各至少一段", all(v >= 1 for v in tags.values()), str(tags))
    jie = sec_body.get("一 解题", "")
    check(q + "辞三判三句", "此辞谁在说" in jie and "说的是一件什么事" in jie and "凭什么被编在" in jie, "")
    check(q + "名物必落形", "名物必落形" in md and "可指" in md, "")
    base = BASE_VERSES.get(cid)
    check(q + "经文与独立底本逐字核", base is not None and
          all(("【经】" + v) in jing for v in base) and jing.count("【经】") == len(base),
          f"{len(base) if base else 0} 联 / {sum(len(v) for v in base) if base else 0} 字")
    check(q + "front matter 版本", f"version: {ver}" in md, ver)
    check(q + "页面十一节 h2", re.findall(r"<h2 id=\"s\d+\">([^<]+)</h2>", htmlp) == SECTIONS, "")
    check(q + "页脚版本同号", f"v{ver}" in htmlp, ver)
    check(q + "SVG 内联且四层分色", "<svg" in htmlp and all(
        f'class="{k}"' in htmlp for k in ["l-jing", "l-xun", "l-ci", "l-jing2"]), "")

    # 图
    try:
        r = ET.fromstring(svg)
        dims = (r.get("width"), r.get("height"), r.get("viewBox"))
    except ET.ParseError:
        dims = None
    colors = ["#f5efe2", "#2b2620", "#a33a2b", "#4a6a6a", "#b08d57"]
    check(q + "图 760×540 且纸墨五色",
          dims == ("760", "540", "0 0 760 540") and all(x in svg for x in colors), str(dims))

    # 小字附录
    nrows = re.findall(r"^### (句[^\n]+)$([\s\S]*?)(?=^### |\Z)", notes, re.M)
    yuan = "".join(re.search(r"^【原文】(.+)$", b, re.M).group(1).strip() for _, b in nrows)
    jing_all = "".join(p.removeprefix("【经】") for p in jing.splitlines() if p.strip().startswith("【经】"))
    check(q + "附录逐句原文合拢＝经文（逐字）", yuan == jing_all and len(nrows) == c["note_rows"],
          f"{len(nrows)} 句 / {len(yuan)} 字")
    triple = all(all(re.search(r"^【" + k + r"】\S", b, re.M) for k in ["释文", "小注", "校记"]) for _, b in nrows)
    check(q + "每句释文／小注／校记三行齐备", triple, f"{len(nrows)} 句 ×3")
    citation = all("〔见课稿第四节·底本注语辑录〕" in b for _, b in nrows)
    check(q + "小注逐条回指且课稿有注语辑录", citation and "底本注语辑录" in md
          and "不取为定论" in md and "未做逐字版本对校" in md, "")
    expanded = (htmlp.count('class="note-row"') == c["note_rows"] and 'class="notes" id="notes"' in htmlp
                and 'class="note-body"' in htmlp and 'display:none' not in htmlp and 'hidden' not in htmlp
                and '<p class="notes-lead">' in htmlp)
    check(q + "页面小字块存在且默认展开", expanded, f"{c['note_rows']} 行 · 无折叠/隐藏")
    check(q + "附录版本同号", f"version: {ver}" in notes, ver)

ok = all(r[1] for r in results)
for n, v, note in results:
    print(f"{'PASS' if v else 'FAIL'}  {n}" + (f"  · {note}" if note else ""))
print(f"\n总计 {sum(r[1] for r in results)}/{len(results)} 项 · {'全部通过' if ok else '存在未通过项'}")
sys.exit(0 if ok else 1)
