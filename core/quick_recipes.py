# ─────────────────────────────────────────────────────────────────────
# 🍳 Quick Recipes — สูตรสำเร็จคลิกเดียวจบ
# สูตร built-in + โหลด custom จาก JSON (เพิ่มทีหลังได้)
# ─────────────────────────────────────────────────────────────────────
from __future__ import annotations
import json
import logging
from pathlib import Path

_log = logging.getLogger(__name__)

# ── Paths ─────────────────────────────────────────────────────────────
_ROOT = Path(__file__).parents[1]
_CUSTOM_JSON = _ROOT / "data" / "system" / "quick_recipes_custom.json"

# ── Built-in Presets ──────────────────────────────────────────────────
# format per preset:
#   id       : unique string
#   cat      : category label (used as tab header)
#   gender   : "female" | "male" | "futa" | "couple" | "group" | "any"
#   rating   : "sfw" | "ecchi" | "nsfw"
#   mode     : "solo" | "couple" | "group" | "any"
#   emoji    : display emoji
#   label    : short Thai label
#   desc     : Thai description
#   chars    : list of {gender, tags[]}  (ถ้า num_chars > len(chars) → repeat last)
#   custom   : True = สูตรที่ user เพิ่มเอง (ใช้ใน UI badge)
# ─────────────────────────────────────────────────────────────────────
BUILTIN_PRESETS: list[dict] = [

    # ════════════════════════════════════════════════════════════════
    # 👩 หญิง — SFW
    # ════════════════════════════════════════════════════════════════
    {"id":"f_cute", "preview_img":"data/assets/previews/builtin/f_cute.jpeg",      "cat":"👩 หญิง", "gender":"female","rating":"nsfw",  "mode":"any",
     "emoji":"🌸", "label":"สาวน่ารักนู้ด",    "desc":"หน้าใส · นมตั้ง · ยิ้มยั่วยวน",
     "chars":[{"gender":"female","tags":["cute face","bright eyes","slim","sweet smile","youthful","nude","perky breasts","blush"]}],
     "scene_tags":["explicit","uncensored","presenting"]},

    {"id":"f_elegant", "preview_img":"data/assets/previews/builtin/f_elegant.jpeg",   "cat":"👩 หญิง", "gender":"female","rating":"nsfw",  "mode":"any",
     "emoji":"👸", "label":"สาวหรูนู้ด",        "desc":"สง่า · นมใหญ่ · เปลือยสง่างาม",
     "chars":[{"gender":"female","tags":["beautiful face","elegant","long hair","graceful","large breasts","nude","sophisticated","seductive expression"]}],
     "scene_tags":["explicit","uncensored"]},

    {"id":"f_athletic", "preview_img":"data/assets/previews/builtin/f_athletic.jpeg",  "cat":"👩 หญิง", "gender":"female","rating":"nsfw",  "mode":"any",
     "emoji":"💪", "label":"สาวฟิตเปลือย",      "desc":"กล้ามสวย · สัดส่วนดี · ผ้าหล่น",
     "chars":[{"gender":"female","tags":["athletic body","toned","fit","beautiful face","nude","six pack","glistening skin","sweating"]}],
     "scene_tags":["explicit","uncensored"]},

    {"id":"f_gothic", "preview_img":"data/assets/previews/builtin/f_gothic.jpeg",    "cat":"👩 หญิง", "gender":"female","rating":"nsfw",  "mode":"any",
     "emoji":"🖤", "label":"สาวโกธิคนู้ด",      "desc":"มืด · ผิวขาว · ลึกลับเปลือย",
     "chars":[{"gender":"female","tags":["gothic","pale skin","black hair","beautiful face","dark makeup","nude","large breasts","collar"]}],
     "scene_tags":["explicit","uncensored"]},

    {"id":"f_idol", "preview_img":"data/assets/previews/builtin/f_idol.jpeg",      "cat":"👩 หญิง", "gender":"female","rating":"nsfw",  "mode":"any",
     "emoji":"⭐", "label":"ไอดอลลับๆ",          "desc":"หน้าไอดอล · ซ่อนเร้น · หลุดชุด",
     "chars":[{"gender":"female","tags":["cute face","idol","kpop style","large breasts","nude","blush","shy expression","nipples"]}],
     "scene_tags":["explicit","uncensored"]},

    # ════════════════════════════════════════════════════════════════
    # 👩 หญิง — NSFW hot
    # ════════════════════════════════════════════════════════════════
    {"id":"f_sexy", "preview_img":"data/assets/previews/builtin/f_sexy.jpeg",      "cat":"👩 หญิง", "gender":"female","rating":"nsfw",  "mode":"any",
     "emoji":"💋", "label":"สาวเซ็กเต็มขั้น",   "desc":"นมใหญ่ · เปลือย · ชวนมาก",
     "chars":[{"gender":"female","tags":["beautiful face","huge breasts","curvy","wide hips","nude","seductive expression","aroused","pussy"]}],
     "scene_tags":["explicit","uncensored","presenting"]},

    {"id":"f_bikini", "preview_img":"data/assets/previews/builtin/f_bikini.jpeg",    "cat":"👩 หญิง", "gender":"female","rating":"nsfw",  "mode":"any",
     "emoji":"👙", "label":"บิกินี่ถลก",          "desc":"ชายหาด · บิกินี่เล็ก · แทนสกิน",
     "chars":[{"gender":"female","tags":["beautiful face","micro bikini","large breasts","tan skin","beach","cameltoe","navel","thighs"]}],
     "scene_tags":["explicit","uncensored"]},

    {"id":"f_lingerie", "preview_img":"data/assets/previews/builtin/f_lingerie.jpeg",  "cat":"👩 หญิง", "gender":"female","rating":"nsfw",  "mode":"any",
     "emoji":"🩱", "label":"ชุดชั้นในเซ็กซ์",    "desc":"ลูกไม้ · เปิดหน้าอก · ยั่ว",
     "chars":[{"gender":"female","tags":["beautiful face","see-through lingerie","huge breasts","lace","bedroom","nipples visible","aroused"]}],
     "scene_tags":["explicit","uncensored"]},

    {"id":"f_maid", "preview_img":"data/assets/previews/builtin/f_maid.jpeg",      "cat":"👩 หญิง", "gender":"female","rating":"nsfw",  "mode":"any",
     "emoji":"🧹", "label":"แม่บ้านแอบเปลือย",   "desc":"ชุดแม่บ้าน · กระโปรงสั้น · ไม่ใส่ใน",
     "chars":[{"gender":"female","tags":["beautiful face","maid outfit","huge breasts","short skirt","no panties","thighhighs","blush","pussy"]}],
     "scene_tags":["explicit","uncensored","upskirt"]},

    # ════════════════════════════════════════════════════════════════
    # 👩 หญิง — NSFW 18+ สุดๆ
    # ════════════════════════════════════════════════════════════════
    {"id":"f_hot", "preview_img":"data/assets/previews/builtin/f_hot.jpeg",       "cat":"👩 หญิง", "gender":"female","rating":"nsfw",  "mode":"any",
     "emoji":"🔥", "label":"สาวร้อนเต็มๆ",       "desc":"นมใหญ่มาก · ก้นใหญ่ · เปิดหมด",
     "chars":[{"gender":"female","tags":["beautiful face","huge breasts","wide hips","thick thighs","nude","pussy","aroused","moaning","blush"]}],
     "scene_tags":["explicit","uncensored","spread legs","pussy juice"]},

    {"id":"f_milf", "preview_img":"data/assets/previews/builtin/f_milf.jpeg",      "cat":"👩 หญิง", "gender":"female","rating":"nsfw",  "mode":"any",
     "emoji":"🍷", "label":"MILF เต็มขั้น",      "desc":"สาวผู้ใหญ่ · นมใหญ่ · ชวนปอง",
     "chars":[{"gender":"female","tags":["mature woman","beautiful face","huge breasts","curvy","milf","nude","seductive","pussy","aroused"]}],
     "scene_tags":["explicit","uncensored","spread legs"]},

    {"id":"f_bdsm", "preview_img":"data/assets/previews/builtin/f_bdsm.jpeg",      "cat":"👩 หญิง", "gender":"female","rating":"nsfw",  "mode":"any",
     "emoji":"⛓️", "label":"มัดรัดอย่างดี",       "desc":"มัด · ปลอกคอ · ยอมจำนนเต็มๆ",
     "chars":[{"gender":"female","tags":["beautiful face","bondage","bound wrists","collar","nude","pussy","blush","submissive","moaning"]}],
     "scene_tags":["explicit","uncensored","bondage","spread legs"]},

    # ════════════════════════════════════════════════════════════════
    # 👨 ชาย — NSFW
    # ════════════════════════════════════════════════════════════════
    {"id":"m_handsome", "preview_img":"data/assets/previews/builtin/m_handsome.jpeg",  "cat":"👨 ชาย",  "gender":"male",  "rating":"nsfw",  "mode":"any",
     "emoji":"👔", "label":"หนุ่มหล่อนู้ด",       "desc":"หน้าหล่อ · อวดสรีระ · erection",
     "chars":[{"gender":"male","tags":["handsome face","tall","muscular","charming smile","nude","erection","fit body"]}],
     "scene_tags":["explicit","nude","erection"]},

    {"id":"m_muscle", "preview_img":"data/assets/previews/builtin/m_muscle.jpeg",    "cat":"👨 ชาย",  "gender":"male",  "rating":"nsfw",  "mode":"any",
     "emoji":"💪", "label":"หนุ่มกล้ามเปลือย",    "desc":"กล้ามใหญ่ · six pack · นู้ดโชว์",
     "chars":[{"gender":"male","tags":["very muscular","six pack","broad shoulders","handsome face","nude","erection","dominant"]}],
     "scene_tags":["explicit","nude","erection"]},

    {"id":"m_pretty", "preview_img":"data/assets/previews/builtin/m_pretty.jpeg",    "cat":"👨 ชาย",  "gender":"male",  "rating":"nsfw",  "mode":"any",
     "emoji":"🌸", "label":"บิโชเน็นเปลือย",      "desc":"หน้าหวาน · เรียว · นู้ดสวย",
     "chars":[{"gender":"male","tags":["pretty boy","soft features","beautiful eyes","slim","nude","erection","blush","graceful"]}],
     "scene_tags":["explicit","nude","erection"]},

    # ════════════════════════════════════════════════════════════════
    # 👨 ชาย — NSFW 18+
    # ════════════════════════════════════════════════════════════════
    {"id":"m_ecchi", "preview_img":"data/assets/previews/builtin/m_ecchi.jpeg",     "cat":"👨 ชาย",  "gender":"male",  "rating":"nsfw",  "mode":"any",
     "emoji":"🔥", "label":"หนุ่มเปลือยอก+ล่าง",  "desc":"กล้ามโชว์ · นู้ดล่าง · erection",
     "chars":[{"gender":"male","tags":["very muscular","six pack","shirtless","handsome face","tanned skin","nude","erection","aroused"]}],
     "scene_tags":["explicit","nude","erection"]},

    {"id":"m_dominant", "preview_img":"data/assets/previews/builtin/m_dominant.jpeg",  "cat":"👨 ชาย",  "gender":"male",  "rating":"nsfw",  "mode":"any",
     "emoji":"🦁", "label":"หนุ่ม Alpha ครอบงำ",  "desc":"ดุดัน · บึกบึน · หน้า sex",
     "chars":[{"gender":"male","tags":["very muscular","dominant","intense gaze","handsome face","nude","huge erection","alpha male","sweat"]}],
     "scene_tags":["explicit","nude","erection","dominant"]},

    # ════════════════════════════════════════════════════════════════
    # ⚧ ฟิวต้า — NSFW 18+
    # ════════════════════════════════════════════════════════════════
    {"id":"ft_sexy", "preview_img":"data/assets/previews/builtin/ft_sexy.jpeg",     "cat":"⚧ ฟิวต้า","gender":"futa", "rating":"nsfw",  "mode":"any",
     "emoji":"💋", "label":"ฟิวต้าเซ็กเต็มขั้น",  "desc":"นมใหญ่ · โค้งสวย · ครบทุกจุด",
     "chars":[{"gender":"futa","tags":["futanari","huge breasts","curvy","beautiful face","seductive expression","nude","huge erection","pussy"]}],
     "scene_tags":["explicit","uncensored","erection","futanari"]},

    {"id":"ft_cute", "preview_img":"data/assets/previews/builtin/ft_cute.jpeg",     "cat":"⚧ ฟิวต้า","gender":"futa", "rating":"nsfw",  "mode":"any",
     "emoji":"🌸", "label":"ฟิวต้าน่ารักซ่อนดาบ", "desc":"หน้าใส · ผอมบาง · ซ่อนแต่มี",
     "chars":[{"gender":"futa","tags":["futanari","cute face","slim","beautiful","soft features","nude","erection","blush","shy"]}],
     "scene_tags":["explicit","uncensored","erection","futanari"]},

    # ════════════════════════════════════════════════════════════════
    # 👫 คู่รัก — NSFW ทั้งหมด
    # ════════════════════════════════════════════════════════════════
    {"id":"cp_sweet", "preview_img":"data/assets/previews/builtin/cp_sweet.jpeg",    "cat":"👫 คู่รัก","gender":"couple","rating":"nsfw", "mode":"couple",
     "emoji":"💑", "label":"คู่รักซั่วลับๆ",      "desc":"สาวน่ารัก + หนุ่มหล่อ · เสียบแบบหวาน",
     "chars":[
         {"gender":"female","tags":["cute face","slim","sweet smile","beautiful","nude","blush","aroused"]},
         {"gender":"male",  "tags":["handsome face","tall","muscular","nude","erection"]},
     ],
     "scene_tags":["vaginal sex","missionary","moaning","explicit","uncensored"]},

    {"id":"cp_yuri", "preview_img":"data/assets/previews/builtin/cp_yuri.jpeg",     "cat":"👫 คู่รัก","gender":"couple","rating":"nsfw", "mode":"couple",
     "emoji":"🌸🌸","label":"ยูริเลียกัน",         "desc":"สาว 2 คน · เลีย · ใกล้ชิดมาก",
     "chars":[
         {"gender":"female","tags":["cute face","slim","nude","blush","aroused","moaning"]},
         {"gender":"female","tags":["beautiful face","large breasts","nude","seductive","licking"]},
     ],
     "scene_tags":["yuri","cunnilingus","intimate","explicit","uncensored","pussy juice"]},

    {"id":"cp_yaoi", "preview_img":"data/assets/previews/builtin/cp_yaoi.jpeg",     "cat":"👫 คู่รัก","gender":"couple","rating":"nsfw", "mode":"couple",
     "emoji":"👬", "label":"ยาโออิเสียบ",          "desc":"หนุ่ม 2 คน · เสียบหลัง · moaning",
     "chars":[
         {"gender":"male","tags":["pretty boy","soft features","slim","nude","blush","submissive","moaning"]},
         {"gender":"male","tags":["handsome face","muscular","dominant","nude","erection"]},
     ],
     "scene_tags":["yaoi","anal sex","explicit","uncensored","moaning"]},

    # ════════════════════════════════════════════════════════════════
    # 👫 คู่รัก — NSFW hot
    # ════════════════════════════════════════════════════════════════
    {"id":"cp_sexy_mf", "preview_img":"data/assets/previews/builtin/cp_sexy_mf.jpeg",  "cat":"👫 คู่รัก","gender":"couple","rating":"nsfw","mode":"couple",
     "emoji":"💋", "label":"คู่ร้อนอย่างดี",        "desc":"สาวเซ็กซี่ + หนุ่มกล้าม · สุดเดือด",
     "chars":[
         {"gender":"female","tags":["beautiful face","huge breasts","curvy","nude","aroused","moaning","pussy juice"]},
         {"gender":"male",  "tags":["very muscular","six pack","handsome face","nude","huge erection"]},
     ],
     "scene_tags":["vaginal sex","explicit","uncensored","moaning","cum"]},

    {"id":"cp_nsfw_mf", "preview_img":"data/assets/previews/builtin/cp_nsfw_mf.jpeg",  "cat":"👫 คู่รัก","gender":"couple","rating":"nsfw", "mode":"couple",
     "emoji":"🔥", "label":"เย็ดกันอย่างจริงจัง",   "desc":"สาว + หนุ่ม · รุนแรง · cum",
     "chars":[
         {"gender":"female","tags":["beautiful face","large breasts","wide hips","nude","aroused","ahegao"]},
         {"gender":"male",  "tags":["very muscular","six pack","nude","dominant","handsome face"]},
     ],
     "scene_tags":["explicit","uncensored","vaginal sex","rough sex","cum inside","moaning"]},

    {"id":"cp_yuri_nsfw", "preview_img":"data/assets/previews/builtin/cp_yuri_nsfw.jpeg","cat":"👫 คู่รัก","gender":"couple","rating":"nsfw", "mode":"couple",
     "emoji":"💕🔥","label":"ยูริเสียบของเล่น",       "desc":"สาว 2 คน · ของเล่น · ครีม",
     "chars":[
         {"gender":"female","tags":["beautiful face","large breasts","nude","aroused","moaning","pussy juice"]},
         {"gender":"female","tags":["cute face","slim","nude","blush","ahegao","legs spread"]},
     ],
     "scene_tags":["yuri","sex toy","explicit","uncensored","cum","scissoring"]},

    {"id":"cp_yaoi_nsfw", "preview_img":"data/assets/previews/builtin/cp_yaoi_nsfw.jpeg","cat":"👫 คู่รัก","gender":"couple","rating":"nsfw", "mode":"couple",
     "emoji":"💙🔥","label":"ยาโออิเต็มขั้น",        "desc":"หนุ่ม 2 คน · เสียบแรง · cum in",
     "chars":[
         {"gender":"male","tags":["pretty boy","slim","nude","beautiful face","ahegao","legs up"]},
         {"gender":"male","tags":["very muscular","dominant","handsome","nude","huge erection"]},
     ],
     "scene_tags":["explicit","uncensored","yaoi","anal sex","cum inside","moaning"]},

    # ════════════════════════════════════════════════════════════════
    # 👥 กลุ่ม — NSFW ทั้งหมด
    # ════════════════════════════════════════════════════════════════
    {"id":"grp_3f_cute", "preview_img":"data/assets/previews/builtin/grp_3f_cute.jpeg",    "cat":"👥 กลุ่ม","gender":"group","rating":"nsfw", "mode":"group",
     "emoji":"🌸🌸🌸","label":"3 สาวเปลือยน่ารัก",  "desc":"สาว 3 คน · นู้ด · ชวนกันอย่างดี",
     "chars":[
         {"gender":"female","tags":["cute face","slim","nude","blush","perky breasts","aroused"]},
         {"gender":"female","tags":["cute face","slim","nude","bright eyes","moaning"]},
         {"gender":"female","tags":["cute face","slim","nude","beautiful","pussy juice"]},
     ],
     "scene_tags":["explicit","uncensored","presenting","threesome","yuri"]},

    {"id":"grp_mix_sfw", "preview_img":"data/assets/previews/builtin/grp_mix_sfw.jpeg",    "cat":"👥 กลุ่ม","gender":"group","rating":"nsfw", "mode":"group",
     "emoji":"🌋","label":"สาว+ชาย กลุ่มร้อน",      "desc":"สาว 2 · ชาย 1 · กลุ่มเซ็กซี่",
     "chars":[
         {"gender":"female","tags":["beautiful face","large breasts","nude","aroused","moaning"]},
         {"gender":"male",  "tags":["handsome face","muscular","nude","erection","dominant"]},
         {"gender":"female","tags":["cute face","slim","nude","blush","aroused"]},
     ],
     "scene_tags":["group sex","explicit","uncensored","moaning","cum"]},

    {"id":"grp_3f_hot", "preview_img":"data/assets/previews/builtin/grp_3f_hot.jpeg",     "cat":"👥 กลุ่ม","gender":"group","rating":"nsfw", "mode":"group",
     "emoji":"🔥🔥🔥","label":"3 สาว Hot สุดเดือด", "desc":"สาว 3 คน · นมใหญ่ · ครบเซตเสียบ",
     "chars":[
         {"gender":"female","tags":["beautiful face","huge breasts","wide hips","nude","ahegao","cum"]},
         {"gender":"female","tags":["beautiful face","large breasts","curvy","nude","moaning","pussy juice"]},
         {"gender":"female","tags":["beautiful face","large breasts","nude","blush","aroused","legs spread"]},
     ],
     "scene_tags":["explicit","uncensored","group sex","cum inside","moaning"]},

    # ════════════════════════════════════════════════════════════════
    # 🎭 คอสตูม — NSFW ทั้งหมด
    # ════════════════════════════════════════════════════════════════
    {"id":"cos_catgirl", "preview_img":"data/assets/previews/builtin/cos_catgirl.jpeg",    "cat":"🎭 คอสตูม", "gender":"female","rating":"nsfw","mode":"any",
     "emoji":"🐱", "label":"Cat Girl นู้ด",        "desc":"หูแมว · หางแมว · ชวนเล่นมาก",
     "chars":[{"gender":"female","tags":["cat ears","cat tail","beautiful face","huge breasts","nude","blush","presenting","pussy"]}],
     "scene_tags":["explicit","uncensored","presenting"]},

    {"id":"cos_bunny", "preview_img":"data/assets/previews/builtin/cos_bunny.jpeg",      "cat":"🎭 คอสตูม", "gender":"female","rating":"nsfw","mode":"any",
     "emoji":"🐰", "label":"Bunny Girl เปิด",       "desc":"หูกระต่าย · leotard เปิด · pussy",
     "chars":[{"gender":"female","tags":["bunny ears","bunny girl","beautiful face","huge breasts","open leotard","nude","long legs","pussy"]}],
     "scene_tags":["explicit","uncensored","presenting"]},

    {"id":"cos_nurse", "preview_img":"data/assets/previews/builtin/cos_nurse.jpeg",      "cat":"🎭 คอสตูม", "gender":"female","rating":"nsfw","mode":"any",
     "emoji":"💊", "label":"พยาบาลแอบเย็ด",         "desc":"ชุดพยาบาล · ไม่ใส่ใน · blowjob",
     "chars":[{"gender":"female","tags":["beautiful face","huge breasts","nurse outfit","no panties","white stockings","blush","aroused"]}],
     "scene_tags":["explicit","uncensored","fellatio"]},

    {"id":"cos_elf_nsfw", "preview_img":"data/assets/previews/builtin/cos_elf_nsfw.jpeg",   "cat":"🎭 คอสตูม", "gender":"female","rating":"nsfw", "mode":"any",
     "emoji":"🧝", "label":"เอลฟ์เสียบสุดเดือด",    "desc":"หูแหลม · แฟนตาซี · เสียบสุดๆ",
     "chars":[{"gender":"female","tags":["elf","pointy ears","beautiful face","large breasts","nude","ahegao","cum","legs spread"]}],
     "scene_tags":["explicit","uncensored","vaginal sex","cum inside"]},

    {"id":"cos_demon", "preview_img":"data/assets/previews/builtin/cos_demon.jpeg",      "cat":"🎭 คอสตูม", "gender":"female","rating":"nsfw", "mode":"any",
     "emoji":"😈", "label":"ปีศาจสาวยั่วระเบิด",    "desc":"เขา · ปีก · dark · เย็ดป่า",
     "chars":[{"gender":"female","tags":["demon girl","horns","dark wings","beautiful face","nude","huge breasts","ahegao","cum"]}],
     "scene_tags":["explicit","uncensored","rough sex","cum"]},

    {"id":"cos_femdom", "preview_img":"data/assets/previews/builtin/cos_femdom.jpeg",     "cat":"🎭 คอสตูม", "gender":"couple","rating":"nsfw", "mode":"couple",
     "emoji":"👑", "label":"ผู้หญิงครองอย่างดี",    "desc":"หญิงครอง · ชายยอม · ขี่อย่างจริงจัง",
     "chars":[
         {"gender":"female","tags":["beautiful face","athletic","dominant expression","leather outfit","boots","huge breasts"]},
         {"gender":"male",  "tags":["handsome face","muscular","submissive","bound","nude","erection"]},
     ],
     "scene_tags":["femdom","dominant female","explicit","cowgirl position","moaning"]},

    # ════════════════════════════════════════════════════════════════
    # 🔞 Action 18+ (ท่าต่างๆ)
    # ════════════════════════════════════════════════════════════════
    {"id":"act_missionary", "preview_img":"data/assets/previews/builtin/act_missionary.jpeg","cat":"🔞 Action 18+","gender":"couple","rating":"nsfw","mode":"couple",
     "emoji":"❤️‍🔥","label":"มิชชันนารีลึกสุด",    "desc":"ท่าธรรมดา · เสียบลึก · cum in",
     "chars":[
         {"gender":"female","tags":["beautiful face","large breasts","nude","aroused","ahegao","legs spread"]},
         {"gender":"male",  "tags":["handsome face","muscular","nude","dominant"]},
     ],
     "scene_tags":["vaginal sex","missionary","moaning","explicit","uncensored","cum inside"]},

    {"id":"act_cowgirl", "preview_img":"data/assets/previews/builtin/act_cowgirl.jpeg",   "cat":"🔞 Action 18+","gender":"couple","rating":"nsfw","mode":"couple",
     "emoji":"🤠", "label":"ขี่ม้าสุดแรง",          "desc":"หญิงทับ · เด้งแรง · นมเด้ง",
     "chars":[
         {"gender":"female","tags":["beautiful face","huge breasts","nude","cowgirl position","ahegao","bouncing breasts","pussy juice"]},
         {"gender":"male",  "tags":["handsome face","muscular","nude","lying on back"]},
     ],
     "scene_tags":["cowgirl position","vaginal sex","moaning","explicit","uncensored","cum inside"]},

    {"id":"act_doggy", "preview_img":"data/assets/previews/builtin/act_doggy.jpeg",     "cat":"🔞 Action 18+","gender":"couple","rating":"nsfw","mode":"couple",
     "emoji":"🔙", "label":"หมาป่าจัดหนัก",          "desc":"ท่าหลัง · เสียบแรง · ก้นใหญ่",
     "chars":[
         {"gender":"female","tags":["beautiful face","huge breasts","nude","doggystyle","ass","ahegao","cum"]},
         {"gender":"male",  "tags":["handsome face","muscular","nude","from behind","dominant"]},
     ],
     "scene_tags":["doggystyle","vaginal sex","moaning","explicit","uncensored","rough sex","cum inside"]},

    {"id":"act_yuri_sex", "preview_img":"data/assets/previews/builtin/act_yuri_sex.jpeg",  "cat":"🔞 Action 18+","gender":"couple","rating":"nsfw","mode":"couple",
     "emoji":"🌸🔥","label":"ยูริเย็ดกันจริงจัง",     "desc":"2 สาว · ของเล่น · ครีม",
     "chars":[
         {"gender":"female","tags":["beautiful face","large breasts","nude","kissing","aroused","moaning"]},
         {"gender":"female","tags":["cute face","slim","nude","blush","ahegao","legs spread"]},
     ],
     "scene_tags":["yuri","sex toy","explicit","uncensored","cum","moaning","pussy juice"]},

    {"id":"act_3some", "preview_img":"data/assets/previews/builtin/act_3some.jpeg",     "cat":"🔞 Action 18+","gender":"group","rating":"nsfw", "mode":"group",
     "emoji":"🌋", "label":"สามคนร้อนระเบิด",       "desc":"สาว 1 + ชาย 2 · spitroast · cum",
     "chars":[
         {"gender":"female","tags":["beautiful face","large breasts","nude","aroused","ahegao","cum on face"]},
         {"gender":"male",  "tags":["muscular","nude","dominant","huge erection"]},
         {"gender":"male",  "tags":["muscular","nude","fit","erection"]},
     ],
     "scene_tags":["group sex","spitroast","moaning","explicit","uncensored","cum inside"]},

]


