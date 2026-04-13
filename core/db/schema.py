# 📅 VERSION: 3.0.0
#
# หน้าที่: เก็บ DDL SQL และ constants ที่เกี่ยวกับ schema เท่านั้น
# ไม่มี logic, ไม่มี import หนัก

# ─── Schema Version ───────────────────────────────────────────────────────────
SCHEMA_VERSION = 3

# ─── Valid Field Values ────────────────────────────────────────────────────────
VALID_RATINGS = frozenset({"sfw", "nsfw", "mixed"})
VALID_GENDERS = frozenset({"all", "female", "male", "futa"})
VALID_MODES   = frozenset({"solo", "couple", "group", "all"})

# ─── Token Weight Constants ────────────────────────────────────────────────────
TOKEN_PRIMARY_WEIGHT = 1.0
TOKEN_WEIGHT_STEP    = 0.1
TOKEN_MIN_WEIGHT     = 0.5

# ─── DDL ──────────────────────────────────────────────────────────────────────
DDL = """
CREATE TABLE IF NOT EXISTS schema_version (
    version   INTEGER NOT NULL,
    upgraded  TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS categories (
    name        TEXT PRIMARY KEY,
    description TEXT NOT NULL DEFAULT '',
    rating      TEXT NOT NULL DEFAULT 'mixed'
);

CREATE TABLE IF NOT EXISTS tags (
    id             TEXT PRIMARY KEY,
    ui             TEXT NOT NULL DEFAULT '',
    prompt         TEXT NOT NULL,
    category       TEXT NOT NULL,
    subcategory    TEXT NOT NULL DEFAULT 'general',
    rating         TEXT NOT NULL DEFAULT 'sfw',
    gender         TEXT NOT NULL DEFAULT 'all',
    mode           TEXT NOT NULL DEFAULT 'all',
    deprecated     INTEGER NOT NULL DEFAULT 0,
    conflict_group TEXT DEFAULT NULL
);

-- [v2] tag_tokens: แยก prompt tokens ออกมาเพื่อ fast search + weight control
-- token_order=0 คือ primary token
CREATE TABLE IF NOT EXISTS tag_tokens (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    tag_id       TEXT    NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
    token        TEXT    NOT NULL,
    token_order  INTEGER NOT NULL DEFAULT 0,
    weight       REAL    NOT NULL DEFAULT 1.0
);

-- ─── Indexes ────────────────────────────────────────────────────────────────
CREATE INDEX IF NOT EXISTS idx_tags_cat_sub_dep   ON tags(category, subcategory, deprecated);
CREATE INDEX IF NOT EXISTS idx_tags_gender_dep    ON tags(gender, deprecated);
CREATE INDEX IF NOT EXISTS idx_tags_mode_dep      ON tags(mode, deprecated);
CREATE INDEX IF NOT EXISTS idx_tags_rating_dep    ON tags(rating, deprecated);
CREATE INDEX IF NOT EXISTS idx_tags_id_dep        ON tags(id, deprecated);
CREATE INDEX IF NOT EXISTS idx_tokens_text        ON tag_tokens(token);
CREATE INDEX IF NOT EXISTS idx_tokens_tag_order   ON tag_tokens(tag_id, token_order);
"""

# ─── Upgrade Scripts ───────────────────────────────────────────────────────────
# เพิ่ม migration ใหม่ตรงนี้เมื่อ schema เปลี่ยน
MIGRATIONS: dict[int, str] = {
    # version 3: เพิ่ม schema_version table (ถ้ายังไม่มี)
    3: """
        CREATE TABLE IF NOT EXISTS schema_version (
            version   INTEGER NOT NULL,
            upgraded  TEXT NOT NULL DEFAULT (datetime('now'))
        );
        INSERT OR IGNORE INTO schema_version (version) VALUES (3);
    """,
}
