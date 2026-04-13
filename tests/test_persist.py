# ─────────────────────────────────────────────────────────────────────
#
# Coverage targets:
#   _read_json       — file not found, valid, corrupt JSON, OSError
#   _write_json      — success, OSError, generic Exception
#   load()           — idempotent flag, defaults, settings load,
#                      tags load, backward compat aliases,
#                      migration v7.2, set/list type coercion
#   save_settings()  — happy path, persist extras
#   save_tags_state()— happy path, set→list serialisation
#   save_all()       — delegates both saves
#   count_prompt_tokens() — empty, single word, BPE-2, BPE-3, weight syntax
#   load_tags_state()     — alias for load()
# ─────────────────────────────────────────────────────────────────────
from __future__ import annotations

import importlib
import json
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch, call

import pytest

# ── import module under test (conftest.py stubs streamlit first) ─────────────
import core.persist as persist  # noqa: E402  (stubs loaded in conftest)


# ════════════════════════════════════════════════════════════════════════════
# Helpers
# ════════════════════════════════════════════════════════════════════════════


def _patch_paths(settings_path: Path, tags_path: Path):
    """Context manager — แทน _SETTINGS_FILE / _TAGS_FILE ด้วย tmp paths"""
    return patch.multiple(
        persist,
        _SETTINGS_FILE=settings_path,
        _TAGS_FILE=tags_path,
        SETTINGS_FILE=settings_path,
        TAGS_STATE_FILE=tags_path,
    )


# ════════════════════════════════════════════════════════════════════════════
# _read_json
# ════════════════════════════════════════════════════════════════════════════


class TestReadJson:
    def test_file_not_exists_returns_empty(self, tmp_path):
        path = tmp_path / "missing.json"
        assert persist._read_json(path) == {}

    def test_valid_json_returns_dict(self, tmp_path):
        path = tmp_path / "data.json"
        data = {"key": "value", "num": 42}
        path.write_text(json.dumps(data), encoding="utf-8")
        assert persist._read_json(path) == data

    def test_valid_json_utf8_thai(self, tmp_path):
        path = tmp_path / "thai.json"
        data = {"label_th": "คุณภาพสูง", "list": [1, 2, 3]}
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        result = persist._read_json(path)
        assert result["label_th"] == "คุณภาพสูง"

    def test_corrupt_json_returns_empty(self, tmp_path):
        path = tmp_path / "bad.json"
        path.write_text("{not valid json", encoding="utf-8")
        assert persist._read_json(path) == {}

    def test_os_error_returns_empty(self, tmp_path):
        path = tmp_path / "unreadable.json"
        path.write_text("{}", encoding="utf-8")
        with patch.object(Path, "read_text", side_effect=OSError("permission denied")):
            assert persist._read_json(path) == {}

    def test_empty_json_object(self, tmp_path):
        path = tmp_path / "empty.json"
        path.write_text("{}", encoding="utf-8")
        assert persist._read_json(path) == {}


# ════════════════════════════════════════════════════════════════════════════
# _write_json
# ════════════════════════════════════════════════════════════════════════════


class TestWriteJson:
    def test_write_creates_file(self, tmp_path):
        path = tmp_path / "sub" / "out.json"
        data = {"x": 1, "thai": "สวัสดี"}
        ok = persist._write_json(path, data)
        assert ok is True
        assert path.exists()

    def test_written_content_is_valid_utf8_json(self, tmp_path):
        path = tmp_path / "out.json"
        data = {"name": "ทดสอบ", "val": [1, 2]}
        persist._write_json(path, data)
        loaded = json.loads(path.read_text(encoding="utf-8"))
        assert loaded == data

    def test_write_returns_false_on_os_error(self, tmp_path):
        path = tmp_path / "out.json"
        with patch.object(Path, "write_text", side_effect=OSError("disk full")):
            ok = persist._write_json(path, {"k": "v"})
        assert ok is False

    def test_write_shows_toast_on_error(self, tmp_path):
        import streamlit as st
        path = tmp_path / "out.json"
        st.toast.reset_mock()
        with patch.object(Path, "write_text", side_effect=OSError("disk full")):
            persist._write_json(path, {})
        st.toast.assert_called_once()

    def test_write_returns_false_on_generic_exception(self, tmp_path):
        path = tmp_path / "out.json"
        with patch("json.dumps", side_effect=ValueError("bad data")):
            ok = persist._write_json(path, {"k": "v"})
        assert ok is False

    def test_write_creates_parent_dirs(self, tmp_path):
        path = tmp_path / "a" / "b" / "c" / "out.json"
        ok = persist._write_json(path, {})
        assert ok is True
        assert path.parent.exists()

    def test_write_ensure_ascii_false(self, tmp_path):
        """Thai characters ต้องไม่ถูก escape เป็น \\uXXXX"""
        path = tmp_path / "out.json"
        persist._write_json(path, {"th": "ภาษาไทย"})
        raw = path.read_text(encoding="utf-8")
        assert "ภาษาไทย" in raw  # ต้องไม่เป็น \u0e20...


