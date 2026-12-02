"""Thai ghost legends, folklore origins & traditional belief storyteller.

Generates DODI-style curiosity-driven folklore narratives explaining the origins,
beliefs, and taboos behind famous Thai ghosts & mysteries (ผีกระสือ, ผีปอบ,
นางตานี, เปรต, ผีกองกอย, ความเชื่อโบราณ).
"""
from __future__ import annotations

import datetime
import json
import logging
import re
from dataclasses import dataclass, field
from typing import Any

import requests

logger = logging.getLogger(__name__)

GEMINI_GENERATE_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models/"
    "gemini-3.8-flash:generateContent"
)


@dataclass
class GhostBeat:
    beat_id: str  # hook | origin | belief | taboo | outro
    badge: str
    headline: str
    visual_cue: str
    icon_name: str
    highlight_lines: list[str]
    spoken_script: str
    visual_prompt: str = ""


@dataclass
class GhostStory:
    title: str
    category: str
    theme: str
    summary: str
    caption: str
    hashtags: list[str]
    beats: list[GhostBeat]
    metadata: dict[str, Any] = field(default_factory=dict)


def get_bangkok_now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=7)))


def infer_ghost_seo_hashtags(title: str, category: str) -> list[str]:
    text = f"{title} {category}".lower()
    tags = ["#ตำนานผีไทย", "#ความเชื่อโบราณ"]
    topic_map = [
        (("ผ่าจ้าน", "ล้านนา", "ตัดขาด"), ["#พิธีผ่าจ้าน", "#ความเชื่อล้านนา"]),
        (("เสือสมิง", "เขาขวาง", "สมิง"), ["#เสือสมิง", "#เรื่องเล่าพรานป่า"]),
        (("หมอผี", "โหงพราย", "คาถา"), ["#หมอผี", "#อาคมโบราณ"]),
        (("กระสือ", "ลอย", "ตากผ้า"), ["#ผีกระสือ", "#ตำนานพื้นบ้าน"]),
        (("ปอบ", "ผิดครู", "ว่าน"), ["#ผีปอบ", "#ความเชื่ออีสาน"]),
        (("ตานี", "กล้วย", "นางตานี"), ["#นางตานี", "#ต้นกล้วยตานี"]),
        (("เปรต", "เคาะจาน", "วัด", "กิเลส"), ["#เปรต", "#ข้อห้ามโบราณ"]),
        (("กองกอย", "ป่า", "พราน"), ["#ผีกองกอย", "#เรื่องลี้ลับ"]),
        (("กระจก", "หวีผม", "ขวัญ"), ["#ข้อห้ามคนโบราณ", "#ความเชื่อ"]),
    ]
    for kws, extras in topic_map:
        if any(k in text for k in kws):
            for tag in extras:
                if tag not in tags:
                    tags.append(tag)
        if len(tags) >= 6:
            break
    for base in ("#เรื่องผี", "#เล่าเรื่องผี", "#เรื่องลี้ลับ", "#Shorts"):
        if base not in tags and len(tags) < 8:
            tags.append(base)
    return tags


def build_ghost_caption(
    title: str,
    hook_line: str,
    summary: str,
    bullet_clues: list[str],
    hashtags: list[str] | None = None,
) -> str:
    tags = hashtags or infer_ghost_seo_hashtags(title, "")
    clues = "\n".join(f"• {c}" for c in bullet_clues[:3])
    return (
        f"🕯️【{title.strip()}】\n"
        f"{hook_line.strip()}\n\n"
        f"{summary.strip()}\n\n"
        f"📜 สรุปความเชื่อและที่มา:\n"
        f"{clues}\n\n"
        f"💬 บ้านใครเคยได้ยินเรื่องเล่าหรือข้อห้ามแบบนี้บ้าง? คอมเมนต์เล่าสู่กันฟังได้ครับ\n"
        f"🔔 กดติดตามไว้ ฟังตำนานผีไทยและความเชื่อโบราณตอนต่อไป!\n\n"
        f"{' '.join(tags[:8])}"
    )


CURATED_VISUAL_PROMPTS: dict[tuple[str, str], str] = {
    ("หมอผี", "hook"): "Moody twilight inside an old rural Thai teak house shrine room lit by brass oil lamps, elderly Thai folk spirit doctor (Mor Phi) wearing traditional indigo cotton shirt facing flickering shadow over ancient palm-leaf scripture",
    ("หมอผี", "origin"): "Close-up of weathered Thai shaman hands carving sacred Thai Yantra script onto dried palm leaves with brass stylus beside beeswax candles, jasmine garland, and betel leaf tray",
    ("หมอผี", "story_setup"): "Young Thai villager named Somchai wearing faded dark cotton shirt standing at midnight outside an ancient wooden Thai temple crematorium surrounded by tall banyan tree roots and soft mist",
    ("หมอผี", "escalation"): "Inside dim Thai wooden stilt house bedroom at dusk, earthenware altar jar draped with red cloth glowing faintly beside extinguished incense sticks while villager watches anxiously from doorway",
    ("หมอผี", "ritual_prep"): "Thai village elder ritual master pouring holy lustral water (nam mon) from carved brass alms bowl onto white cotton thread stretched across rustic wooden floor past earthen jar",
    ("หมอผี", "climax"): "Tense climax inside Thai wooden pavilion: wind gusts blowing out altar candles, white sacred thread trembling between Somchai and elderly master holding sacred brass dagger",
    ("หมอผี", "meaning"): "Elderly Thai village master sitting calmly on wooden temple porch at warm morning sunrise speaking gently to young villager holding floral incense tray, serene golden light",
    ("หมอผี", "outro"): "Peaceful wide twilight view of rural Thai village stilt house silhouette and ancient temple Chedi under deep amber sunset sky, calm golden glow",
    ("ผ่าจ้าน", "hook"): "Open wooden teak window of a northern Thai stilt house at golden-orange twilight dusk, faint translucent ghostly male silhouette standing quietly beside a bamboo fence and clay water jar outside",
    ("ผ่าจ้าน", "origin"): "Close-up of weathered tan hands of an elderly northern Thai ritual master in white linen robe tying white sacred cotton thread (sai sin) over folded green banana leaves, incense sticks and terracotta bowl inside a wooden Thai pavilion",
    ("ผ่าจ้าน", "story_setup"): "Khamkaew, a young rural Thai village woman with warm tan skin wearing cotton khao krasao blouse and pha thung sarong, sitting nervously hugging her knees on a woven reed mat inside a dim wooden bedroom looking at a closed wooden door",
    ("ผ่าจ้าน", "escalation"): "Uncle Man, a middle-aged Thai villager wearing blue mohom shirt and pha khao ma waistcloth holding a glowing bamboo oil torch outside looking at faint muddy footprints climbing wooden stilt house stairs past banana trees",
    ("ผ่าจ้าน", "ritual_prep"): "Courtyard outside a rural Thai wooden stilt house at dusk lit by warm flickering torches, elderly white-clad Thai ritual elder chanting with palms together over banana-leaf offerings and white cotton thread stretched from the house stairs",
    ("ผ่าจ้าน", "climax"): "Dramatic low-angle Thai folklore shot: traditional Thai ceremonial blade cleanly slicing taught white sacred cotton thread and a banana stem in half mid-air surrounded by warm orange candlelight smoke outside wooden house stairs",
    ("ผ่าจ้าน", "meaning"): "Khamkaew, rural Thai woman in traditional pha thung skirt and pale blouse bowing peacefully with palms together in front of a golden northern Thai Buddhist temple viharn under soft warm morning sunlight",
    ("ผ่าจ้าน", "outro"): "Peaceful wide twilight view of rural northern Thai wooden stilt houses beside golden rice paddies and palm silhouettes under warm terracotta sunset clouds, quiet glowing lantern on porch",
    ("กระสือ", "hook"): "Young Thai village woman hanging white shirts on a bamboo clothesline outside a warm wooden Thai stilt house at golden sunset twilight, glancing nervously over her shoulder",
    ("กระสือ", "origin"): "Elder Thai grandmother sitting inside a warm wooden Thai room lit by golden oil lamp passing a glowing ceremonial bowl to a young Thai woman in calm twilight shadows",
    ("กระสือ", "belief"): "Thai folklore illustration of the glowing ghostly Krasue female head floating softly above tropical banana trees in warm dusk twilight sky with faint ethereal emerald light wisps, traditional wooden houses below",
    ("กระสือ", "taboo"): "Young Thai villager hurriedly taking white shirts off a clothesline and placing thorny Ziziphus jujube branches along a wooden stilt house veranda in warm amber sunset light",
    ("กระสือ", "outro"): "Calm traditional Thai village wooden house porch at warm twilight sunset with glowing golden lantern, young Thai storyteller sitting thoughtfully looking at viewer",
    ("ปอบ", "hook"): "Traditional Thai village elder mystic lighting incense sticks inside a warm terracotta wooden shrine room with ancient palm-leaf scripture manuscript and golden candlelight",
    ("ปอบ", "origin"): "Serious Thai folk healer monk or elder teaching spells from an old palm-leaf book inside a warm wooden hall bathed in golden sunset rays through slatted windows",
    ("ปอบ", "belief"): "Tense twilight scene of a villager with shadowed glowing eyes peering cautiously out from behind a wooden doorway inside an Isan Thai village house",
    ("ปอบ", "taboo"): "Thai village shaman doctor holding sacred white cotton thread and fresh aromatic herbal ginger roots (wan-fai) in warm glowing torchlight outside a village home",
    ("ปอบ", "outro"): "Warm golden sunset over serene traditional Isan Thai wooden village houses and rice fields with gentle evening lantern glow",
    ("เคาะจาน", "hook"): "Young Thai boy tapping a ceramic rice bowl with a metal spoon at an old wooden family dinner table in warm evening candlelight while an elder gently raises a hand to stop him",
    ("เคาะจาน", "origin"): "Folklore illustration of a tall thin giant Preta ghost silhouette towering beside a golden Thai temple pagoda against a warm amber-indigo sunset sky, villagers looking up in awe",
    ("เคาะจาน", "belief"): "Quiet Thai wooden house courtyard at dusk with warm kitchen window glow and faint mist drifting near an empty wooden dining bench outside",
    ("เคาะจาน", "taboo"): "Thai family eating respectfully together on a woven mat in warm golden lamp light pouring clean ceremonial water (kruat nam) over a brass tray",
    ("เคาะจาน", "outro"): "Serene ancient Thai temple stupa beside a golden twilight river reflecting sunset clouds, peaceful atmospheric storybook vibe",
    ("ตานี", "hook"): "Traditional Thai wooden stilt house with lush wild banana palm trees growing right beside a warm sunlit bedroom window in late afternoon",
    ("ตานี", "origin"): "Graceful Thai female spirit Nang Tani dressed in soft pale-green traditional sabai standing gently beside blooming banana blossom under silver-gold moonlight",
    ("ตานี", "belief"): "Thai villagers tying colorful three-color silk ribbons and placing flower garlands respectfully around a tall wild banana tree trunk at warm dusk",
    ("ตานี", "taboo"): "Moonlit shadows of tall banana leaves swaying playfully across wooden floorboards outside a traditional Thai bedroom window",
    ("ตานี", "outro"): "Calm Thai riverside garden with banana palms, glowing golden paper lantern on wooden porch, warm sunset sky",
    ("กองกอย", "hook"): "Experienced Thai forest tracker kneeling with a brass lantern in warm jungle dusk looking down closely at small muddy footprints pointing backward on a forest trail",
    ("กองกอย", "origin"): "Small mysterious jungle spirit silhouette standing on one leg among mossy tropical trees and bamboo thickets in golden twilight forest mist",
    ("กองกอย", "belief"): "Two Thai campers sleeping tucked neatly beside a warm crackling campfire in a bamboo shelter inside a deep tropical forest at twilight",
    ("กองกอย", "taboo"): "Forest hunter tying hiking boots pointing outward beside a warm campfire glow while mist rolls softly across fern leaves",
    ("กองกอย", "outro"): "Sunlight and warm evening mist filtering through tall ancient Thai forest trees above a winding wooden trail",
    ("กระจก", "hook"): "Young Thai woman standing in front of an ornate carved wooden bedroom mirror holding a wooden comb in warm flickering amber candlelight",
    ("กระจก", "origin"): "Old Thai bedroom at dusk with subtle eerie reflection showing a faint pale shadow behind a young person standing before an antique wooden dressing mirror",
    ("กระจก", "belief"): "Close-up of warm flickering oil lamp flame casting dramatic long moving shadows across traditional teak wood walls and carved mirror frame",
    ("กระจก", "taboo"): "Elderly Thai grandmother gently draping a clean cream cloth cover over a tall standing wooden bedroom mirror before bedtime in warm lantern glow",
    ("กระจก", "outro"): "Peaceful quiet Thai wooden bedroom bathed in warm twilight glow with soft window curtains and a covered mirror",
}


