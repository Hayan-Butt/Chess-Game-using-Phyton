"""
chess_pieces.py  –  Piece image loader.

Loads PNG files from assets/pieces/ named:
  white_king.png  white_queen.png  white_rook.png
  white_bishop.png  white_knight.png  white_pawn.png
  black_king.png  black_queen.png  ...

All images are loaded and scaled ONCE at startup via preload_all().
Never rescaled during gameplay – no blurring or performance cost.
"""
import os
import pygame
import chess
from chess_config import PIECES_DIR, SQ

_TYPE_NAME = {
    chess.PAWN:   "pawn",
    chess.KNIGHT: "knight",
    chess.BISHOP: "bishop",
    chess.ROOK:   "rook",
    chess.QUEEN:  "queen",
    chess.KING:   "king",
}

# Piece size: 88 % of square so there's a small margin
_PIECE_SIZE = int(SQ * 0.88)

# Cache: (color, piece_type) -> Surface  (populated once)
_cache: dict[tuple, pygame.Surface] = {}

# Pre-scaled dragged piece (slightly larger for grab feel)
_drag_cache: dict[tuple, pygame.Surface] = {}
_DRAG_SIZE  = int(SQ * 0.96)


def preload_all():
    """Call once after pygame.init(). Loads every piece image into cache."""
    for color in (chess.WHITE, chess.BLACK):
        for pt in _TYPE_NAME:
            _load(color, pt)
            _load_drag(color, pt)


def _load(color: chess.Color, pt: int) -> pygame.Surface:
    key = (color, pt)
    if key in _cache:
        return _cache[key]

    c_name   = "white" if color == chess.WHITE else "black"
    filename = f"{c_name}_{_TYPE_NAME[pt]}.png"
    path     = os.path.join(PIECES_DIR, filename)

    surf = None
    if os.path.exists(path):
        try:
            raw  = pygame.image.load(path).convert_alpha()
            surf = pygame.transform.smoothscale(raw, (_PIECE_SIZE, _PIECE_SIZE))
        except Exception as e:
            print(f"[Pieces] Could not load {filename}: {e}")

    if surf is None:
        # Fallback: coloured square so the game is always playable
        surf = pygame.Surface((_PIECE_SIZE, _PIECE_SIZE), pygame.SRCALPHA)
        fill = (245, 245, 245, 220) if color == chess.WHITE else (30, 30, 30, 220)
        pygame.draw.rect(surf, fill, (0, 0, _PIECE_SIZE, _PIECE_SIZE), border_radius=4)
        pygame.draw.rect(surf, (120, 120, 120, 180), (0, 0, _PIECE_SIZE, _PIECE_SIZE), 2, border_radius=4)
        label = _TYPE_NAME[pt][0].upper()
        f = pygame.font.Font(None, _PIECE_SIZE - 4)
        tc = (30, 30, 30) if color == chess.WHITE else (220, 220, 220)
        ts = f.render(label, True, tc)
        surf.blit(ts, ts.get_rect(center=(_PIECE_SIZE // 2, _PIECE_SIZE // 2)))

    _cache[key] = surf
    return surf


def _load_drag(color: chess.Color, pt: int) -> pygame.Surface:
    key = (color, pt)
    if key in _drag_cache:
        return _drag_cache[key]
    base = _load(color, pt)
    dragged = pygame.transform.smoothscale(base, (_DRAG_SIZE, _DRAG_SIZE))
    _drag_cache[key] = dragged
    return dragged


def get(piece: chess.Piece) -> pygame.Surface:
    """Return the pre-scaled piece surface (normal size)."""
    return _load(piece.color, piece.piece_type)


def get_drag(piece: chess.Piece) -> pygame.Surface:
    """Return the slightly-larger drag surface."""
    return _load_drag(piece.color, piece.piece_type)