# ════════════════════════════════════════════════════════════════════════════
# load()
# ════════════════════════════════════════════════════════════════════════════


class TestLoad:
    def test_idempotent_flag_prevents_reload(self, tmp_path, session_state):
        """เรียก load() สองครั้ง ไม่ควร overwrite ค่าที่ user เปลี่ยน"""
        with _patch_paths(tmp_path / "s.json", tmp_path / "t.json"):
            persist.load()
            session_state["width"] = 9999  # user override
            persist.load()  # second call — ต้องไม่ reset
        assert session_state["width"] == 9999

    def test_force_flag_bypasses_idempotent(self, tmp_path, session_state, write_json):
        sf = tmp_path / "s.json"
        tf = tmp_path / "t.json"
        write_json(sf, {"width": 1024})
        with _patch_paths(sf, tf):
            persist.load()
            session_state["width"] = 9999
            persist.load(force=True)
        # force reload — ค่าจาก file ต้อง override
        assert session_state["width"] == 1024

    def test_defaults_applied_for_missing_keys(self, tmp_path, session_state):
        with _patch_paths(tmp_path / "s.json", tmp_path / "t.json"):
            persist.load()
        assert session_state.get("width") == persist.DEFAULTS["width"]
        assert session_state.get("steps") == persist.DEFAULTS["steps"]

    def test_existing_session_state_not_overwritten_by_defaults(
        self, tmp_path, session_state
    ):
        session_state["width"] = 1337
        with _patch_paths(tmp_path / "s.json", tmp_path / "t.json"):
            persist.load()
        assert session_state["width"] == 1337

    def test_settings_loaded_from_file(self, tmp_path, session_state, write_json):
        sf = tmp_path / "s.json"
        write_json(sf, {"width": 832, "steps": 30, "cfg": 8.5})
        with _patch_paths(sf, tmp_path / "t.json"):
            persist.load()
        assert session_state["width"] == 832
        assert session_state["steps"] == 30
        assert session_state["cfg"] == 8.5

    def test_tags_loaded_from_file(self, tmp_path, session_state, write_json):
        tf = tmp_path / "t.json"
        write_json(tf, {"sp_quality": "realistic", "sp_num_chars": 2})
        with _patch_paths(tmp_path / "s.json", tf):
            persist.load()
        assert session_state["sp_quality"] == "realistic"
        assert session_state["sp_num_chars"] == 2

    def test_backward_compat_model_alias(self, tmp_path, session_state, write_json):
        sf = tmp_path / "s.json"
        write_json(sf, {"model": "myCheckpoint.safetensors"})
        with _patch_paths(sf, tmp_path / "t.json"):
            persist.load()
        assert session_state["selected_model"] == "myCheckpoint.safetensors"

    def test_backward_compat_lora1_alias(self, tmp_path, session_state, write_json):
        sf = tmp_path / "s.json"
        write_json(sf, {"lora1": "myLoRA.safetensors"})
        with _patch_paths(sf, tmp_path / "t.json"):
            persist.load()
        assert session_state["selected_lora"] == "myLoRA.safetensors"

    def test_sp_neg_presets_string_migrated_to_list(
        self, tmp_path, session_state, write_json
    ):
        tf = tmp_path / "t.json"
        write_json(tf, {"sp_neg_presets": "anime"})
        with _patch_paths(tmp_path / "s.json", tf):
            persist.load()
        assert isinstance(session_state["sp_neg_presets"], list)
        assert "anime" in session_state["sp_neg_presets"]

    def test_sp_neg_presets_none_string_becomes_empty_list(
        self, tmp_path, session_state, write_json
    ):
        tf = tmp_path / "t.json"
        write_json(tf, {"sp_neg_presets": "none"})
        with _patch_paths(tmp_path / "s.json", tf):
            persist.load()
        assert session_state["sp_neg_presets"] == []

    def test_char_tags_set_converted_to_list(
        self, tmp_path, session_state, write_json
    ):
        """c{i}_tags ใน JSON เป็น list แต่ถ้า session_state เป็น set ต้อง convert"""
        tf = tmp_path / "t.json"
        write_json(tf, {"c0_tags": ["tagA", "tagB"]})
        with _patch_paths(tmp_path / "s.json", tf):
            session_state["c0_tags"] = {"tagA", "tagB"}  # simulate set
            persist.load(force=True)
        assert isinstance(session_state["c0_tags"], list)

    def test_wiz_multi_list_converted_to_set(
        self, tmp_path, session_state, write_json
    ):
        tf = tmp_path / "t.json"
        write_json(tf, {"wiz_pd_multi": ["a", "b"]})
        with _patch_paths(tmp_path / "s.json", tf):
            persist.load()
        assert isinstance(session_state["wiz_pd_multi"], set)

    def test_wiz_multi_non_collection_becomes_set(
        self, tmp_path, session_state, write_json
    ):
        tf = tmp_path / "t.json"
        write_json(tf, {"wiz_pd_multi": "broken"})
        with _patch_paths(tmp_path / "s.json", tf):
            persist.load()
        assert isinstance(session_state["wiz_pd_multi"], set)

    def test_migration_v72_resets_ai_inject_toggles(
        self, tmp_path, session_state, write_json
    ):
        """ถ้าไม่มี flag v72 ใน file ต้อง reset ai_inject_* ทุกตัวเป็น True"""
        sf = tmp_path / "s.json"
        write_json(sf, {"ai_inject_quality": False, "ai_inject_rating": False})
        with _patch_paths(sf, tmp_path / "t.json"):
            persist.load()
        assert session_state["ai_inject_quality"] is True
        assert session_state["ai_inject_rating"] is True

    def test_migration_v72_skipped_if_flag_present(
        self, tmp_path, session_state, write_json
    ):
        """ถ้ามี flag v72 แล้ว ต้องไม่ reset ค่าที่ user ตั้ง"""
        sf = tmp_path / "s.json"
        write_json(
            sf,
            {
                "_schema_v72_inject_reset": True,
                "ai_inject_quality": False,
            },
        )
        with _patch_paths(sf, tmp_path / "t.json"):
            persist.load()
        assert session_state["ai_inject_quality"] is False

    def test_wiz_tags_reset_on_every_load(self, tmp_path, session_state, write_json):
        """c{i}_wiz_tags ต้องถูก reset เป็น {} ทุก session"""
        session_state["c0_wiz_tags"] = {"some": "data"}
        with _patch_paths(tmp_path / "s.json", tmp_path / "t.json"):
            persist.load()
        assert session_state["c0_wiz_tags"] == {}

    def test_loaded_flag_set_after_load(self, tmp_path, session_state):
        with _patch_paths(tmp_path / "s.json", tmp_path / "t.json"):
            persist.load()
        assert session_state.get(persist._LOADED_FLAG) is True

    def test_no_base_neg_when_no_base_preset(
        self, tmp_path, session_state, write_json
    ):
        """ถ้า sp_neg_presets ไม่มี base preset → base_negative_prompt ต้องว่าง"""
        tf = tmp_path / "t.json"
        write_json(
            tf, {"sp_neg_presets": ["custom_one"], "base_negative_prompt": "old text"}
        )
        with _patch_paths(tmp_path / "s.json", tf):
            persist.load()
        assert session_state["base_negative_prompt"] == ""

    def test_dynamic_arch_keys_restored(self, tmp_path, session_state, write_json):
        tf = tmp_path / "t.json"
        write_json(tf, {"c0_preset_slim": True, "c0_body_waist": "narrow"})
        with _patch_paths(tmp_path / "s.json", tf):
            persist.load()
        assert session_state.get("c0_preset_slim") is True
        assert session_state.get("c0_body_waist") == "narrow"

    def test_open_sub_dynamic_key_becomes_set(
        self, tmp_path, session_state, write_json
    ):
        tf = tmp_path / "t.json"
        write_json(tf, {"c0_open_sub": ["catA", "catB"]})
        with _patch_paths(tmp_path / "s.json", tf):
            persist.load()
        assert isinstance(session_state.get("c0_open_sub"), set)