def _lookup_visual_prompt(title: str, beat_id: str, headline: str, cue: str) -> str:
    for (kw, bid), prompt in CURATED_VISUAL_PROMPTS.items():
        if kw in title and bid == beat_id:
            return prompt
    return f"{headline}, {cue}, traditional Thai village twilight folklore scene with expressive Thai character"


def _curated_episodes() -> list[GhostStory]:
    episodes: list[GhostStory] = []

    def add_ep(
        title: str,
        category: str,
        theme: str,
        summary: str,
        clues: list[str],
        beats_data: list[tuple[str, str, str, str, list[str], str]],
    ) -> None:
        tags = infer_ghost_seo_hashtags(title, category)
        beats = [
            GhostBeat(
                beat_id=bid,
                badge=badge,
                headline=hl,
                visual_cue=cue,
                icon_name=icon,
                highlight_lines=lines,
                spoken_script=script,
                visual_prompt=_lookup_visual_prompt(title, bid, hl, cue),
            )
            for bid, badge, hl, cue, icon, lines, script in beats_data
        ]
        episodes.append(
            GhostStory(
                title=title,
                category=category,
                theme=theme,
                summary=summary,
                caption=build_ghost_caption(title, beats[0].spoken_script, summary, clues, tags),
                hashtags=tags,
                beats=beats,
            )
        )

    add_ep(
        title="อาคมหมอผี & โหงพราย คืออะไร? เปิดความเชื่อเรื่องเล่นของที่ไม่มีวันถอยหลังได้",
        category="ความเชื่อโบราณ",
        theme="crimson",
        summary="เจาะลึกความเชื่อเรื่องหมอผี การเลี้ยงพราย และกฎเหล็กของคนเล่นอาคมโบราณ ทำไมคำสารภาพของหมอผีจึงมักจบลงด้วยคำเตือนเดียวกัน",
        clues=[
            "ความเชื่อเรื่องโหงพราย เกิดจากการผูกวิญญาณผู้ตายโหงไว้ใช้งานตามสายไสยศาสตร์",
            "คนเล่นอาคมต้องถือศีลและข้อห้ามอย่างเคร่งครัด หากผิดครูของจะย้อนเข้าตัว",
            "สุดท้ายหมอผีโบราณจำนวนมากเลือกทิ้งอาคม เพราะรู้ว่าเวรกรรมไม่มีทางหนีพ้น",
        ],
        beats_data=[
            (
                "hook",
                "ตำนานไสยศาสตร์ไทย",
                "ทำไมหมอผีตัวจริงถึงกลัววันหมดอายุของอาคม?",
                "ห้องบูชาเรือนไทยแสงตะเกียงกับใบลานเก่า",
                "shrine",
                ["อาคมช่วยสมหวังได้ชั่วคราว", "แต่เบื้องหลังอาจมีราคาที่ต้องจ่ายตลอดชีวิต"],
                "เคยสงสัยไหมครับว่า ทำไมหมอผีผู้มีอาคมแก่กล้าในเรื่องเล่าโบราณ เกือบทุกคนมักพูดคำเดียวกันในบั้นปลายชีวิตว่า หากย้อนเวลากลับไปได้ จะไม่ขอยุ่งเกี่ยวกับสายดำเด็ดขาด เรื่องนี้ซ่อนความเชื่อน่าขนลุกเรื่องโหงพรายเอาไว้ครับ",
            ),
            (
                "origin",
                "ที่มาความเชื่อ",
                "‘โหงพราย’ กับวิชาผูกวิญญาณในตำราโบราณ",
                "มือหมอผีจารอักขระบนใบลานข้างพานบูชา",
                "lantern",
                ["เชื่อกันว่าโหงพรายคือวิญญาณที่ตายก่อนวัยอันควร", "ถูกนำมาเลี้ยงด้วยเครื่องเซ่นเพื่อใช้งานทางไสยศาสตร์"],
                "ตามตำราความเชื่อพื้นบ้านของไทย คำว่า โหงพราย หมายถึงวิญญาณผู้เสียชีวิตอย่างกะทันหันหรือยังติดห่วงทางโลก หมอผีสายมืดสมัยก่อนมักใช้มนต์คาถาและเครื่องเซ่นผูกจิตเอาไว้ เพื่อช่วยเฝ้าบ้าน ช่วยค้าขาย หรือส่งไปทำร้ายศัตรู",
            ),
            (
                "story_setup",
                "เรื่องเล่าเตือนใจ",
                "คืนที่ ‘สมชาย’ ขอลองของต้องห้ามหลังเมรุร้าง",
                "สมชายยืนหน้าเมรุวัดไทยท่ามกลางหมอกสลัว",
                "village",
                ["ความอยากลองวิชาบังตา", "นำไปสู่คำสาบานที่ผูกชีวิตไว้กับเงามืด"],
                "เรื่องเล่าคล้ายกันนี้มักเริ่มต้นจากความอยากได้ใคร่มี เหมือนเรื่องของ สมชาย ชายหนุ่มในหมู่บ้านริมน้ำ ที่แอบไปขอเรียนวิชาปลุกพรายจากอาจารย์เฒ่าหลังวัดร้าง เพื่อหวังให้ช่วยพลิกชีวิตจากความยากจนภายในชั่วข้ามคืน",
            ),
            (
                "escalation",
                "จุดเริ่มต้นหายนะ",
                "เมื่อของที่เลี้ยงไว้เริ่มทวงสัญญาในความมืด",
                "ตุ่มน้ำและหิ้งบูชาผ้าแดงในห้องเรือนไม้สลัว",
                "night_path",
                ["แรกๆ ทุกอย่างดูสมหวังเร็วผิดปกติ", "แต่ไม่นานคนในบ้านเริ่มได้ยินเสียงกระซิบยามวิกาล"],
                "ช่วงแรกสมชายได้โชคลาภและเงินทองมาอย่างน่าอัศจรรย์ แต่กฎเหล็กของหมอผีคือ ห้ามลืมเซ่นไหว้และห้ามผิดศีลข้อห้ามเด็ดขาด ทันทีที่สมชายเผลอละเลยในวันพระ ธูปบนหิ้งผ้าแดงก็ดับวูบ พร้อมเสียงฝีเท้าเดินวนรอบเสาเรือนตลอดทั้งคืน",
            ),
            (
                "ritual_prep",
                "พิธีถอนอาคม",
                "การขอขมาครูและล้างน้ำมนต์ศักดิ์สิทธิ์",
                "พ่อครูทำพิธีน้ำมนต์ขันทองเหลืองและด้ายสายสิญจน์",
                "shrine",
                ["การปล่อยสิ่งที่เลี้ยงไว้ไม่ใช่เรื่องง่าย", "ต้องทำพิธีถอนครูและขออโหสิกรรมอย่างถูกต้อง"],
                "เมื่อทนแรงกดดันไม่ไหว สมชายต้องไปกราบขอความช่วยเหลือจากพ่อครูสายขาวให้นำน้ำมนต์ธรณีสารมาพรมล้าง และโยงด้ายสายสิญจน์ทำพิธีขอขมาปลดปล่อยดวงวิญญาณที่ผูกพันกันไว้ให้ออกจากเรือน",
            ),
            (
                "climax",
                "วินาทีแตกหัก",
                "สายสิญจน์สั่นไหวท่ามกลางแรงลมยามดึก",
                "แสงเทียนดับวูบและด้ายสายสิญจน์สั่นสะท้านหน้าแท่นพิธี",
                "lantern",
                ["ตามความเชื่อ การปลดปล่อยอาจเกิดแรงปะทะ", "ผู้ที่เคยใช้ชีวิตผู้อื่นย่อมต้องชดใช้ด้วยใจที่หวาดกลัว"],
                "เล่ากันว่าทันทีที่สวดถอนอาคม ลมหนาวที่ไม่รู้ทิศพัดเข้ามาดับเทียนแท่นพิธีจนเกือบมืดสนิท ด้ายสายสิญจน์ตึงสั่นราวกับมีคนดึงยื้อไว้ ก่อนจะขาดผึงลงพร้อมความเงียบงันที่ทิ้งบทเรียนราคาแพงไว้ให้ผู้เกี่ยวข้องจำไม่ลืม",
            ),
            (
                "meaning",
                "แก่นธรรมโบราณ",
                "เหตุผลที่คนโบราณห้ามยุ่งเกี่ยวกับ ‘ของเข้าตัว’",
                "พ่อครูนั่งสนทนาสอนสมชายบนชานเรือนวัดยามเช้า",
                "river",
                ["ไม่มีทางลัดใดที่ได้มาโดยไม่ต้องแลกเปลี่ยน", "สติและความสุจริตคือเกราะคุ้มครองที่ดีที่สุด"],
                "สุดท้ายแล้ว คำสารภาพของหมอผีในทุกยุคทุกสมัยมักลงเอยด้วยบทเรียนเดียวกันครับ ว่าไสยศาสตร์อาจทำให้ใจคนฮึกเหิมได้ชั่วคราว แต่ไม่มีทางเอาชนะกฎแห่งกรรมได้ การใช้ชีวิตด้วยสติและไม่เบียดเบียนใคร คือเกราะป้องกันที่แข็งแกร่งที่สุด",
            ),
            (
                "outro",
                "ชวนคิดก่อนนอน",
                "หากได้ยินเรื่องเตือนใจเรื่องเล่นของ คุณคิดอย่างไร?",
                "ภาพมุมกว้างเรือนไม้ไทยกับเจดีย์วัดยามอาทิตย์ตก",
                "village",
                ["พิมพ์ความเห็นของคุณไว้ในคอมเมนต์", "กดติดตามไว้ฟังตำนานความเชื่อตอนต่อไป"],
                "แล้วคุณล่ะครับ คิดว่าเรื่องเล่าเตือนใจของหมอผีโบราณ ซ่อนบทเรียนอะไรให้คนยุคนี้บ้าง ลองพิมพ์คุยกันในคอมเมนต์นะครับ แล้วพบกันใหม่ตอนหน้าครับ",
            ),
        ],
    )

    add_ep(
        title="พิธีผ่าจ้าน คืออะไร? ทำไมคนโบราณต้องทำพิธี “ตัดขาด” คนเป็นกับคนตาย",
        category="ความเชื่อล้านนา",
        theme="crimson",
        summary="เปิดตำนานพิธีกรรมเก่าแก่ของชาวเหนือ ที่จัดขึ้นเพื่อตัดสายใยอาลัยระหว่างวิญญาณผู้ล่วงลับกับคนในครอบครัว",
        clues=[
            "คำว่า 'จ้าน' ในภาษาเหนือหมายถึงการสับตัดหรือแยกออกจากกันอย่างเด็ดขาด",
            "เชื่อว่าหากคนตายยังห่วงเรือน หรือคนเป็นร้องไห้เรียกหาไม่หยุด จะเกิดเคราะห์ร้าย",
            "แฝงกุศโลบายลึกซึ้งเพื่อเยียวยาใจให้คนที่ยังอยู่ยอมรับความจริงและเดินหน้าต่อ",
        ],
        beats_data=[
            (
                "hook",
                "ความเชื่อล้านนา",
                "เคยได้ยินคำว่า ‘พิธีผ่าจ้าน’ ไหมครับ?",
                "หน้าต่างเรือนไม้สักยามโพล้เพล้และเงาร่างที่ชานบ้าน",
                "village",
                ["ต่อให้คนที่เรารักจะจากไปแล้ว", "แต่วิญญาณอาจยังไม่ยอมตัดใจจากคนเป็น"],
                "เคยได้ยินคำว่า พิธีผ่าจ้าน ไหมครับ ชาวล้านนาสมัยโบราณเชื่อกันว่า ต่อให้คนที่เรารักจะจากโลกนี้ไปแล้ว แต่บางครั้งดวงวิญญาณของเขากลับยังไม่ยอมตัดใจจากคนเป็น และยังวนเวียนกลับมาหาที่เรือนเดิมทุกค่ำคืน",
            ),
            (
                "origin",
                "รากความหมายโบราณ",
                "คำว่า ‘จ้าน’ แปลว่าอะไรในภาษาเหนือ?",
                "มือพ่อหนานมัดด้ายสายสิญจน์และขันดอกไม้ล้านนา",
                "shrine",
                ["'จ้าน' ในภาษาเหนือแปลว่า สับ ตัด หรือแยกขาด", "คือการตัดสายสัมพันธ์สองภพภูมิออกจากกัน"],
                "คำว่า จ้าน ในภาษาถิ่นเหนือ แปลว่า ขาด ตัด หรือแยกออกจากกันครับ พิธีผ่าจ้าน จึงหมายถึงพิธีกรรมศักดิ์สิทธิ์ของหมอเมือง ที่ทำขึ้นเพื่อสับตัดสายใยความผูกพันระหว่างวิญญาณผู้ตาย กับครอบครัวที่ยังมีชีวิตอยู่ ให้แยกทางกันเดินอย่างเด็ดขาด",
            ),
            (
                "story_setup",
                "เรื่องเล่าชาวบ้าน",
                "เสียงเดินบนชานเรือนของ ‘คำแก้ว’ หลังคืนเผา",
                "คำแก้วหญิงชาวบ้านนั่งกอดเข่าในเรือนไม้สลัว",
                "krasue",
                ["หลังสามีจากไปกะทันหัน", "ทุกตีสองจะมีเสียงคนเดินหยุดหน้าห้องนอน"],
                "เล่ากันว่าเหตุการณ์ทำนองนี้มักเกิดกับบ้านที่สูญเสียคนรักไปอย่างกะทันหัน เหมือนเรื่องของ คำแก้ว หญิงชาวบ้านในหมู่บ้านริมดอย หลังงานศพสามีผ่านไปได้สามคืน ทุกช่วงเวลาตีสอง เธอมักจะได้ยินเสียงฝีเท้าเดินขึ้นบันไดเรือนไม้ แล้วมาหยุดนิ่งอยู่หน้าประตูห้องนอนเสมอ",
            ),
            (
                "escalation",
                "ลางบอกเหตุ",
                "ทำไมคนโบราณจึงกลัวสายใยที่ยังไม่ขาด?",
                "ลุงมั่นถือคบไฟส่องรอยเท้าเปื้อนดินบนบันไดไม้",
                "lantern",
                ["คนตายที่ห่วงเรือนจะไม่ยอมไปผุดไปเกิด", "ส่วนคนเป็นมักล้มป่วยและซูบผอมลงอย่างหาสาเหตุไม่ได้"],
                "ลุงมั่น เพื่อนบ้านเก่าแก่ที่เดินถือไต้มาดูรอยดินบนชานเรือนรีบเตือนคำแก้วทันทีครับ เพราะคนเฒ่าคนแก่เชื่อว่า หากคนตายยังห่วงเรือน ห่วงลูกเมีย หรือคนเป็นยังร้องไห้คร่ำครวญเรียกหาไม่หยุด สายใยอาลัยนั้นจะกลายเป็นบ่วงผูกให้คนเป็นเจ็บป่วย ซูบผอมลงทุกวัน",
            ),
            (
                "ritual_prep",
                "ตระเตรียมพิธีกรรม",
                "เครื่องสังเวยใบตองและด้ายสายสิญจน์",
                "พ่อหนานนุ่งขาวประกอบพิธีลานหน้าเรือนไทยยามค่ำ",
                "shrine",
                ["เตรียมกระบอกไม้ไผ่ ใบตอง และด้ายสายสิญจน์", "ขึงโยงจากหน้าบันไดบ้านสู่ลานดิน"],
                "เมื่อปล่อยไว้ไม่ได้ ผู้เฒ่าในหมู่บ้านจึงให้เชิญ พ่อหนาน หมอทำพิธีมาทำพิธีผ่าจ้านที่ลานหน้าบ้านก่อนฟ้าสาง พ่อหนานจะเตรียมกระทงใบตอง อาหารคาวหวาน กระบอกไม้ไผ่ และโยงด้ายสายสิญจน์สีขาวจากขอบประตูเรือนลงมาถึงกลางลานดิน",
            ),
            (
                "climax",
                "วินาทีตัดขาด",
                "“ทางใครทางมัน อย่าได้มาพัวพันกันอีก”",
                "มีดพิธีฟันสายสิญจน์และก้านกล้วยขาดสะบั้นกลางควันธูป",
                "night_path",
                ["พ่อหนานฟันด้ายและก้านกล้วยขาดเป็นสองท่อน", "ประกาศส่งวิญญาณให้ไปสู่สุคติ"],
                "พอถึงช่วงสำคัญ พ่อหนานจะสวดบอกกล่าวดวงวิญญาณให้อโหสิกรรมต่อกัน ก่อนจะหยิบมีดหมอฟันด้ายสายสิญจน์และก้านกล้วยให้ขาดสะบั้นเป็นสองท่อนต่อหน้าคนในบ้าน พร้อมกล่าวคำประกาศิตว่า ตั้งแต่นี้ไป ทางใครทางมัน อย่าได้ห่วงหาหรือมาพัวพันกันอีกเลย",
            ),
            (
                "meaning",
                "แก่นความเชื่อ",
                "กุศโลบายปลอบใจให้ ‘คนเป็น’ ปล่อยวาง",
                "คำแก้วพนมมือไหว้พระหน้าวิหารวัดล้านนายามเช้า",
                "river",
                ["ความน่ากลัวแท้จริงซ่อนความปรารถนาดีไว้", "ช่วยให้คนที่ยังอยู่ทำใจยอมรับความสูญเสีย"],
                "มองผิวเผินพิธีผ่าจ้านอาจดูเด็ดขาดและน่ากลัว แต่ลึกๆ แล้ว คนโบราณซ่อนกุศโลบายทางจิตวิทยาไว้ได้อย่างงดงามครับ เพราะบางครั้งวิญญาณไม่ได้เป็นฝ่ายผูกมัดเราไว้ แต่ความโศกเศร้าและการไม่ยอมปล่อยวางของคนเป็นต่างหาก ที่ขังหัวใจเราไว้กับอดีต",
            ),
            (
                "outro",
                "ชวนคิดก่อนนอน",
                "ความรักความห่วงใย ผูกเราข้ามภพได้จริงไหม?",
                "วิวหมู่บ้านเรือนไทยริมทุ่งนายามอาทิตย์อัสดง",
                "village",
                ["พิมพ์มุมมองของคุณไว้ในคอมเมนต์", "กดติดตามไว้ฟังตำนานความเชื่อตอนต่อไป"],
                "แล้วคุณล่ะครับ เชื่อไหมว่าความรักและความผูกพัน ยังสามารถผูกคนเป็นกับคนที่จากไปแล้วไว้ด้วยกันได้จริงไหม ลองพิมพ์เล่าความเชื่อหรือเรื่องเล่าแถวบ้านคุณไว้ในคอมเมนต์นะครับ แล้วพบกันใหม่ตอนหน้าครับ",
            ),
        ],
    )

    add_ep(
        title="ผีกระสือคืออะไร? ทำไมโบราณถึงห้ามตากผ้าไว้นอกบ้านตอนกลางคืน",
        category="ตำนานผีไทย",
        theme="crimson",
        summary="ตำนานผีพื้นบ้านที่อยู่คู่สังคมไทยมานาน เบื้องหลังดวงไฟสีเขียววาบยามดึกและข้อห้ามเรื่องราวตากผ้า",
        clues=[
            "ความเชื่อเรื่องผู้ต้องอาคมหรือสืบทอดทายาทผ่านน้ำลาย",
            "กลางวันเป็นคนธรรมดา แต่ตกดึกจะถอดหัวพร้อมเครื่องในลอยหากิน",
            "เหตุผลที่คนโบราณห้ามตากผ้าค้างคืน เพราะเชื่อว่าจะถูกใช้เช็ดปาก",
        ],
        beats_data=[
            (
                "hook",
                "ตำนานผีไทย",
                "ทำไมคนโบราณห้ามตากผ้าไว้นอกบ้านตอนกลางคืน?",
                "เรือนไม้ไทยยามโพล้เพล้",
                "krasue",
                ["ข้อห้ามที่คนรุ่นปู่ย่าเตือนกันเสมอ", "ล้วนโยงไปถึงตำนานของผีกระสือ"],
                "รู้ไหมครับว่าทำไมคนโบราณถึงห้ามตากเสื้อผ้าทิ้งไว้นอกบ้านตอนกลางคืน ข้อห้ามธรรมดานี้มีที่มาตรงๆ จากตำนานผีกระสือครับ",
            ),
            (
                "origin",
                "ที่มาความเชื่อ",
                "ผีกระสือคืออะไรในตำนานพื้นบ้าน?",
                "แสงตะเกียงในหมู่บ้านชนบท",
                "village",
                ["ตามความเชื่อโบราณ ผีกระสือมักสิงในร่างผู้หญิง", "กลางวันใช้ชีวิตเหมือนคนปกติทั่วไปทุกอย่าง"],
                "ตามตำนานความเชื่อพื้นบ้านของไทย ผีกระสือไม่ได้เกิดจากวิญญาณคนตายครับ แต่มักเกิดจากผู้ที่เรียนอาคมพลาด หรือรับสืบทอดต่อกันผ่านน้ำลายจากคนเฒ่าคนแก่ก่อนสิ้นใจ",
            ),
            (
                "belief",
                "ยามวิกาล",
                "ทำไมต้องลอยออกไปหากินเฉพาะกลางคืน?",
                "แสงวาบเหนือดงไม้ริมน้ำ",
                "night_path",
                ["ตกดึกจะถอดเฉพาะศีรษะและเครื่องใน", "ทิ้งร่างไร้วิญญาณไว้บนเรือนก่อนรุ่งสาง"],
                "ในเวลากลางวันเธอจะใช้ชีวิตเหมือนชาวบ้านทั่วไป แต่พอตกดึกหลังเที่ยงคืน ความหิวกระหายจะบังคับให้ศีรษะพร้อมหัวใจและไส้หลุดลอยออกจากร่าง ทิ้งตัวเปล่าไว้ในมุ้งจนกว่าจะใกล้สาง",
            ),
            (
                "taboo",
                "ข้อห้ามโบราณ",
                "ความลับของราวตากผ้าและหนามพุทรา",
                "ชายป่าและต้นโพธิ์เก่า",
                "shrine",
                ["เชื่อว่ากระสือจะเช็ดปากกับผ้าที่ตากค้างคืน", "ชาวบ้านจึงนิยมล้อมรั้วด้วยหนามพุทรา"],
                "และนี่คือเหตุผลของความเชื่อสองอย่างครับ หนึ่งคือชาวบ้านมักปลูกต้นหนามพุทราไว้ใต้ถุนเรือนเพื่อดักไม่ให้ลอยเข้ามา และสองคือห้ามตากผ้าค้างคืน เพราะเชื่อว่าผีกระสือจะมาเช็ดปากทิ้งรอยเลือดไว้บนผ้า",
            ),
            (
                "outro",
                "ความเชื่อชาวบ้าน",
                "บ้านใครยังจำคำเตือนนี้ได้บ้าง?",
                "ตัวละครถือตะเกียงยามค่ำ",
                "lantern",
                ["กดติดตามไว้ ฟังตำนานผีไทยตอนต่อไป"],
                "แม้ในยุคปัจจุบันจะมองว่าเป็นนิทานปรัมปราหรือแก๊สมีเทนในธรรมชาติ แต่ความเชื่อนี้ก็สะท้อนวิถีระวังภัยของคนสมัยก่อนครับ แล้วคุณล่ะครับ เคยได้ยินเรื่องเล่าผีกระสือจากที่บ้านแบบไหนบ้าง คอมเมนต์คุยกันได้เลย",
            ),
        ],
    )

    add_ep(
        title="ผีปอบคืออะไร? ที่มาความเชื่อเรื่อง 'ผิดครู' กับอาถรรพ์ว่านไฟ",
        category="ความเชื่ออีสาน",
        theme="ember",
        summary="เจาะลึกความเชื่อเรื่องผีปอบในภาคอีสานและภาคเหนือ เหตุใดจึงไม่ใช่วิญญาณเร่ร่อน แต่เกิดจากการผิดข้อห้ามวิชา",
        clues=[
            "เชื่อกันว่าต้นเหตุหลักเกิดจากผู้มีวิชาอาคมที่ 'ผิดครู'",
            "วิญญาณลึกลับที่เข้าสิงร่างคนและทำให้ผู้ถูกสิงมีพฤติกรรมเปลี่ยนไป",
            "วิธีไล่ตามตำนานโบราณที่ต้องใช้หมอธรรมและว่านไฟ",
        ],
        beats_data=[
            (
                "hook",
                "ความเชื่อโบราณ",
                "ผีปอบไม่ได้เกิดเอง... แต่เริ่มจากคำว่า 'ผิดครู'",
                "ศาลไม้เก่าใต้ต้นโพธิ์",
                "shrine",
                ["ความเชื่อเรื่องผีปอบต่างจากผีทั่วไป", "มักเริ่มต้นจากคนมีวิชาที่ละเมิดข้อห้าม"],
                "หลายคนเข้าใจว่าผีปอบคือวิญญาณคนตาย แต่ตามความเชื่อดั้งเดิมของชาวบ้าน ผีปอบมักมีจุดเริ่มต้นจากสิ่งที่เรียกว่า การผิดครู ครับ",
            ),
            (
                "origin",
                "จุดเริ่มต้น",
                "ทำไมผู้เรียนวิชาอาคมถึงกลายเป็นปอบ?",
                "เรือนไม้เก่าในเงามืด",
                "village",
                ["คนสมัยก่อนมักเรียนคาถารักษาโรคหรือเมตตามหานิยม", "หากละเมิดข้อห้ามของครู วิชาจะย้อนเข้าตัว"],
                "ในอดีตหมอยาหรือคนมีอาคมจะถือสัจจะและข้อห้ามของครูอย่างเคร่งครัด เช่น ห้ามกินของต้องห้ามหรือห้ามผิดศีล แต่เมื่อเผลอละเมิดหรือคุมจิตใจไม่อยู่ อาคมนั้นจะเสื่อมและกลายสภาพเป็นปอบเข้าสิงเจ้าของร่างเอง",
            ),
            (
                "belief",
                "อาการต้องสงสัย",
                "ความเชื่อเรื่องผีปอบสิงร่างคน",
                "เงามืดในทางเดินเรือนไทย",
                "mirror",
                ["เชื่อว่าผู้ถูกสิงจะหลบสายตาและหิวผิดปกติ", "มักออกเดินป้วนเปี้ยนใกล้เล้าสัตว์ตอนดึก"],
                "คนเฒ่าคนแก่เชื่อว่าปอบแบ่งเป็นหลายสาย ทั้งปอบเชื้อที่สืบทอดในตระกูล และปอบธรรมที่ลอยไปสิงคนอื่น ทำให้ผู้ถูกสิงมักมีดวงตาขุ่นมัว หลบแสง และมีกำลังมากกว่าปกติ",
            ),
            (
                "taboo",
                "พิธีไล่ปอบ",
                "ทำไมผีปอบในตำนานถึงกลัว 'ว่านไฟ'?",
                "ตะเกียงและคบเพลิงริมป่า",
                "night_path",
                ["ตามตำนาน หมอธรรมจะใช้ว่านไฟและข้าวสารเสก", "เพื่อขับสิ่งอัปมงคลออกจากร่างและหมู่บ้าน"],
                "เมื่อหมู่บ้านสงสัยว่ามีปอบ ชาวบ้านจึงต้องเชิญหมอธรรมมาทำพิธี โดยใช้ว่านไฟ ใบหนาด และสายสิญจน์ เพราะเชื่อว่าสมุนไพรที่มีกลิ่นฉุนและพลังอาคมจะช่วยขับไล่สิ่งสิงสู่ออกไปได้",
            ),
            (
                "outro",
                "ตำนานท้องถิ่น",
                "เรื่องเล่าที่สะท้อนกฎระเบียบชุมชนโบราณ",
                "แสงจันทร์เหนือหมู่บ้านริมน้ำ",
                "river",
                ["กดติดตามไว้ ฟังตำนานความเชื่อตอนต่อไป"],
                "นักมานุษยวิทยามองว่าความเชื่อเรื่องผีปอบคือภูมิปัญญาที่คุมศีลธรรมและข้อตกลงของคนในอดีตครับ แล้วในความเชื่อที่คุณเคยฟังมา มีเรื่องปอบสายไหนอีกบ้าง คอมเมนต์แชร์กันนะครับ",
            ),
        ],
    )

    add_ep(
        title="ทำไมโบราณห้ามเคาะจานข้าว? ที่มาความเชื่อเรื่อง 'เปรต' และวิญญาณหิวโหย",
        category="ข้อห้ามโบราณ",
        theme="spectral",
        summary="เบื้องหลังคำเตือนผู้ใหญ่ที่ไม่ให้เคาะจานชามเวลาทานข้าว ซึ่งเชื่อมโยงกับความเชื่อเรื่องเปรตและอานิสงส์บุญ",
        clues=[
            "เชื่อว่าเสียงเคาะจานเป็นเสียงเรียกวิญญาณอดอยากอย่างเปรตมาร่วมวง",
            "ลักษณะของเปรตในคัมภีร์โบราณที่ตัวสูงเท่าต้นตาลและปากเท่ารูเข็ม",
            "คำสอนเรื่องกิเลส ความโลภ และการไม่เคารพผู้มีพระคุณ",
        ],
        beats_data=[
            (
                "hook",
                "ข้อห้ามโบราณ",
                "เคยโดนผู้ใหญ่ดุเวลาเคาะชามข้าวไหมครับ?",
                "บ้านไม้โบราณยามค่ำ",
                "village",
                ["ผู้ใหญ่ห้ามเคาะจานชามเสียงดังตอนกินข้าว", "เพราะเชื่อว่าเป็นการเรียก 'เปรต' มารอส่วนบุญ"],
                "ตั้งแต่เด็กหลายคนคงเคยถูกผู้ใหญ่ดุห้ามเอาช้อนเคาะจานข้าวใช่ไหมครับ ความจริงแล้วข้อห้ามนี้ผูกอยู่กับความเชื่อเรื่องเปรตและวิญญาณเร่ร่อนครับ",
            ),
            (
                "origin",
                "ตำนานเปรต",
                "เปรตในความเชื่อไทยมีรูปร่างอย่างไร?",
                "เจดีย์วัดเก่าริมแม่น้ำยามโพล้เพล้",
                "river",
                ["ตัวสูงชะลูดเท่าต้นตาล ปากรูเข็ม มือเท่าใบลาน", "ร้องเสียงหวีดแหลมเพื่อขอส่วนบุญยามค่ำคืน"],
                "ในความเชื่อพุทธศาสนาและนิทานพื้นบ้าน เปรตคืออสุรกายที่ต้องชดใช้กรรมจากความโลภหรืออกตัญญู มีร่างกายสูงเท่าต้นตาล แต่ปากเล็กเท่ารูเข็ม จึงกินอาหารไม่ได้และหิวโหยตลอดเวลา",
            ),
            (
                "belief",
                "เสียงเรียกวิญญาณ",
                "ทำไมเสียงเคาะชามถึงเชื่อว่าเรียกผี?",
                "เงาต้นโพธิ์และศาลวัดเก่า",
                "shrine",
                ["คนโบราณเปรียบเทียบเสียงเคาะภาชนะตอนกลางคืน", "เหมือนสัญญาณเรียกเปรตที่เร่ร่อนอยู่หน้าวัดมารอเศษอาหาร"],
                "คนสมัยก่อนเชื่อว่าวิญญาณเปรตมักวนเวียนอยู่ตามวัดและชายคาบ้าน พอได้ยินเสียงเคาะจานชามกระทบกัน ก็จะเข้าใจว่ามีคนเรียกให้มากิน หรือมาขอส่วนบุญถึงโต๊ะข้าว",
            ),
            (
                "taboo",
                "กุศโลบาย",
                "มารยาทบนโต๊ะอาหารและความเชื่อเรื่องบุญ",
                "แสงตะเกียงในเรือนไม้",
                "lantern",
                ["สอนให้รู้จักสำรวม กินอาหารอย่างรู้คุณค่า", "และรู้จักอุทิศส่วนกุศลให้ผู้ล่วงลับ"],
                "นอกจากความเชื่อเรื่องลี้ลับแล้ว นี่ยังเป็นกุศโลบายของคนโบราณที่สอนลูกหลานให้กินข้าวอย่างสำรวม ไม่ส่งเสียงดัง และสอนให้รู้จักทำบุญกรวดน้ำอุทิศส่วนกุศลครับ",
            ),
            (
                "outro",
                "ความเชื่อไทย",
                "บ้านคุณมีข้อห้ามตอนกินข้าวแบบไหนอีกบ้าง?",
                "ทิวไม้ริมน้ำยามสนธยา",
                "river",
                ["กดติดตามไว้ ฟังตำนานความเชื่อตอนต่อไป"],
                "ใครเคยถูกผู้ใหญ่เตือนเรื่องห้ามเคาะจานข้าวหรือข้อห้ามแปลกๆ บนโต๊ะอาหาร คอมเมนต์เล่าให้อ่านหน่อยนะครับ แล้วกดติดตามช่องไว้ฟังเรื่องลี้ลับตอนหน้าครับ",
            ),
        ],
    )

    add_ep(
        title="นางตานีคือใคร? เหตุผลที่โบราณห้ามปลูกกล้วยตานีชิดตัวบ้าน",
        category="ตำนานผีไทย",
        theme="spectral",
        summary="ตำนานรุกขเทวดาและพรายไม้ในต้นกล้วยตานี ที่มาของผ้าแพรสามสีและข้อห้ามการปลูกใกล้หน้าต่างห้องนอน",
        clues=[
            "ความเชื่อเรื่องวิญญาณหญิงสาวงดงามที่สิงสถิตในกอกล้วยตานีออกปลี",
            "เหตุผลที่คนโบราณห้ามปลูกชิดเรือนและห้ามตัดต้นกล้วยที่ออกปลีกลางคืน",
            "มุมมองภูมิปัญญาเรื่องแสงจันทร์ เงาใบกล้วย และความชื้นใกล้บ้าน",
        ],
        beats_data=[
            (
                "hook",
                "ตำนานผีไทย",
                "ทำไมโบราณถึงห้ามปลูกกล้วยตานีชิดตัวบ้าน?",
                "กอกล้วยข้างเรือนไทยริมน้ำ",
                "village",
                ["ต้นกล้วยตานีมีประโยชน์แทบทุกส่วน", "แต่คนโบราณกลับห้ามปลูกชิดหน้าต่างเรือน"],
                "ทั้งที่ใบตองกล้วยตานีเหนียวสวยและใช้ห่อขนมได้ดีที่สุด แต่ทำไมคนไทยโบราณถึงห้ามปลูกต้นกล้วยตานีไว้ชิดตัวบ้าน ลองฟังตำนานนางตานีดูครับ",
            ),
            (
                "origin",
                "พรายตานี",
                "นางตานีในความเชื่อพื้นบ้านคือใคร?",
                "ทางเดินป่าไผ่และดงกล้วยใต้แสงจันทร์",
                "night_path",
                ["เชื่อว่าเป็นนางไม้สวมสไบสีเขียวตองอ่อน", "จะปรากฏกายเฉพาะในคืนเดือนหงายที่กล้วยออกปลี"],
                "ตามตำนานพื้นบ้าน นางตานีคือนางไม้หรือรุกขเทวดาหญิงในชุดสไบสีเขียวตองอ่อนที่สถิตอยู่ในต้นกล้วยตานี ว่ากันว่าจะปรากฏตัวเฉพาะคืนพระจันทร์เต็มดวงเมื่อต้นกล้วยเริ่มแทงปลีออกมา",
            ),
            (
                "belief",
                "ความเชื่อเรื่องเคราะห์",
                "ความเชื่อเรื่องเสน่ห์และลางร้ายในเรือน",
                "เรือนไม้ไทยเงียบสงบยามดึก",
                "mirror",
                ["เชื่อว่าไม่ควรปล่อยให้เงาใบกล้วยพาดหลังคา", "และเมื่อตัดใบตองห้ามตัดทิ้งทั้งต้นโดยไม่ขอขมา"],
                "ชาวบ้านจึงเชื่อว่าหากปลูกใกล้หน้าต่างหรือปล่อยให้ใบกล้วยพาดหลังคาบ้าน จะทำให้คนในเรือนเจ็บป่วย หรือพาวิญญาณเข้ามาวนเวียน จึงมักผูกผ้าสามสีและขอขมาก่อนตัดใบทุกครั้ง",
            ),
            (
                "taboo",
                "ความจริงแฝง",
                "ภูมิปัญญาที่ซ่อนอยู่ในตำนานนางไม้",
                "วัดเก่าและต้นไม้ใหญ่ริมน้ำ",
                "shrine",
                ["ต้นกล้วยอุ้มน้ำและเรียกยุงกับสัตว์มีพิษ", "เงาใบกล้วยส่ายยามลมพัดชวนให้ตกใจกลางดึก"],
                "นอกจากความเชื่อเรื่องนางไม้แล้ว ในทางวิทยาศาสตร์ต้นกล้วยยังสะสมน้ำทำให้เกิดยุงและงูเงี้ยว รวมถึงเวลาลมพัดตอนดึก เงาใบตองยาวๆ จะดูคล้ายคนยืนโบกมือจนชวนให้คนในบ้านผวาได้ง่ายครับ",
            ),
            (
                "outro",
                "ตำนานพื้นบ้าน",
                "เคยเห็นต้นกล้วยผูกผ้าสามสีแถวบ้านไหมครับ?",
                "ตัวละครถือตะเกียงยามค่ำ",
                "lantern",
                ["กดติดตามไว้ ฟังตำนานผีไทยตอนต่อไป"],
                "ตำนานนางตานีจึงเป็นทั้งเรื่องเล่าชวนขนลุกและวิธีอนุรักษ์ต้นไม้ของคนรุ่นก่อนครับ ใครเคยได้ยินเรื่องเล่าของนางตานีจากผู้ใหญ่ คอมเมนต์เล่าสู่กันฟังได้นะครับ",
            ),
        ],
    )

    add_ep(
        title="ผีกองกอยคืออะไร? ตำนานรอยเท้ากลับหลังที่นายพรานป่าเตือนต่อกัน",
        category="ตำนานผีป่า",
        theme="ember",
        summary="เรื่องเล่าลี้ลับจากดงดิบไทย เกี่ยวกับผีป่าขาเดียว เสียงร้อง กองกอย และเหตุใดนายพรานจึงสอนวิธีผูกเชือกรองเท้าตอนค้างป่า",
        clues=[
            "เชื่อกันว่าเป็นผีป่าตัวเล็ก ร้องเสียง กองกอยๆ ตอนกลางคืน",
            "ตำนานรอยเท้าที่ปลายนิ้วชี้กลับไปด้านหลังเพื่อหลอกคนหลงทาง",
            "ข้อห้ามของพรานป่าเวลาพักแรม ห้ามขานรับเสียงเรียกกลางดึก",
        ],
        beats_data=[
            (
                "hook",
                "ตำนานผีป่า",
                "ถ้ารอยเท้าในป่าชี้กลับหลัง... พรานโบราณบอกว่านั่นคือตัวอะไร?",
                "ทางเปลี่ยวป่าไผ่กลางหมอกดึก",
                "night_path",
                ["นายพรานรุ่นเก่าต่างเล่าตรงกัน", "ถึงผีป่าตัวเล็กที่มีวิธีล่าเหยื่อสุดแปลก"],
                "ถ้าเดินเข้าป่าลึกแล้วเห็นรอยเท้าเล็กๆ ที่ปลายเท้าชี้กลับหลัง สวนทางกับรอยเดินจริง นายพรานโบราณเชื่อว่านั่นคือร่องรอยของผีกองกอยครับ",
            ),
            (
                "origin",
                "ลักษณะในตำนาน",
                "ผีกองกอยในเรื่องเล่าชาวบ้านเป็นอย่างไร?",
                "ศาลเก่าและรากไทรใหญ่กลางป่า",
                "shrine",
                ["รูปร่างคล้ายคนป่าตัวเล็ก เดินด้วยขาข้างเดียว", "ออกหากินกลางดึกพร้อมเสียงร้อง 'กองกอย กองกอย'"],
                "ตามตำนานบอกเล่าของชาวป่า ผีกองกอยมีรูปร่างผอมเล็ก คล้ายคนป่าหรือวานร แต่เดินกระโดดด้วยขาข้างเดียว ริมฝีปากแหลมยื่น และมักส่งเสียงร้อง กองกอย กองกอย ก้องไปทั่วหุบเขา",
            ),
            (
                "belief",
                "คำเตือนพรานป่า",
                "อันตรายตอนนอนค้างแรมกลางป่าลึก",
                "แสงไฟสลัวท่ามกลางป่ามืด",
                "lantern",
                ["เชื่อว่ามันชอบแอบดูดเลือดตรงหัวแม่เท้าคนที่หลับสนิท", "จึงต้องนอนซ่อนเท้าไว้ข้างกองไฟเสมอ"],
                "เรื่องเล่าที่น่าขนลุกที่สุดคือ พรานป่าเชื่อว่าผีกองกอยชอบย่องเข้ามาตอนคนหลับสนิท แล้วดูดกินเลือดจากหัวแม่เท้า ทำให้ผู้เคราะห์ร้ายอ่อนแรงและหลงป่าจนหาทางออกไม่ได้",
            ),
            (
                "taboo",
                "วิธีป้องกันโบราณ",
                "ทำไมพรานถึงผูกเชือกหรือใส่รองเท้ากลับด้านก่อนนอน?",
                "ถนนและทางเดินป่าใต้แสงจันทร์",
                "river",
                ["เชื่อกันว่าหากหันหัวรองเท้าสลับข้างหรือผูกไขว้", "ผีป่าจะสับสนทิศทางและไม่กล้าเข้าใกล้กองไฟ"],
                "พรานโบราณจึงสอนกันว่าก่อนนอนกลางป่า ต้องก่อกองไฟไว้ให้สว่าง สวมกางเกงหรือวางรองเท้าสลับด้าน และที่สำคัญคือห้ามขานรับเด็ดขาดหากได้ยินเสียงร้องเรียกชื่อจากในเงามืด",
            ),
            (
                "outro",
                "เรื่องเล่าลี้ลับ",
                "เคยฟังตำนานผีป่าเรื่องไหนน่ากลัวที่สุด?",
                "เรือนไม้ชายป่าท่ามกลางหมอก",
                "village",
                ["กดติดตามไว้ ฟังตำนานผีไทยตอนต่อไป"],
                "นักสำรวจยุคใหม่สันนิษฐานว่าอาจมาจากนกกลางคืนหรือค่างแว่นในป่าลึก แต่ก็ยังเป็นตำนานสุดคลาสสิกของสายเดินป่าครับ ใครชอบฟังตำนานลี้ลับไทย กดติดตามไว้ได้เลยครับ",
            ),
        ],
    )

    add_ep(
        title="ทำไมโบราณห้ามหวีผมหน้ากระจกตอนกลางคืน? ความเชื่อเรื่องขวัญและเงาสะท้อน",
        category="ความเชื่อโบราณ",
        theme="crimson",
        summary="ที่มาข้อห้ามยอดฮิตของคนเฒ่าคนแก่ เรื่องการหวีผม ส่องกระจก และตัดเล็บหลังพระอาทิตย์ตกดิน",
        clues=[
            "ความเชื่อโบราณว่ากระจกเป็นประตูเชื่อมระหว่างโลกคนเป็นกับวิญญาณ",
            "การส่องกระจกในแสงเทียนทำให้เห็นเงาหลอนจน 'ขวัญเสีย'",
            "คำสอนเรื่องผมที่ร่วงอาจพาสิ่งอัปมงคลหรือทำให้ไม่เห็นอันตรายในเงามืด",
        ],
        beats_data=[
            (
                "hook",
                "ความเชื่อโบราณ",
                "ทำไมผู้ใหญ่ถึงห้ามส่องกระจกหวีผมตอนกลางคืน?",
                "กระจกไม้โบราณในแสงเทียน",
                "mirror",
                ["ข้อห้ามที่หลายบ้านยังเตือนกันจนถึงวันนี้", "เชื่อว่าอาจเห็นสิ่งที่ไม่ควรเห็นในเงากระจก"],
                "เคยสงสัยไหมครับว่าทำไมคนเฒ่าคนแก่ถึงชอบเตือนว่า หลังพระอาทิตย์ตกดินแล้ว ห้ามส่องกระจกหรือหวีผมเด็ดขาด ความเชื่อนี้มีที่มาลึกซึ้งกว่าที่คิดครับ",
            ),
            (
                "origin",
                "ความเชื่อเรื่องกระจก",
                "กระจกในมุมมองความเชื่อโบราณ",
                "เรือนไทยเก่าแสงสลัว",
                "village",
                ["หลายวัฒนธรรมเชื่อว่ากระจกดูดซับพลังและเงาจิต", "หากส่องตอนมืด วิญญาณอาจแทรกซ้อนมาในเงาสะท้อน"],
                "ในอดีตทั้งไทย จีน และญี่ปุ่น ต่างเชื่อคล้ายกันว่ากระจกไม่ใช่แค่แผ่นแก้ว แต่เป็นสิ่งสะท้อนจิตวิญญาณ หากส่องในเวลามืดมิดที่มีพลังหยินสูง อาจเผลอสบตากับวิญญาณที่ซ้อนอยู่ในเงาได้",
            ),
            (
                "belief",
                "อาการขวัญหาย",
                "เหตุผลที่ผูกกับคำว่า 'ขวัญหนีดีฝ่อ'",
                "แสงไฟกะพริบในห้องมืด",
                "lantern",
                ["ยุคก่อนยังไม่มีไฟฟ้า ใช้เพียงตะเกียงน้ำมัน", "แสงเงาวูบวาบบนกระจกทำให้หน้าตัวเองดูบิดเบี้ยวหลอน"],
                "และอีกเหตุผลที่สมจริงมากก็คือ สมัยก่อนบ้านเรือนยังไม่มีไฟฟ้า มีแค่แสงตะเกียงวูบวาบ เวลาส่องกระจกในความมืด เงาตกกระทบจะทำให้ใบหน้าดูผิดรูปจนคนส่องตกใจ 'ขวัญเสีย' หรือจับไข้หัวโกร๋นได้ง่าย",
            ),
            (
                "taboo",
                "ข้อห้ามคู่กัน",
                "รวมถึงห้ามตัดเล็บและห้ามผิวปากตอนดึก",
                "ศาลเก่าใต้แสงจันทร์",
                "shrine",
                ["โบราณห้ามตัดเล็บเพราะกลัวพลาดบาดเนื้อในความมืด", "และห้ามผิวปากเพราะเชื่อว่าเสียงลมคล้ายเสียงเรียกผี"],
                "นอกจากหวีผมหน้ากระจกแล้ว คนโบราณยังห้ามตัดเล็บตอนกลางคืนเพราะแสงน้อยอาจพลาดตัดเข้าเนื้อจนติดเชื้อ รวมถึงห้ามผิวปากตอนดึกเพราะเสียงโหยหวนจะทำให้คนในบ้านตื่นกลัวครับ",
            ),
            (
                "outro",
                "ตำนาน & กุศโลบาย",
                "ข้อห้ามโบราณที่บ้านคุณยังถืออยู่มีอะไรบ้าง?",
                "วิววัดริมน้ำยามสนธยา",
                "river",
                ["กดติดตามไว้ ฟังเรื่องเล่าความเชื่อตอนต่อไป"],
                "ทุกข้อห้ามของคนโบราณมักมีทั้งเรื่องลี้ลับและเหตุผลดูแลความปลอดภัยซ่อนอยู่เสมอครับ บ้านใครยังถือข้อห้ามไหนอยู่ คอมเมนต์มาคุยกันได้นะครับ",
            ),
        ],
    )

    return episodes


