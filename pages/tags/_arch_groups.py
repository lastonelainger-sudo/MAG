from __future__ import annotations
# pages/tags/_arch_groups.py
# Build ARCH_GROUPS_BY_MODE from CHARACTER_ARCHETYPES + separator map
from core.tags_const import CHARACTER_ARCHETYPES

# ── Map separator label → (mode_key, group_label) ─────────────────────
_SEP_MODE_MAP: dict[str, tuple[str, str]] = {
    # ── SOLO SFW/ตัวละคร ─────────────────────────────────────────────
    "💼": ("solo", "💼 อาชีพ / บทบาท"),
    "👗": ("solo", "👗 ชุด / สไตล์"),
    "🧙": ("solo", "🧙 แฟนตาซี / เวทมนตร์"),
    "⚔️": ("solo", "⚔️ แอ็คชั่น / ผจญภัย"),
    "🚹 ผู้ชาย": ("solo", "🚹 ผู้ชาย"),
    "🐾": ("solo", "🐾 สัตว์ / Kemonomimi"),
    "💫": ("solo", "💫 สไตล์ร่างกาย / ความสวยงาม"),
    "🟡": ("solo", "🟡 ยั่วยวน / โชว์"),
    # ── SOLO 18+ ─────────────────────────────────────────────────────
    "😈": ("solo", "😈 Demon / แฟนตาซี"),
    "👾": ("solo", "👾 มอนสเตอร์เกิร์ล"),
    "🚹 ตัวละครชาย": ("solo", "🚹 ตัวละครชาย 18+"),
    # ── COUPLE (ท่าคู่ทั้งหมด) ────────────────────────────────────────
    "🛏️": ("couple", "🛏️ ท่าพื้นฐาน"),
    "👄": ("couple", "👄 Oral / Manual"),
    "✨": ("couple", "✨ สไตล์ / บรรยากาศ"),
    "⛓️": ("couple", "⛓️ Bondage / Domination"),
    "💦 จบ": ("couple", "💦 จบ / Finish"),
    # ── GROUP (ท่าหมู่ / ขั้นสูง) ─────────────────────────────────────
    "🎯": ("group", "🎯 ขั้นสูง / กลุ่ม"),
    # ── ALL MODE (scene/สภาพ/ชุด — ใช้ได้ทุก mode) ──────────────────
    "📍": ("all", "📍 สถานที่ / ฉาก"),
    "😳": ("all", "😳 สีหน้า / อารมณ์"),
    "🩺": ("all", "🩺 สภาพร่างกาย"),
    "👘": ("all", "👘 สภาพชุด / เปลือย"),
    "🎭": ("all", "🎭 สถานการณ์พิเศษ"),
}


def build_arch_groups() -> tuple[dict[str, dict[str, list]], dict[str, list]]:
    """
    Parse CHARACTER_ARCHETYPES (ordered dict with --- separator keys)
    and build ARCH_GROUPS_BY_MODE and legacy ARCH_GROUPS.

    Returns:
        (ARCH_GROUPS_BY_MODE, ARCH_GROUPS)
    """
    arch_groups_by_mode: dict[str, dict[str, list]] = {
        "solo":   {},
        "couple": {},
        "group":  {},
    }
    order_by_mode: dict[str, list[str]] = {"solo": [], "couple": [], "group": []}

    cur_mode: str = "solo"
    cur_grp: str = ""

    for _k in CHARACTER_ARCHETYPES.keys():
        if _k.startswith("---"):
            sep_lbl = _k.strip("- ").strip()
            _found = None
            for _hint, (_m, _glbl) in _SEP_MODE_MAP.items():
                if _hint in sep_lbl:
                    _found = (_m, _glbl)
                    break
            if _found:
                cur_mode, cur_grp = _found
                _inject_modes = ["solo", "couple", "group"] if cur_mode == "all" else [cur_mode]
                for _im in _inject_modes:
                    if cur_grp not in arch_groups_by_mode[_im]:
                        arch_groups_by_mode[_im][cur_grp] = []
                        order_by_mode[_im].append(cur_grp)
                    arch_groups_by_mode[_im][cur_grp].append(_k)
        else:
            if cur_grp:
                _write_modes = ["solo", "couple", "group"] if cur_mode == "all" else [cur_mode]
                for _im in _write_modes:
                    if cur_grp in arch_groups_by_mode.get(_im, {}):
                        arch_groups_by_mode[_im][cur_grp].append(_k)

    # Legacy flat dict (backward compat)
    arch_groups: dict[str, list] = {}
    for _m in ["solo", "couple", "group"]:
        for _glbl in order_by_mode[_m]:
            arch_groups[_glbl] = arch_groups_by_mode[_m][_glbl]

    return arch_groups_by_mode, arch_groups


# ── Pre-computed at import time ────────────────────────────────────────
ARCH_GROUPS_BY_MODE, ARCH_GROUPS = build_arch_groups()