# ── Rating rank (สำหรับ filter ≤) ─────────────────────────────────────
RATING_RANK = {"sfw": 0, "ecchi": 1, "nsfw": 2}

# ── Custom recipe manager ─────────────────────────────────────────────

def _load_custom() -> list[dict]:
    """โหลด custom recipes จาก JSON ถ้ามี"""
    try:
        if _CUSTOM_JSON.exists():
            data = json.loads(_CUSTOM_JSON.read_text(encoding="utf-8"))
            recs = data.get("recipes", [])
            for r in recs:
                r["custom"] = True
            return recs
    except Exception as e:
        _log.warning(f"[quick_recipes] load custom failed: {e}")
    return []


_OVERRIDES_JSON = _ROOT / "data" / "system" / "recipe_overrides.json"


def _load_overrides() -> dict:
    """โหลด mode overrides {recipe_id: new_mode}"""
    try:
        if _OVERRIDES_JSON.exists():
            return json.loads(_OVERRIDES_JSON.read_text(encoding="utf-8"))
    except Exception as e:
        _log.warning(f"[quick_recipes] load overrides failed: {e}")
    return {}


def save_mode_override(recipe_id: str, new_mode: str) -> bool:
    """บันทึก mode override สำหรับ recipe ใดก็ได้ (built-in หรือ custom)"""
    try:
        overrides = _load_overrides()
        overrides[recipe_id] = new_mode
        _OVERRIDES_JSON.parent.mkdir(parents=True, exist_ok=True)
        _OVERRIDES_JSON.write_text(json.dumps(overrides, ensure_ascii=False, indent=2), encoding="utf-8")
        return True
    except Exception as e:
        _log.error(f"[quick_recipes] save_mode_override failed: {e}")
        return False