def _parse_ai_story_json(raw_text: str, topic_prompt: str) -> GhostStory | None:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.DOTALL).strip()
    match = re.search(r"\{.*\}", cleaned, re.DOTALL)
    if match:
        cleaned = match.group(0)
    data = json.loads(cleaned)
    beats = [
        GhostBeat(
            beat_id=str(b.get("beat_id", f"b{idx}")),
            badge=str(b.get("badge", "ตำนานผีไทย")),
            headline=str(b.get("headline", data.get("title", topic_prompt)))[:65],
            visual_cue=str(b.get("visual_cue", "")),
            icon_name=str(b.get("icon_name", "village")),
            highlight_lines=[str(x) for x in b.get("highlight_lines", [])[:2]],
            spoken_script=str(b.get("spoken_script", "")),
            visual_prompt=str(b.get("visual_prompt", "")),
        )
        for idx, b in enumerate(data.get("beats", [])[:10])
    ]
    if len(beats) < 5 or not all(b.spoken_script.strip() for b in beats):
        return None
    title = str(data.get("title", topic_prompt)).strip()
    category = str(data.get("category", "ตำนานผีไทย")).strip()
    summary = str(data.get("summary", title)).strip()
    clues = [str(c) for c in data.get("clues", [])[:3]]
    tags = infer_ghost_seo_hashtags(title, category)
    return GhostStory(
        title=title,
        category=category,
        theme=str(data.get("theme", "crimson")) if data.get("theme") in {"crimson", "spectral", "ember"} else "crimson",
        summary=summary,
        caption=build_ghost_caption(title, beats[0].spoken_script, summary, clues or [summary], tags),
        hashtags=tags,
        beats=beats,
    )


