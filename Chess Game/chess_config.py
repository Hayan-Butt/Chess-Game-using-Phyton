"""
chess_config.py  –  All constants, colours, layout, and font helpers.
"""
import os
import sys
import pygame

# ── DPI awareness (Windows – must happen before pygame.init) ──────
if sys.platform == "win32":
    try:
        import ctypes
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

# ── Window ────────────────────────────────────────────────────────
WIN_W  = 1020
WIN_H  = 680
FPS    = 60

# ── Board ─────────────────────────────────────────────────────────
SQ       = 72           # pixels per square
BOARD_PX = SQ * 8       # 576
BOARD_X  = 32           # left edge of board
BOARD_Y  = (WIN_H - BOARD_PX) // 2   # vertically centred = 52

# ── Right panel  (fixed layout, no dynamic calculation) ──────────
PANEL_X  = BOARD_X + BOARD_PX + 24   # 632
PANEL_W  = WIN_W - PANEL_X - 16      # 372
PANEL_Y  = BOARD_Y

# ── Panel internal layout constants ──────────────────────────────
PAD      = 12    # inner padding
ROW_H    = 22    # move-history row height

# ── Colour palette ────────────────────────────────────────────────
# Background / chrome
C_BG         = ( 24,  26,  32)
C_PANEL      = ( 32,  35,  44)
C_PANEL_LINE = ( 48,  52,  66)
C_BTN        = ( 44,  48,  62)
C_BTN_H      = ( 60,  65,  82)   # hover
C_BTN_ACT    = ( 36,  40,  54)   # pressed / active

# Board squares
C_LIGHT      = (240, 217, 181)
C_DARK       = (181, 136,  99)

# Highlights
C_SEL_L      = (246, 236, 130)
C_SEL_D      = (210, 196,  58)
C_LM_L       = (206, 210, 106)
C_LM_D       = (170, 164,  56)
C_CHECK_L    = (240, 110,  90)
C_CHECK_D    = (195,  60,  45)

# Text
C_TEXT       = (235, 235, 235)
C_SUBTEXT    = (170, 170, 175)
C_MUTED      = ( 95,  98, 112)

# Accent
C_GOLD       = (212, 175,  55)
C_GOLD_DIM   = (150, 120,  38)

# Status colours
C_TIME_WARN  = (220, 130,  40)
C_TIME_CRIT  = (205,  60,  60)
C_GREEN      = ( 72, 185, 110)

# ── Asset paths ───────────────────────────────────────────────────
DIR        = os.path.dirname(os.path.abspath(__file__))
PIECES_DIR = os.path.join(DIR, "assets", "pieces")
FONTS_DIR  = os.path.join(DIR, "assets", "fonts")
SOUNDS_DIR = os.path.join(DIR, "sounds")
ENGINE_DIR = os.path.join(DIR, "stockfish")

# ── Options ───────────────────────────────────────────────────────
TIME_OPTS = [1, 3, 5, 10, 15, 30]

# Difficulty presets – used by Engine.set_difficulty() and the menu.
# Each entry is exactly what gets sent to Stockfish.
DIFFICULTIES = {
    "Beginner": {
        "UCI_LimitStrength": "true",
        "UCI_Elo":            500,
        "Skill Level":        1,
        "depth":              2,       # very shallow search
        "movetime_ms":        2000,     # 2 s per move
        "multi_pv":           5,       # pick randomly from top-5
        "label":              "Beginner  (~500 ELO)",
    },
    "Intermediate": {
        "UCI_LimitStrength": "true",
        "UCI_Elo":            1500,
        "Skill Level":        10,
        "depth":              10,
        "movetime_ms":        1000,     # 1 s per move
        "multi_pv":           1,
        "label":              "Intermediate  (~1500 ELO)",
    },
    "Expert": {
        "UCI_LimitStrength": "false",
        "UCI_Elo":            3000,    # ignored when LimitStrength=false
        "Skill Level":        20,
        "depth":              18,
        "movetime_ms":        500,    # 0.5 s per move
        "multi_pv":           1,
        "label":              "Expert  (~2500+ ELO)",
    },
}
DIFFICULTY_NAMES = list(DIFFICULTIES.keys())   # ["Beginner", "Intermediate", "Expert"]

# ── Fonts ─────────────────────────────────────────────────────────
_F: dict[str, pygame.font.Font] = {}

def init_fonts():
    """
    Loads the first .ttf/.otf found in assets/fonts/.
    Place Inter, Manrope, or any clean sans-serif there.
    Falls back to pygame's built-in font if nothing is found.
    """
    custom = None
    if os.path.isdir(FONTS_DIR):
        for name in sorted(os.listdir(FONTS_DIR)):
            if name.lower().endswith((".ttf", ".otf")):
                custom = os.path.join(FONTS_DIR, name)
                break

    def f(size: int) -> pygame.font.Font:
        try:
            return pygame.font.Font(custom, size) if custom \
                   else pygame.font.SysFont("segoeui,sfpro,helvetica,arial", size)
        except Exception:
            return pygame.font.Font(None, size + 8)

    _F["title"]   = f(54)
    _F["sub"]     = f(16)
    _F["btn"]     = f(15)
    _F["label"]   = f(13)
    _F["clock"]   = f(28)
    _F["player"]  = f(14)
    _F["hist"]    = f(13)
    _F["over"]    = f(30)

def F(key: str) -> pygame.font.Font:
    """Return a font by key. Safe fallback if key missing."""
    return _F.get(key, pygame.font.Font(None, 22))