def get_all_presets() -> list[dict]:
    """คืน built-in + custom (custom ต่อท้าย) พร้อม apply overrides
    ถ้า custom มี id ซ้ำกับ built-in → custom ชนะ (override built-in)
    """
    custom = _load_custom()
    custom_ids = {r["id"] for r in custom}
    # กรอง built-in ที่ถูก override ออก
    built = [dict(p, custom=False) for p in BUILTIN_PRESETS if p["id"] not in custom_ids]
    all_p = built + custom
    overrides = _load_overrides()
    for p in all_p:
        if p["id"] in overrides:
            p = p.copy()
            p["mode"] = overrides[p["id"]]
            p["_overridden"] = True
        idx = next((i for i, x in enumerate(all_p) if x["id"] == p["id"]), None)
        if idx is not None:
            all_p[idx] = p
    return all_p


def add_custom_recipe(recipe: dict) -> bool:
    """
    เพิ่ม custom recipe ลง JSON
    recipe ต้องมี: id, cat, gender, rating, mode, emoji, label, desc, chars
    """
    required = {"id","cat","gender","rating","mode","emoji","label","desc","chars"}
    if not required.issubset(recipe.keys()):
        _log.error(f"[quick_recipes] add_custom_recipe: missing keys {required - recipe.keys()}")
        return False
    try:
        existing: list[dict] = []
        if _CUSTOM_JSON.exists():
            existing = json.loads(_CUSTOM_JSON.read_text(encoding="utf-8")).get("recipes", [])
        # prevent duplicate id
        existing = [r for r in existing if r.get("id") != recipe["id"]]
        existing.append(recipe)
        _CUSTOM_JSON.parent.mkdir(parents=True, exist_ok=True)
        _CUSTOM_JSON.write_text(
            json.dumps({"recipes": existing}, ensure_ascii=False, indent=2),
            encoding="utf-8"
        )
        return True
    except Exception as e:
        _log.error(f"[quick_recipes] add_custom failed: {e}")
        return False