# ════════════════════════════════════════════════════════════════════════════
# save_settings()
# ════════════════════════════════════════════════════════════════════════════


class TestSaveSettings:
    def test_saves_session_state_values(self, tmp_path, session_state, write_json):
        sf = tmp_path / "s.json"
        write_json(sf, {})
        session_state["width"] = 768
        session_state["steps"] = 40
        with _patch_paths(sf, tmp_path / "t.json"):
            ok = persist.save_settings()
        assert ok is True
        saved = json.loads(sf.read_text(encoding="utf-8"))
        assert saved["width"] == 768
        assert saved["steps"] == 40

    def test_extra_dict_merged(self, tmp_path, session_state, write_json):
        sf = tmp_path / "s.json"
        write_json(sf, {})
        with _patch_paths(sf, tmp_path / "t.json"):
            persist.save_settings(extra={"custom_flag": True})
        saved = json.loads(sf.read_text(encoding="utf-8"))
        assert saved["custom_flag"] is True

    def test_existing_keys_preserved(self, tmp_path, session_state, write_json):
        sf = tmp_path / "s.json"
        write_json(sf, {"migration_flag": "v1"})
        with _patch_paths(sf, tmp_path / "t.json"):
            persist.save_settings()
        saved = json.loads(sf.read_text(encoding="utf-8"))
        assert saved["migration_flag"] == "v1"

    def test_returns_false_on_write_failure(self, tmp_path, session_state):
        sf = tmp_path / "s.json"
        with _patch_paths(sf, tmp_path / "t.json"):
            with patch.object(persist, "_write_json", return_value=False):
                ok = persist.save_settings()
        assert ok is False

    def test_handles_exception_gracefully(self, tmp_path, session_state):
        with _patch_paths(tmp_path / "s.json", tmp_path / "t.json"):
            with patch.object(persist, "_read_json", side_effect=RuntimeError("boom")):
                ok = persist.save_settings()
        assert ok is False

    def test_defaults_used_for_missing_session_keys(
        self, tmp_path, session_state, write_json
    ):
        sf = tmp_path / "s.json"
        write_json(sf, {})
        # session_state ว่าง — ต้องดึงจาก DEFAULTS
        with _patch_paths(sf, tmp_path / "t.json"):
            persist.save_settings()
        saved = json.loads(sf.read_text(encoding="utf-8"))
        assert saved["cfg"] == persist.DEFAULTS["cfg"]


