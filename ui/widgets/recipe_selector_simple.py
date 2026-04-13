# ─────────────────────────────────────────────────────────────────────
# Recipe Selector Simple — wrapper บาง ๆ รอบ quick_recipe_panel
# ให้ import ได้จาก ui.widgets.recipe_selector_simple
# ─────────────────────────────────────────────────────────────────────
from __future__ import annotations

import logging
from typing import Any, Callable, Optional

import streamlit as st

logger = logging.getLogger("ui.widgets.recipe_selector_simple")


def render_recipe_selector_simple(
    save_char_fn: Optional[Callable] = None,
    init_char_fn: Optional[Callable] = None,
    *args: Any,
    **kwargs: Any,
) -> None:
    """
    Thin wrapper รอบ ui.quick_recipe_panel.render_quick_recipe_panel
    ถ้า save_char_fn / init_char_fn ไม่ได้ส่งมา จะสร้าง no-op fallback
    """
    try:
        from ui.quick_recipe_panel import render_quick_recipe_panel

        # Fallback functions ถ้าไม่ได้ส่งมา
        def _noop_save(num: int, gender: str, tags: list) -> None:
            pass

        def _noop_init(num: int) -> None:
            pass

        render_quick_recipe_panel(
            save_char_fn=save_char_fn or _noop_save,
            init_char_fn=init_char_fn or _noop_init,
        )
    except Exception as e:
        logger.warning(f"[recipe_selector_simple] render failed: {e}", exc_info=True)
        st.warning("⚠️ Recipe selector ไม่สามารถโหลดได้ในขณะนี้")


class RecipeSelectorSimple:
    """
    Class wrapper สำหรับ render_recipe_selector_simple
    ใช้เป็น backwards-compat กับโค้ดที่ import RecipeSelectorSimple
    """

    def __init__(
        self,
        save_char_fn: Optional[Callable] = None,
        init_char_fn: Optional[Callable] = None,
    ) -> None:
        self.save_char_fn = save_char_fn
        self.init_char_fn = init_char_fn

    def render(self, *args: Any, **kwargs: Any) -> None:
        render_recipe_selector_simple(
            save_char_fn=self.save_char_fn,
            init_char_fn=self.init_char_fn,
            *args,
            **kwargs,
        )