def _story_system_prompt() -> str:
    return (
        "คุณคือนักเล่าตำนานผีไทย ความเชื่อโบราณ และที่มาข้อห้ามพื้นบ้าน สไตล์ช่องเล่าเรื่องยาว (เช่น DODI ดูดิ) "
        "สร้างบทเล่าเรื่องความยาวประมาณ 2.2 - 2.7 นาที แบ่งเป็น 8 ฉากต่อเนื่อง: "
        "(hook, origin, story_setup, escalation, ritual_prep, climax, meaning, outro) "
        "ตั้งชื่อตัวละครชาวบ้านไทยที่มีชื่อจริง (เช่น คำแก้ว, ลุงมั่น, พ่อหนาน) และเล่าให้ต่อเนื่องเป็นเรื่องเดียวกัน "
        "ในแต่ละฉาก spoken_script ต้องยาว 2-3 ประโยคเต็ม (ประมาณ 45-65 คำต่อฉาก รวม 8 ฉากให้เล่าได้ 2 - 2.5 นาที) "
        "hook ต้องเปิดด้วยคำถามหรือความเชื่อที่คนสงสัยทันที ห้ามทักทาย "
        "icon_name เลือกจาก: krasue, village, night_path, shrine, lantern, river, mirror "
        "visual_prompt ต้องเป็นภาษาอังกฤษบรรยายฉากการ์ตูนไทยพื้นบ้าน 2D แบบละเอียดทุกฉาก (ห้ามอนิเมะญี่ปุ่นหรือบ้านจีน "
        "ต้องระบุหน้าตาผิวสีแทน เสื้อผ้าไทย เช่น ผ้าถุง เสื้อม่อฮ่อม เสื้อคอกระเช้า และเรือนไม้ไทย/วัดไทยให้สอดคล้องกับคำพูดของฉากนั้นเป๊ะ) "
        "ตอบเป็น JSON เท่านั้น: "
        '{"title":"...","category":"ตำนานผีไทย|ความเชื่อโบราณ|ความเชื่อล้านนา|ตำนานพื้นบ้าน",'
        '"theme":"crimson|spectral|ember","summary":"...","clues":["...","...","..."],'
        '"beats":[{"beat_id":"hook","badge":"...","headline":"...","visual_cue":"...",'
        '"visual_prompt":"Authentic rural Thai village woman wearing cotton pha thung sarong looking nervously outside wooden stilt house window at golden sunset",'
        '"icon_name":"village","highlight_lines":["...","..."],"spoken_script":"..."}]}'
    )