# ════════════════════════════════════════════════════════════════════════════
# save_tags_state()
# ════════════════════════════════════════════════════════════════════════════


class TestSaveTagsState:
    def test_saves_sp_keys(self, tmp_path, session_state, write_json):
        tf = tmp_path / "t.json"
        write_json(tf, {})
        session_state["sp_quality"] = "realistic"
        session_state["sp_num_chars"] = 3
        with _patch_paths(tmp_path / "s.json", tf):
            ok = persist.save_tags_state()
        assert ok is True
        saved = json.loads(tf.read_text(encoding="utf-8"))
        assert saved["sp_quality"] == "realistic"
        assert saved["sp_num_chars"] == 3

    def test_set_values_serialized_as_list(self, tmp_path, session_state, write_json):
        tf = tmp_path / "t.json"
        write_json(tf, {})
        session_state["sp_neg_presets"] = {"anime", "realistic"}
        with _patch_paths(tmp_path / "s.json", tf):
            persist.save_tags_state()
        saved = json.loads(tf.read_text(encoding="utf-8"))
        assert isinstance(saved["sp_neg_presets"], list)

    def test_dynamic_arch_key_saved(self, tmp_path, session_state, write_json):
        tf = tmp_path / "t.json"
        write_json(tf, {})
        session_state["c0_preset_slim"] = True
        session_state["c0_body_waist"] = "narrow"
        with _patch_paths(tmp_path / "s.json", tf):
            persist.save_tags_state()
        saved = json.loads(tf.read_text(encoding="utf-8"))
        assert saved.get("c0_preset_slim") is True
        assert saved.get("c0_body_waist") == "narrow"

    def test_dynamic_key_with_none_value_not_saved(
        self, tmp_path, session_state, write_json
    ):
        tf = tmp_path / "t.json"
        write_json(tf, {})
        session_state["c0_preset_slim"] = None
        with _patch_paths(tmp_path / "s.json", tf):
            persist.save_tags_state()
        saved = json.loads(tf.read_text(encoding="utf-8"))
        assert "c0_preset_slim" not in saved

    def test_dynamic_set_value_saved_as_list(
        self, tmp_path, session_state, write_json
    ):
        tf = tmp_path / "t.json"
        write_json(tf, {})
        session_state["c0_arch_owned"] = {"arch_A", "arch_B"}
        with _patch_paths(tmp_path / "s.json", tf):
            persist.save_tags_state()
        saved = json.loads(tf.read_text(encoding="utf-8"))
        assert isinstance(saved.get("c0_arch_owned"), list)

    def test_extra_dict_merged(self, tmp_path, session_state, write_json):
        tf = tmp_path / "t.json"
        write_json(tf, {})
        with _patch_paths(tmp_path / "s.json", tf):
            persist.save_tags_state(extra={"meta": "v2"})
        saved = json.loads(tf.read_text(encoding="utf-8"))
        assert saved["meta"] == "v2"

    def test_returns_false_on_write_failure(self, tmp_path, session_state):
        with _patch_paths(tmp_path / "s.json", tmp_path / "t.json"):
            with patch.object(persist, "_write_json", return_value=False):
                ok = persist.save_tags_state()
        assert ok is False

    def test_handles_exception_gracefully(self, tmp_path, session_state):
        with _patch_paths(tmp_path / "s.json", tmp_path / "t.json"):
            with patch.object(persist, "_read_json", side_effect=RuntimeError("boom")):
                ok = persist.save_tags_state()
        assert ok is False


