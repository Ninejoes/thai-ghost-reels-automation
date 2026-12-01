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
    "gemini-2.5-flash:generateContent"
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


def _generate_gemini_ghost_story(topic_prompt: str, api_key: str) -> GhostStory | None:
    """Optionally asks Gemini to draft a DODI-style Thai folklore/ghost belief story."""
    if not api_key:
        return None
    system = (
        "คุณคือนักเล่าตำนานผีไทย ความเชื่อโบราณ และที่มาข้อห้ามพื้นบ้าน สไตล์ช่องเล่าตำนาน (เช่น DODI ดูดิ) "
        "สร้างบทเล่าเรื่องความยาว ~55-70 วินาที แบ่ง 5 ช่วง (hook, origin, belief, taboo, outro) "
        "hook ต้องเปิดด้วยคำถามหรือความเชื่อที่คนสงสัยทันที ห้ามทักทาย "
        "icon_name เลือกจาก: krasue, village, night_path, shrine, lantern, river, mirror "
        "ตอบเป็น JSON เท่านั้น (ใส่ visual_prompt เป็นภาษาอังกฤษบรรยายฉากตัวละครที่กำลังทำกิริยานั้นชัดเจนทุกช่วง): "
        '{"title":"...","category":"ตำนานผีไทย|ความเชื่อโบราณ|ตำนานพื้นบ้าน",'
        '"theme":"crimson|spectral|ember","summary":"...","clues":["...","...","..."],'
        '"beats":[{"beat_id":"hook","badge":"...","headline":"...","visual_cue":"...",'
        '"visual_prompt":"Young Thai village woman hanging clothes outside wooden stilt house at golden sunset, worried look",'
        '"icon_name":"village","highlight_lines":["...","..."],"spoken_script":"..."}]}'
    )
    try:
        resp = requests.post(
            f"{GEMINI_GENERATE_URL}?key={api_key}",
            json={
                "contents": [{"parts": [{"text": f"{system}\n\nหัวข้อ: {topic_prompt}"}]}],
                "generationConfig": {"responseMimeType": "application/json", "temperature": 0.85},
            },
            timeout=25,
        )
        if not resp.ok:
            logger.warning("Gemini folklore generation HTTP %s; using curated library", resp.status_code)
            return None
        raw_text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
        data = json.loads(raw_text)
        beats = [
            GhostBeat(
                beat_id=str(b.get("beat_id", f"b{idx}")),
                badge=str(b.get("badge", "ตำนานผีไทย")),
                headline=str(b.get("headline", data["title"]))[:65],
                visual_cue=str(b.get("visual_cue", "")),
                icon_name=str(b.get("icon_name", "village")),
                highlight_lines=[str(x) for x in b.get("highlight_lines", [])[:2]],
                spoken_script=str(b.get("spoken_script", "")),
                visual_prompt=str(b.get("visual_prompt", "")),
            )
            for idx, b in enumerate(data.get("beats", [])[:5])
        ]
        if len(beats) < 3:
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
    except Exception as exc:
        logger.warning("Gemini folklore generation fallback: %s", exc)
        return None


def select_ghost_story(topic_prompt: str | None = None, api_key: str = "") -> GhostStory:
    """Returns a dynamic Gemini folklore episode or non-repeating curated Thai ghost lore."""
    if topic_prompt:
        dynamic = _generate_gemini_ghost_story(topic_prompt, api_key=api_key)
        if dynamic:
            return dynamic

    episodes = _curated_episodes()
    if topic_prompt and not api_key:
        tokens = re.findall(r"[\u0E00-\u0E7FA-Za-z0-9]{2,}", topic_prompt)
        best_ep = max(
            episodes,
            key=lambda ep: sum(1 for w in tokens if w in ep.title or w in ep.summary),
        )
        if any(w in best_ep.title or w in best_ep.summary for w in tokens):
            return best_ep

    now = get_bangkok_now()
    slot_idx = 0 if now.hour < 21 else (1 if now.hour == 21 or (now.hour == 22 and now.minute < 30) else 2)
    idx = (now.timetuple().tm_yday * 3 + slot_idx) % len(episodes)
    return episodes[idx]