def _extract_cf_llm_text(payload: dict[str, Any]) -> str:
    res = payload.get("result") or {}
    if isinstance(res, dict):
        if res.get("response"):
            return str(res["response"])
        choices = res.get("choices") or []
        if choices and isinstance(choices[0], dict):
            return str((choices[0].get("message") or {}).get("content", ""))
    return ""


def _generate_cf_ghost_story(topic_prompt: str) -> GhostStory | None:
    """Free Cloudflare Workers AI text fallback (~50 Neurons/story) when Gemini billing is disabled."""
    import os

    acc = os.environ.get("CF_ACCOUNT_ID", "").strip()
    tok = os.environ.get("CF_API_TOKEN", "").strip()
    if not (acc and tok):
        return None
    system = _story_system_prompt()
    for model in ("@cf/meta/llama-3.3-70b-instruct-fp8-fast", "@cf/meta/llama-3.1-8b-instruct"):
        try:
            url = f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/run/{model}"
            r = requests.post(
                url,
                headers={"Authorization": f"Bearer {tok}"},
                json={
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": f"หัวข้อและแนว SEO: {topic_prompt}"},
                    ],
                    "max_tokens": 2200,
                    "temperature": 0.8,
                },
                timeout=45,
            )
            if not r.ok:
                logger.warning("Cloudflare LLM %s HTTP %s", model, r.status_code)
                continue
            raw_text = _extract_cf_llm_text(r.json())
            parsed = _parse_ai_story_json(raw_text, topic_prompt)
            if parsed:
                return parsed
        except Exception as exc:
            logger.warning("Cloudflare LLM %s fallback: %s", model, exc)
    return None