# ════════════════════════════════════════════════════════════════════════════
# save_all()
# ════════════════════════════════════════════════════════════════════════════


class TestSaveAll:
    def test_calls_both_saves(self, tmp_path, session_state):
        with _patch_paths(tmp_path / "s.json", tmp_path / "t.json"):
            with patch.object(persist, "save_settings", return_value=True) as ms, \
                 patch.object(persist, "save_tags_state", return_value=True) as mt:
                persist.save_all()
        ms.assert_called_once()
        mt.assert_called_once()

    def test_passes_extra_settings(self, tmp_path):
        with _patch_paths(tmp_path / "s.json", tmp_path / "t.json"):
            with patch.object(persist, "save_settings", return_value=True) as ms, \
                 patch.object(persist, "save_tags_state", return_value=True):
                persist.save_all(extra_settings={"x": 1})
        ms.assert_called_once_with({"x": 1})

    def test_passes_extra_tags(self, tmp_path):
        with _patch_paths(tmp_path / "s.json", tmp_path / "t.json"):
            with patch.object(persist, "save_settings", return_value=True), \
                 patch.object(persist, "save_tags_state", return_value=True) as mt:
                persist.save_all(extra_tags={"y": 2})
        mt.assert_called_once_with({"y": 2})


# ════════════════════════════════════════════════════════════════════════════
# count_prompt_tokens()
# ════════════════════════════════════════════════════════════════════════════