def delete_custom_recipe(recipe_id: str) -> bool:
    """ลบ custom recipe ตาม id"""
    try:
        if not _CUSTOM_JSON.exists():
            return False
        data = json.loads(_CUSTOM_JSON.read_text(encoding="utf-8"))
        before = len(data.get("recipes", []))
        data["recipes"] = [r for r in data.get("recipes", []) if r.get("id") != recipe_id]
        _CUSTOM_JSON.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        return len(data["recipes"]) < before
    except Exception as e:
        _log.error(f"[quick_recipes] delete_custom failed: {e}")
        return False


def update_custom_recipe(recipe_id: str, updates: dict) -> bool:
    """
    อัปเดต custom recipe ที่มีอยู่แล้ว
    - recipe_id : id ของสูตรที่ต้องการแก้ (ไม่สามารถเปลี่ยน id ได้)
    - updates   : dict ของ field ที่ต้องการแก้ เช่น {"label": "...", "preview_img": "..."}
    """
    try:
        if not _CUSTOM_JSON.exists():
            _log.error("[quick_recipes] update_custom_recipe: custom JSON not found")
            return False
        data = json.loads(_CUSTOM_JSON.read_text(encoding="utf-8"))
        recipes: list[dict] = data.get("recipes", [])
        found = False
        for i, r in enumerate(recipes):
            if r.get("id") == recipe_id:
                # อัปเดตเฉพาะ field ที่ส่งมา — ไม่แตะ field อื่น
                recipes[i] = {**r, **{k: v for k, v in updates.items() if k != "id"}}
                found = True
                break
        if not found:
            _log.error(f"[quick_recipes] update_custom_recipe: id '{recipe_id}' not found")
            return False
        data["recipes"] = recipes
        _CUSTOM_JSON.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        return True
    except Exception as e:
        _log.error(f"[quick_recipes] update_custom failed: {e}")
        return False


def filter_presets(
    presets: list[dict],
    gender: str | None = None,
    max_rating: str = "nsfw",
    mode: str = "any",
) -> list[dict]:
    """
    กรอง presets ตาม gender, rating, mode
    mode = "solo"|"couple"|"group" → filter mode field
    gender = None → ทั้งหมด
    """
    maxr = RATING_RANK.get(max_rating, 2)
    out = []
    for p in presets:
        if RATING_RANK.get(p.get("rating","sfw"), 0) > maxr:
            continue
        if gender and p.get("gender","any") not in (gender, "any", "couple", "group"):
            # สำหรับ couple/group ให้ผ่าน gender filter ด้วย gender == "couple"/"group"
            if p.get("gender") != gender:
                continue
        if mode != "any":
            pm = p.get("mode","any")
            if pm not in (mode, "any"):
                continue
        out.append(p)
    return out