def _generate_gemini_ghost_story(topic_prompt: str, api_key: str) -> GhostStory | None:
    """Optionally asks Gemini (or free Cloudflare LLM) to draft an 8-scene Thai folklore story."""
    if api_key:
        system = _story_system_prompt()
        try:
            resp = requests.post(
                f"{GEMINI_GENERATE_URL}?key={api_key}",
                json={
                    "contents": [{"parts": [{"text": f"{system}\n\nหัวข้อและแนว SEO: {topic_prompt}"}]}],
                    "generationConfig": {"responseMimeType": "application/json", "temperature": 0.85},
                },
                timeout=35,
            )
            if resp.ok:
                raw_text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
                parsed = _parse_ai_story_json(raw_text, topic_prompt)
                if parsed:
                    return parsed
            else:
                logger.warning("Gemini folklore generation HTTP %s; trying Cloudflare LLM / curated library", resp.status_code)
        except Exception as exc:
            logger.warning("Gemini folklore generation fallback: %s", exc)
    return _generate_cf_ghost_story(topic_prompt)


def select_ghost_story(
    topic_prompt: str | None = None,
    api_key: str = "",
    use_seo: bool = True,
) -> GhostStory:
    """Runs SEO trend lookup (when topic_prompt is blank) then generates or picks a deep folklore story."""
    episodes = _curated_episodes()
    now = get_bangkok_now()
    day_index = now.timetuple().tm_yday

    effective_topic = (topic_prompt or "").strip()
    seo_keyword = ""
    if not effective_topic and use_seo:
        try:
            from engine.ghost_seo_researcher import pick_seo_ghost_topic

            seo_pick = pick_seo_ghost_topic(gemini_key=api_key, day_index=day_index)
            effective_topic = str(seo_pick.get("topic", "")).strip()
            seo_keyword = str(seo_pick.get("matched_keyword", "")).strip()
            logger.info("SEO topic selected [%s]: %s", seo_pick.get("source", "seo"), effective_topic)
        except Exception as exc:
            logger.warning("SEO lookup failed (%s); falling back to curated rotation.", exc)

    if effective_topic:
        dynamic = _generate_gemini_ghost_story(effective_topic, api_key=api_key)
        if dynamic:
            return dynamic

        tokens = re.findall(r"[\u0E00-\u0E7FA-Za-z0-9]{2,}", f"{seo_keyword} {effective_topic}")
        best_ep = max(
            episodes,
            key=lambda ep: sum(1 for w in tokens if w in ep.title or w in ep.summary),
        )
        if any(w in best_ep.title or w in best_ep.summary for w in tokens):
            return best_ep

    return episodes[day_index % len(episodes)]