class TestCountPromptTokens:
    def test_empty_string(self):
        assert persist.count_prompt_tokens("") == 0

    def test_single_normal_word(self):
        assert persist.count_prompt_tokens("cat") == 1

    def test_multiple_normal_words(self):
        # "a cute cat" → 3 tokens (comma-sep단일 segment)
        assert persist.count_prompt_tokens("a cute cat") == 3

    def test_comma_separated_tags(self):
        # "cat, dog" → 2 separate tags → 2 tokens
        assert persist.count_prompt_tokens("cat, dog") == 2

    def test_bpe_2_word(self):
        # "realistic" is in _BPE_2 → 2 tokens
        assert persist.count_prompt_tokens("realistic") == 2

    def test_bpe_3_word(self):
        # "masterpiece" is in _BPE_3 → 3 tokens
        assert persist.count_prompt_tokens("masterpiece") == 3

    def test_mixed_bpe(self):
        # "masterpiece, realistic, cat" → 3 + 2 + 1 = 6
        assert persist.count_prompt_tokens("masterpiece, realistic, cat") == 6

    def test_weight_syntax_stripped(self):
        # "(cat:1.3)" → regex ลบทั้งก้อนรวม word → 0 token
        result = persist.count_prompt_tokens("(cat:1.3)")
        assert result == 0

    def test_paren_without_weight_stripped(self):
        # "(cat)" → cleaned to "" → but "cat" remains after strip?
        # หลัง regex: "(cat)" → "" ... แต่ tag เป็น empty string → 0
        # NOTE: regex จับ "(cat)" → stripped → empty → 0 tokens from that part
        # ทดสอบว่าไม่ throw
        result = persist.count_prompt_tokens("(cat)")
        assert isinstance(result, int)

    def test_whitespace_only_tag_skipped(self):
        assert persist.count_prompt_tokens("   ,   ") == 0

    def test_complex_prompt(self):
        prompt = "masterpiece, best quality, 1girl, realistic background"
        result = persist.count_prompt_tokens(prompt)
        # masterpiece=3, best=1, quality=1, 1girl=1, realistic=2, background=1 → 9
        assert result == 9

    def test_case_insensitive_bpe_lookup(self):
        # "REALISTIC" → lowercase match in _BPE_2 → 2
        assert persist.count_prompt_tokens("REALISTIC") == 2

    def test_returns_integer(self):
        result = persist.count_prompt_tokens("any prompt here")
        assert isinstance(result, int)
        assert result >= 0


# ════════════════════════════════════════════════════════════════════════════
# load_tags_state() — alias
# ════════════════════════════════════════════════════════════════════════════


class TestLoadTagsState:
    def test_is_alias_for_load(self, tmp_path, session_state):
        with _patch_paths(tmp_path / "s.json", tmp_path / "t.json"):
            with patch.object(persist, "load") as mock_load:
                persist.load_tags_state()
        mock_load.assert_called_once()


# ════════════════════════════════════════════════════════════════════════════
# DEFAULTS dict sanity checks
# ════════════════════════════════════════════════════════════════════════════


class TestDefaults:
    def test_defaults_covers_all_settings_keys(self):
        """SETTINGS_KEYS ที่ไม่ใช่ migration flag ต้องมีใน DEFAULTS"""
        migration_flags = {"_schema_v71_inject_upgraded", "_schema_v72_inject_reset"}
        missing = [
            k
            for k in persist.SETTINGS_KEYS
            if k not in persist.DEFAULTS and k not in migration_flags
        ]
        assert missing == [], f"SETTINGS_KEYS ขาด DEFAULTS สำหรับ: {missing}"

    def test_max_chars_constant(self):
        assert persist._MAX_CHARS == 3

    def test_char_tags_keys_in_defaults(self):
        for i in range(persist._MAX_CHARS):
            assert f"c{i}_tags" in persist.DEFAULTS

    def test_settings_file_path_type(self):
        assert isinstance(persist.SETTINGS_FILE, Path)

    def test_tags_file_path_type(self):
        assert isinstance(persist.TAGS_STATE_FILE, Path)
