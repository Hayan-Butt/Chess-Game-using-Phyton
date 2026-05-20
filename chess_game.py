"""
chess_game.py  –  Polished Chess Game
======================================
Run:  python chess_game.py

Stockfish setup
---------------
  1. Download from https://stockfishchess.org/download/
  2. Place binary at:
       stockfish/stockfish.exe   (Windows)
       stockfish/stockfish       (Mac / Linux)
  3. pip install pygame chess stockfish

Controls
--------
  Click to select + click to move  OR  drag and drop.
  ESC  →  back to menu
  R    →  restart with same settings
"""

import sys
import os
import time
import threading
import random

import pygame
import chess

from chess_config import *
from chess_pieces  import get, get_drag, preload_all


# ══════════════════════════════════════════════════════════════════
#  ENGINE  (Stockfish, threaded, real difficulty levels)
# ══════════════════════════════════════════════════════════════════
class Engine:
    """
    Wraps Stockfish with three genuinely different difficulty levels.

    Difficulty is applied via:
      • UCI_LimitStrength + UCI_Elo   – tells Stockfish to play weaker
      • Skill Level                   – internal error-injection (0–20)
      • depth                         – search depth cap
      • movetime_ms                   – thinking time per move
      • multi_pv (Beginner only)      – pick randomly from top-N moves

    Beginner also gets a small chance of choosing the 2nd or 3rd best
    candidate instead of the best, implemented in Python after the
    Stockfish call – this adds human-like inaccuracies on top of the
    engine's own weakening.
    """

    def __init__(self):
        self._sf      = None
        self._lock    = threading.Lock()
        self._cfg     = None   # currently active DIFFICULTIES entry
        self._try_init()

    # ── startup ──────────────────────────────────────────────────
    def _try_init(self):
        try:
            from stockfish import Stockfish
            import shutil
            path = shutil.which("stockfish")
            for p in (
                os.path.join(ENGINE_DIR, "stockfish.exe"),
                os.path.join(ENGINE_DIR, "stockfish"),
                "/usr/games/stockfish",
                "/usr/local/bin/stockfish",
                "/opt/homebrew/bin/stockfish",
            ):
                if os.path.exists(p):
                    path = p
                    break
            if path:
                # Start with NO depth/hash locked in – set_difficulty does that.
                self._sf = Stockfish(
                    path=path,
                    parameters={"Threads": 2, "Hash": 128},
                )
                print(f"[Engine] Stockfish ready → {path}")
            else:
                print("[Engine] Stockfish not found – AI plays random moves.")
                print("         Place binary in:  stockfish/stockfish[.exe]")
        except Exception as e:
            print(f"[Engine] Init failed: {e}")

    # ── difficulty ───────────────────────────────────────────────
    def set_difficulty(self, name: str):
        """
        Apply a difficulty preset from DIFFICULTIES.
        Call this once when the game starts (or difficulty changes).
        """
        cfg = DIFFICULTIES.get(name)
        if cfg is None:
            print(f"[Engine] Unknown difficulty '{name}', using Intermediate.")
            cfg = DIFFICULTIES["Intermediate"]
        self._cfg = cfg

        print(f"[AI] Difficulty : {name}")
        print(f"[AI] ELO        : {cfg['UCI_Elo']}")
        print(f"[AI] Skill Lvl  : {cfg['Skill Level']}")
        print(f"[AI] Depth      : {cfg['depth']}")
        print(f"[AI] Move time  : {cfg['movetime_ms']} ms")

        if not self._sf:
            return

        with self._lock:
            try:
                self._sf.update_engine_parameters({
                    "UCI_LimitStrength": cfg["UCI_LimitStrength"],
                    "UCI_Elo":           cfg["UCI_Elo"],
                    "Skill Level":       cfg["Skill Level"],
                })
            except Exception as e:
                print(f"[Engine] set_difficulty error: {e}")

    # ── move selection ───────────────────────────────────────────
    def best_move(self, board: chess.Board):
        legal = list(board.legal_moves)
        if not legal:
            return None
        if not self._sf or self._cfg is None:
            return random.choice(legal)

        cfg   = self._cfg
        depth = cfg["depth"]
        mtime = cfg["movetime_ms"]
        mpv   = cfg["multi_pv"]   # 1 for Intermediate/Expert, 5 for Beginner

        with self._lock:
            try:
                self._sf.set_depth(depth)
                self._sf.set_fen_position(board.fen())

                if mpv > 1:
                    # Beginner: get top-N candidates and pick non-deterministically
                    candidates = self._sf.get_top_moves(mpv)
                    move = self._pick_beginner_move(candidates, legal)
                else:
                    # Intermediate / Expert: straight best move with time limit
                    uci = self._sf.get_best_move_time(mtime)
                    if uci:
                        move = chess.Move.from_uci(uci)
                    else:
                        move = random.choice(legal)

                return move if move in legal else random.choice(legal)

            except Exception as e:
                print(f"[Engine] best_move error: {e}")
                return random.choice(legal)

    def _pick_beginner_move(self, candidates: list, legal: list) -> chess.Move:
        """
        Given Stockfish's top-N candidates, pick one with a bias toward
        weaker moves – simulating a beginner who misses the best option.

        Probability weights (index 0 = best):
          0 → 40 %   (sometimes plays well)
          1 → 30 %
          2 → 20 %
          3 → 7  %
          4 → 3  %   (occasionally plays the worst of the candidates)
        """
        weights = [40, 30, 20, 7, 3]

        valid = []
        for i, c in enumerate(candidates):
            try:
                m = chess.Move.from_uci(c["Move"])
                if m in legal:
                    valid.append((m, weights[i] if i < len(weights) else 2))
            except Exception:
                continue

        if not valid:
            return random.choice(legal)

        moves, wts = zip(*valid)
        return random.choices(moves, weights=wts, k=1)[0]


# ══════════════════════════════════════════════════════════════════
#  SOUND
# ══════════════════════════════════════════════════════════════════
class Sounds:
    def __init__(self):
        self._s: dict[str, pygame.mixer.Sound] = {}
        if not pygame.mixer.get_init():
            return
        for name in ("move", "capture", "check", "castle", "game_end"):
            p = os.path.join(SOUNDS_DIR, f"{name}.wav")
            if os.path.exists(p):
                try:
                    self._s[name] = pygame.mixer.Sound(p)
                except Exception:
                    pass

    def play(self, name: str):
        if name in self._s:
            self._s[name].play()

    def for_move(self, board: chess.Board, move: chess.Move):
        if board.is_castling(move):
            self.play("castle")
        elif board.is_capture(move):
            self.play("capture")
        else:
            self.play("move")


# ══════════════════════════════════════════════════════════════════
#  PIECE ANIMATION  –  smooth ease-out glide
# ══════════════════════════════════════════════════════════════════
class Anim:
    DURATION = 0.14   # seconds – fast and snappy

    def __init__(self, piece: chess.Piece,
                 from_sq: chess.Square, to_sq: chess.Square):
        self.piece   = piece
        self.from_sq = from_sq
        self.to_sq   = to_sq
        self._t0     = time.time()
        # Pre-compute pixel positions (top-left of square)
        self.fx, self.fy = sq_px(from_sq)
        self.tx, self.ty = sq_px(to_sq)

    @property
    def done(self) -> bool:
        return time.time() - self._t0 >= self.DURATION

    def current_px(self) -> tuple[float, float]:
        """Returns the animated top-left position (ease-out cubic)."""
        t = min(1.0, (time.time() - self._t0) / self.DURATION)
        t = 1 - (1 - t) ** 3   # ease-out cubic
        return self.fx + (self.tx - self.fx) * t, \
               self.fy + (self.ty - self.fy) * t


# ══════════════════════════════════════════════════════════════════
#  COORDINATE HELPERS
# ══════════════════════════════════════════════════════════════════
def sq_px(sq: chess.Square) -> tuple[int, int]:
    """Top-left pixel of a square (white POV)."""
    col = chess.square_file(sq)
    row = 7 - chess.square_rank(sq)
    return BOARD_X + col * SQ, BOARD_Y + row * SQ

def px_sq(x: int, y: int):
    """Pixel → chess square, or None if off-board."""
    col = (x - BOARD_X) // SQ
    row = (y - BOARD_Y) // SQ
    if 0 <= col < 8 and 0 <= row < 8:
        return chess.square(col, 7 - row)
    return None

def fmt_time(s: float) -> str:
    s = max(0, int(s))
    return f"{s // 60:02d}:{s % 60:02d}"


# ══════════════════════════════════════════════════════════════════
#  DRAWING PRIMITIVES
# ══════════════════════════════════════════════════════════════════
def draw_rect(surf, color, rect, radius=8):
    pygame.draw.rect(surf, color, rect, border_radius=radius)

def draw_rect_border(surf, color, rect, width, radius=8):
    pygame.draw.rect(surf, color, rect, width, border_radius=radius)

def lerp_color(a, b, t):
    return (
        int(a[0] + (b[0] - a[0]) * t),
        int(a[1] + (b[1] - a[1]) * t),
        int(a[2] + (b[2] - a[2]) * t),
    )

def blit_text(surf, text, fkey, color, x=None, y=None, cx=None, cy=None,
              max_w=None):
    """Render text and blit it. Clips to max_w if given."""
    s = F(fkey).render(str(text), True, color)
    if max_w and s.get_width() > max_w:
        # Clip the surface so text never overflows its container
        clipped = pygame.Surface((max_w, s.get_height()), pygame.SRCALPHA)
        clipped.blit(s, (0, 0))
        s = clipped
    if cx is not None:
        r = s.get_rect(center=(cx, cy))
    else:
        r = s.get_rect(topleft=(x, y))
    surf.blit(s, r)

def draw_shadow_rect(surf, rect, radius=8, alpha=55):
    """Subtle drop shadow behind a rounded rect."""
    w, h = rect.width + 8, rect.height + 8
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.rect(s, (0, 0, 0, alpha), (0, 0, w, h), border_radius=radius + 2)
    surf.blit(s, (rect.x - 4, rect.y + 2))


# ══════════════════════════════════════════════════════════════════
#  BUTTON  –  clean, minimal, animated
# ══════════════════════════════════════════════════════════════════
class Button:
    def __init__(self, x, y, w, h, label,
                 base=None, hover=None, text_col=None,
                 fkey="btn", radius=8):
        self.rect      = pygame.Rect(x, y, w, h)
        self.label     = label
        self.base      = base  or C_BTN
        self.hover_col = hover or C_BTN_H
        self.text_col  = text_col or C_TEXT
        self.fkey      = fkey
        self.radius    = radius
        self._t        = 0.0   # 0 = normal, 1 = fully hovered

    def update(self, dt: float, mx: int, my: int):
        target = 1.0 if self.rect.collidepoint(mx, my) else 0.0
        # Fast in (0.12s), fast out (0.12s)
        speed  = 8.0
        if target > self._t:
            self._t = min(1.0, self._t + dt * speed)
        else:
            self._t = max(0.0, self._t - dt * speed)

    def hovered(self, mx: int, my: int) -> bool:
        return self.rect.collidepoint(mx, my)

    def draw(self, surf):
        col = lerp_color(self.base, self.hover_col, self._t)
        draw_shadow_rect(surf, self.rect, self.radius, alpha=40)
        draw_rect(surf, col, self.rect, self.radius)
        # Subtle top highlight line
        hi = pygame.Surface((self.rect.w - 4, 1), pygame.SRCALPHA)
        hi.fill((255, 255, 255, int(25 + 20 * self._t)))
        surf.blit(hi, (self.rect.x + 2, self.rect.y + 1))
        # Border – slightly brighter on hover
        border_alpha = int(40 + 60 * self._t)
        border_surf  = pygame.Surface((self.rect.w, self.rect.h), pygame.SRCALPHA)
        pygame.draw.rect(border_surf, (255, 255, 255, border_alpha),
                         (0, 0, self.rect.w, self.rect.h), 1, border_radius=self.radius)
        surf.blit(border_surf, self.rect.topleft)
        # Label
        blit_text(surf, self.label, self.fkey, self.text_col,
                  cx=self.rect.centerx, cy=self.rect.centery)


# ══════════════════════════════════════════════════════════════════
#  MOVE-INDICATOR SURFACES  (created once)
# ══════════════════════════════════════════════════════════════════
def _make_dot() -> pygame.Surface:
    """Small dark translucent circle for empty valid-move squares."""
    s = pygame.Surface((SQ, SQ), pygame.SRCALPHA)
    r = SQ // 7
    pygame.draw.circle(s, (0, 0, 0, 68), (SQ // 2, SQ // 2), r)
    return s

def _make_ring() -> pygame.Surface:
    """Hollow ring for squares occupied by capturable pieces."""
    s = pygame.Surface((SQ, SQ), pygame.SRCALPHA)
    pygame.draw.circle(s, (0, 0, 0, 72), (SQ // 2, SQ // 2), SQ // 2 - 2, 5)
    return s


# ══════════════════════════════════════════════════════════════════
#  BOARD RENDERING
# ══════════════════════════════════════════════════════════════════
class BoardRenderer:
    def __init__(self):
        self._dot  = _make_dot()
        self._ring = _make_ring()

    # ── squares + highlights ──────────────────────────────────────
    def draw_squares(self, surf, board: chess.Board,
                     selected, valid_moves, last_move):
        targets  = {m.to_square for m in valid_moves}
        lm_set   = {last_move.from_square, last_move.to_square} if last_move else set()
        in_check = board.is_check()
        king_sq  = board.king(board.turn) if in_check else None

        for sq in chess.SQUARES:
            col  = chess.square_file(sq)
            row  = 7 - chess.square_rank(sq)
            rect = pygame.Rect(BOARD_X + col * SQ, BOARD_Y + row * SQ, SQ, SQ)
            light = (col + row) % 2 == 0

            if sq == king_sq:
                c = C_CHECK_L if light else C_CHECK_D
            elif sq in lm_set:
                c = C_LM_L   if light else C_LM_D
            elif sq == selected:
                c = C_SEL_L  if light else C_SEL_D
            else:
                c = C_LIGHT  if light else C_DARK

            pygame.draw.rect(surf, c, rect)

            if sq in targets:
                if board.piece_at(sq):
                    surf.blit(self._ring, rect.topleft)
                else:
                    surf.blit(self._dot,  rect.topleft)

    # ── coordinate labels ─────────────────────────────────────────
    def draw_labels(self, surf):
        for i in range(8):
            # Rank numbers on left edge of board
            sq_light = (7 - i) % 2 == 1   # a8 corner is dark
            fc = C_LIGHT if sq_light else C_DARK
            rs = F("label").render(str(8 - i), True, fc)
            surf.blit(rs, (BOARD_X + 3, BOARD_Y + i * SQ + 4))

            # File letters on bottom edge
            sq_light2 = i % 2 == 0
            fc2 = C_DARK if sq_light2 else C_LIGHT
            fs  = F("label").render("abcdefgh"[i], True, fc2)
            surf.blit(fs, (BOARD_X + i * SQ + SQ - fs.get_width() - 4,
                           BOARD_Y + BOARD_PX - fs.get_height() - 3))

    # ── static pieces  (skip drag source and anim source) ─────────
    def draw_pieces(self, surf, board: chess.Board,
                    skip_sq=None, anim: "Anim | None" = None):
        """
        Draws all pieces.
        skip_sq  : the square being dragged – don't render it here.
        anim     : if active, skip the source square (piece is mid-flight).
        """
        anim_from = anim.from_sq if (anim and not anim.done) else None

        for sq in chess.SQUARES:
            if sq == skip_sq:
                continue    # rendered under cursor
            if sq == anim_from:
                continue    # rendered by draw_anim
            piece = board.piece_at(sq)
            if piece is None:
                continue
            img    = get(piece)
            px, py = sq_px(sq)
            ox     = (SQ - img.get_width())  // 2
            oy     = (SQ - img.get_height()) // 2
            surf.blit(img, (px + ox, py + oy))

    # ── animated piece ─────────────────────────────────────────────
    def draw_anim(self, surf, anim: "Anim"):
        if anim.done:
            return
        img    = get(anim.piece)
        ax, ay = anim.current_px()
        ox     = (SQ - img.get_width())  // 2
        oy     = (SQ - img.get_height()) // 2
        surf.blit(img, (int(ax) + ox, int(ay) + oy))

    # ── board border ──────────────────────────────────────────────
    def draw_border(self, surf):
        r = pygame.Rect(BOARD_X - 2, BOARD_Y - 2, BOARD_PX + 4, BOARD_PX + 4)
        draw_shadow_rect(surf, r, radius=4, alpha=70)
        draw_rect_border(surf, (55, 38, 18), r, 2, radius=2)


# ══════════════════════════════════════════════════════════════════
#  SIDE PANEL
# ══════════════════════════════════════════════════════════════════
class Panel:
    """
    Fixed-layout side panel.  All y-positions are calculated once
    from the panel height so nothing ever overlaps.

    Layout (top to bottom):
      PAD
      Black player row        32 px
      PAD/2
      Move history            fills remaining space minus bottom section
      PAD/2
      AI status line          16 px
      PAD/2
      White player row        32 px
      PAD
      Button 1                36 px
      GAP                     8 px
      Button 2                36 px
      PAD
    """
    BTN_H   = 36
    BTN_GAP = 8
    ROW_H   = 32   # player row height

    def __init__(self):
        # Calculate fixed y positions
        ph = BOARD_PX          # panel height = board height

        # Work from bottom up
        bottom    = PANEL_Y + ph
        self.y_b2 = bottom - PAD - self.BTN_H
        self.y_b1 = self.y_b2 - self.BTN_GAP - self.BTN_H
        self.y_wp = self.y_b1 - PAD - self.ROW_H   # white player row
        self.y_ai = self.y_wp - PAD - 16             # AI status
        self.y_hi = PANEL_Y + PAD + self.ROW_H + PAD // 2   # history top
        self.hi_h = self.y_ai - PAD // 2 - self.y_hi         # history height
        self.y_bp = PANEL_Y + PAD                             # black player row

        # Buttons (x, y, w, h)
        bx = PANEL_X + PAD
        bw = PANEL_W - PAD * 2
        self.btn_menu    = Button(bx, self.y_b1, bw, self.BTN_H, "← Menu")
        self.btn_restart = Button(bx, self.y_b2, bw, self.BTN_H, "New Game",
                                  base=(38, 55, 38), text_col=C_GOLD)

    def draw(self, surf, board, history, time_left,
             vs_ai, ai_busy, game_over, result_str,
             white_name, black_name,
             captured_w, captured_b,
             mx, my, dt):

        px, pw = PANEL_X, PANEL_W
        ph     = BOARD_PX
        py     = BOARD_Y

        # Panel background
        panel_rect = pygame.Rect(px, py, pw, ph)
        draw_shadow_rect(surf, panel_rect, radius=10, alpha=50)
        draw_rect(surf, C_PANEL, panel_rect, radius=10)
        draw_rect_border(surf, C_PANEL_LINE, panel_rect, 1, radius=10)

        # ── Black player ──────────────────────────────────────────
        active_b = board.turn == chess.BLACK and not game_over
        self._player_row(surf, black_name, time_left[1], active_b,
                         captured_b, px, self.y_bp, pw)

        # ── Move history ──────────────────────────────────────────
        self._move_history(surf, history, px, self.y_hi, pw, self.hi_h)

        # ── AI status ─────────────────────────────────────────────
        if vs_ai and ai_busy:
            blit_text(surf, "AI is thinking…", "label", C_GOLD,
                      cx=px + pw // 2, cy=self.y_ai + 8)

        # ── White player ──────────────────────────────────────────
        active_w = board.turn == chess.WHITE and not game_over
        self._player_row(surf, white_name, time_left[0], active_w,
                         captured_w, px, self.y_wp, pw)

        # ── Buttons ───────────────────────────────────────────────
        for btn in (self.btn_menu, self.btn_restart):
            btn.update(dt, mx, my)
            btn.draw(surf)

        # ── Game-over overlay ─────────────────────────────────────
        if game_over and result_str:
            self._gameover(surf, result_str)

    # ── player row ───────────────────────────────────────────────
    def _player_row(self, surf, name, secs, active, captured_str,
                    px, y, pw):
        inner_x = px + PAD
        inner_w = pw - PAD * 2

        # Active indicator: accent line on left
        if active:
            pygame.draw.rect(surf, C_GOLD,
                             (px + 4, y + 2, 3, self.ROW_H - 4),
                             border_radius=2)

        # Name  (left side, clipped so it doesn't hit clock)
        name_max = inner_w - 90
        blit_text(surf, name, "player",
                  C_TEXT if active else C_SUBTEXT,
                  x=inner_x + 8, y=y + 4, max_w=name_max)

        # Captured pieces below name
        if captured_str:
            blit_text(surf, captured_str, "label", C_MUTED,
                      x=inner_x + 8, y=y + 18, max_w=name_max)

        # Clock (right-aligned)
        secs_clamped = max(0, secs)
        t_col = C_TIME_CRIT if secs_clamped < 10 \
           else C_TIME_WARN  if secs_clamped < 30 \
           else (C_TEXT if active else C_SUBTEXT)
        clk_str = fmt_time(secs_clamped)
        clk_s   = F("clock").render(clk_str, True, t_col)
        clk_x   = px + pw - PAD - clk_s.get_width()
        clk_y   = y + (self.ROW_H - clk_s.get_height()) // 2
        surf.blit(clk_s, (clk_x, clk_y))

    # ── move history ─────────────────────────────────────────────
    def _move_history(self, surf, history, px, y, pw, h):
        # Background
        box = pygame.Rect(px + PAD, y, pw - PAD * 2, h)
        pygame.draw.rect(surf, (20, 22, 28), box, border_radius=6)
        draw_rect_border(surf, C_PANEL_LINE, box, 1, radius=6)

        rh       = ROW_H          # row height from config
        inner_x  = box.x + 6
        inner_w  = box.width - 12
        max_rows = max(1, (h - 8) // rh)

        # Pair moves: (num, white_san, black_san)
        pairs = []
        for i in range(0, len(history), 2):
            pairs.append((
                i // 2 + 1,
                history[i],
                history[i + 1] if i + 1 < len(history) else "",
            ))

        # Show only the most recent rows that fit
        visible = pairs[-max_rows:]

        col1_w = 24    # move number column
        col2_w = (inner_w - col1_w) // 2 - 4   # white move column
        col3_x = inner_x + col1_w + col2_w + 8  # black move x

        for idx, (num, wm, bm) in enumerate(visible):
            ry = y + 5 + idx * rh

            # Alternating subtle row tint
            if idx % 2 == 0:
                tint = pygame.Surface((inner_w, rh - 1), pygame.SRCALPHA)
                tint.fill((255, 255, 255, 8))
                surf.blit(tint, (inner_x, ry))

            blit_text(surf, f"{num}.", "hist", C_MUTED,
                      x=inner_x, y=ry + 3)
            blit_text(surf, wm, "hist", C_TEXT,
                      x=inner_x + col1_w, y=ry + 3, max_w=col2_w)
            blit_text(surf, bm, "hist", C_SUBTEXT,
                      x=col3_x, y=ry + 3, max_w=col2_w)

    # ── game over overlay ────────────────────────────────────────
    def _gameover(self, surf, result_str):
        # Dark overlay across the whole board
        ov = pygame.Surface((BOARD_PX, BOARD_PX), pygame.SRCALPHA)
        ov.fill((12, 14, 18, 190))
        surf.blit(ov, (BOARD_X, BOARD_Y))

        # Card
        cw, ch = 460, 80
        cx = BOARD_X + BOARD_PX // 2
        cy = BOARD_Y + BOARD_PX // 2
        card = pygame.Rect(cx - cw // 2, cy - ch // 2, cw, ch)
        draw_shadow_rect(surf, card, radius=10, alpha=100)
        draw_rect(surf, (26, 28, 36), card, radius=10)
        draw_rect_border(surf, C_GOLD, card, 1, radius=10)

        blit_text(surf, result_str, "over", C_GOLD,
                  cx=cx, cy=cy - 10)
        blit_text(surf, "ESC → Menu  ·  R → Restart", "label", C_SUBTEXT,
                  cx=cx, cy=cy + 24)


# ══════════════════════════════════════════════════════════════════
#  MENU
# ══════════════════════════════════════════════════════════════════
def run_menu(screen: pygame.Surface, engine: Engine):
    """
    Returns a settings dict  {"minutes": int, "vs_ai": bool, "difficulty": str}
    or None if the user quits.
    """
    clock = pygame.time.Clock()
    state = {"minutes": 10, "vs_ai": True, "difficulty": "Intermediate"}

    cx = WIN_W // 2

    # ── Time buttons ─────────────────────────────────────────────
    t_bw, t_bh, t_gap = 66, 36, 6
    t_total  = len(TIME_OPTS) * t_bw + (len(TIME_OPTS) - 1) * t_gap
    t_x0     = cx - t_total // 2
    time_btns = [
        Button(t_x0 + i * (t_bw + t_gap), 288, t_bw, t_bh, str(v))
        for i, v in enumerate(TIME_OPTS)
    ]

    # ── Mode buttons ─────────────────────────────────────────────
    mode_btns = [
        Button(cx - 128, 358, 120, 36, "vs AI"),
        Button(cx +   8, 358, 120, 36, "2 Player"),
    ]

    # ── Difficulty buttons (3 levels, wider to fit labels) ───────
    DIFF_LABELS = {
        "Beginner":     "Beginner",
        "Intermediate": "Intermediate",
        "Expert":       "Expert",
    }
    d_bw, d_bh, d_gap = 130, 40, 10
    d_total = len(DIFFICULTY_NAMES) * d_bw + (len(DIFFICULTY_NAMES) - 1) * d_gap
    d_x0    = cx - d_total // 2
    diff_btns = [
        Button(d_x0 + i * (d_bw + d_gap), 428, d_bw, d_bh, DIFF_LABELS[name])
        for i, name in enumerate(DIFFICULTY_NAMES)
    ]

    # Difficulty sub-labels (ELO hint drawn below buttons)
    DIFF_HINTS = {
        "Beginner":     "~500 ELO",
        "Intermediate": "~1500 ELO",
        "Expert":       "~2500+ ELO",
    }

    # ── Start button ─────────────────────────────────────────────
    start_btn = Button(cx - 110, 510, 220, 46, "Start Game",
                       base=(42, 65, 42), text_col=C_GOLD,
                       fkey="btn", radius=10)

    all_btns = time_btns + mode_btns + diff_btns + [start_btn]

    # Pre-build checker surface (once, not every frame)
    sq_   = 48
    checker = pygame.Surface((sq_, sq_), pygame.SRCALPHA)
    checker.fill((255, 255, 255, 5))

    while True:
        dt     = clock.tick(FPS) / 1000.0
        mx, my = pygame.mouse.get_pos()

        clicked = False
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return None
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    return None
                if event.key == pygame.K_RETURN:
                    return state
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                clicked = True

        for btn in all_btns:
            btn.update(dt, mx, my)

        if clicked:
            for i, btn in enumerate(time_btns):
                if btn.hovered(mx, my):
                    state["minutes"] = TIME_OPTS[i]

            for i, btn in enumerate(mode_btns):
                if btn.hovered(mx, my):
                    state["vs_ai"] = (i == 0)

            for i, name in enumerate(DIFFICULTY_NAMES):
                if diff_btns[i].hovered(mx, my):
                    state["difficulty"] = name

            if start_btn.hovered(mx, my):
                return state

        # ── Draw ────────────────────────────────────────────────
        screen.fill(C_BG)

        # Subtle checker background
        for row in range(WIN_H // sq_ + 1):
            for col in range(WIN_W // sq_ + 1):
                if (row + col) % 2 == 0:
                    screen.blit(checker, (col * sq_, row * sq_))

        # Title
        blit_text(screen, "Chess", "title", C_GOLD, cx=cx, cy=88)
        blit_text(screen, "Coded by Hayan Butt", "sub", C_MUTED, cx=cx, cy=130)

        pygame.draw.line(screen, C_PANEL_LINE,
                         (cx - 200, 152), (cx + 200, 152))

        # Time
        blit_text(screen, "TIME CONTROL", "label", C_MUTED, cx=cx, cy=268)
        for i, btn in enumerate(time_btns):
            sel           = TIME_OPTS[i] == state["minutes"]
            btn.base      = (38, 58, 38) if sel else C_BTN
            btn.text_col  = C_GOLD       if sel else C_TEXT
            btn.draw(screen)

        # Mode
        blit_text(screen, "GAME MODE", "label", C_MUTED, cx=cx, cy=338)
        for i, btn in enumerate(mode_btns):
            sel           = state["vs_ai"] == (i == 0)
            btn.base      = (38, 48, 72) if sel else C_BTN
            btn.text_col  = C_GOLD       if sel else C_TEXT
            btn.draw(screen)

        # Difficulty (only when vs AI)
        if state["vs_ai"]:
            blit_text(screen, "AI DIFFICULTY", "label", C_MUTED, cx=cx, cy=408)
            for i, name in enumerate(DIFFICULTY_NAMES):
                sel           = state["difficulty"] == name
                diff_btns[i].base     = (64, 44, 30) if sel else C_BTN
                diff_btns[i].text_col = C_GOLD       if sel else C_TEXT
                diff_btns[i].draw(screen)
                # ELO hint below each button
                hint_col = C_GOLD_DIM if sel else C_MUTED
                blit_text(screen, DIFF_HINTS[name], "label", hint_col,
                          cx=diff_btns[i].rect.centerx,
                          cy=diff_btns[i].rect.bottom + 10)

        start_btn.draw(screen)

        pygame.display.flip()


# ══════════════════════════════════════════════════════════════════
#  GAME
# ══════════════════════════════════════════════════════════════════
def run_game(screen: pygame.Surface, settings: dict, engine: Engine) -> str:
    """
    Main game loop. Returns "menu", "new_game", or "quit".

    Piece movement state machine
    ----------------------------
    Three independent states that never conflict:

    1. selected / valid_moves  →  click-to-move selection highlight
    2. drag_sq / drag_pos      →  piece is physically being dragged
    3. anim                    →  piece is gliding to destination

    When dragging:
      - drag_sq is set on MOUSEBUTTONDOWN
      - drag_pos follows MOUSEMOTION
      - draw_pieces() skips drag_sq (it renders under cursor instead)
      - on MOUSEBUTTONUP we either commit the move or snap back

    When animating:
      - anim holds from_sq, to_sq, and piece
      - draw_pieces() skips anim.from_sq (it renders the gliding piece)
      - board state is already updated; anim is purely cosmetic

    These two states are mutually exclusive – a drag never starts
    during an animation, and an animation only starts after a move
    is committed (board already updated).
    """
    clock   = pygame.time.Clock()
    board   = chess.Board()
    sounds  = Sounds()
    brd     = BoardRenderer()
    panel   = Panel()

    vs_ai       = settings["vs_ai"]
    ai_color    = chess.BLACK
    white_name  = "You"
    black_name  = "AI" if vs_ai else "You"

    time_left   = [settings["minutes"] * 60.0,
                   settings["minutes"] * 60.0]

    ai_busy     = False
    ai_result   = None

    # Interaction state
    selected    = None    # chess.Square | None
    valid_moves = []      # list[chess.Move]
    last_move   = None    # chess.Move | None  (for highlighting)
    drag_sq     = None    # chess.Square | None
    drag_pos    = (0, 0)  # current cursor position while dragging
    anim        = None    # Anim | None

    history       = []    # list of SAN strings
    captured_w    = []    # symbols of pieces White captured
    captured_b    = []
    game_over     = False
    result_str    = ""

    _SYM = {chess.PAWN:"p", chess.KNIGHT:"n", chess.BISHOP:"b",
            chess.ROOK:"r", chess.QUEEN:"q"}

    # ── helpers ──────────────────────────────────────────────────
    def human_turn() -> bool:
        if game_over:           return False
        if vs_ai and board.turn == ai_color: return False
        if ai_busy:             return False
        if anim and not anim.done: return False
        return True

    def start_anim(piece, from_sq, to_sq):
        nonlocal anim
        anim = Anim(piece, from_sq, to_sq)

    def push(move: chess.Move):
        nonlocal last_move, game_over, result_str
        nonlocal selected, valid_moves

        piece    = board.piece_at(move.from_square)
        captured = board.piece_at(move.to_square)

        # Track captured pieces
        if captured:
            sym = _SYM.get(captured.piece_type, "")
            if captured.color == chess.BLACK:
                captured_w.append(sym)
            else:
                captured_b.append(sym)

        sounds.for_move(board, move)
        san = board.san(move)
        history.append(san)

        # Start cosmetic animation BEFORE pushing board state
        if piece:
            start_anim(piece, move.from_square, move.to_square)

        board.push(move)
        last_move   = move
        selected    = None
        valid_moves = []

        if board.is_checkmate():
            winner     = "Black" if board.turn == chess.WHITE else "White"
            result_str = f"Checkmate – {winner} wins!"
            game_over  = True
            sounds.play("game_end")
        elif board.is_stalemate():
            result_str = "Stalemate – Draw"
            game_over  = True
        elif board.is_insufficient_material():
            result_str = "Draw – Insufficient material"
            game_over  = True
        elif board.is_fifty_moves():
            result_str = "Draw – 50-move rule"
            game_over  = True
        elif board.is_repetition(3):
            result_str = "Draw – Threefold repetition"
            game_over  = True
        elif board.is_check():
            sounds.play("check")

    def try_move(from_sq, to_sq) -> bool:
        """Attempt a move. Returns True on success."""
        candidates = [m for m in board.legal_moves
                      if m.from_square == from_sq and m.to_square == to_sq]
        if not candidates:
            return False
        move = candidates[0]
        # Auto-promote to queen
        piece = board.piece_at(from_sq)
        if piece and piece.piece_type == chess.PAWN:
            rank = chess.square_rank(to_sq)
            if (piece.color == chess.WHITE and rank == 7) or \
               (piece.color == chess.BLACK and rank == 0):
                promo = chess.Move(from_sq, to_sq, promotion=chess.QUEEN)
                if promo in board.legal_moves:
                    move = promo
        push(move)
        return True

    def start_ai():
        nonlocal ai_busy, ai_result
        ai_busy  = True
        ai_result = None
        bc = board.copy()
        def _work():
            nonlocal ai_result, ai_busy
            ai_result = engine.best_move(bc)
            ai_busy   = False
        threading.Thread(target=_work, daemon=True).start()

    # ── main loop ────────────────────────────────────────────────
    while True:
        dt     = clock.tick(FPS) / 1000.0
        mx, my = pygame.mouse.get_pos()

        # ── Timer ─────────────────────────────────────────────
        if not game_over:
            idx = 0 if board.turn == chess.WHITE else 1
            time_left[idx] -= dt
            if time_left[idx] <= 0:
                time_left[idx] = 0
                winner = "Black" if idx == 0 else "White"
                result_str = f"{winner} wins on time!"
                game_over  = True

        # ── AI ────────────────────────────────────────────────
        if vs_ai and not game_over:
            # Apply result
            if not ai_busy and ai_result is not None:
                mv        = ai_result
                ai_result = None
                if mv in board.legal_moves:
                    push(mv)

            # Trigger thinking (wait for anim to finish)
            elif (not ai_busy and ai_result is None
                  and board.turn == ai_color
                  and (anim is None or anim.done)):
                start_ai()

        # ── Events ───────────────────────────────────────────
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return "quit"
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE: return "menu"
                if event.key == pygame.K_r:      return "new_game"

            # MOUSEDOWN – select or begin drag
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if not human_turn():
                    continue
                sq = px_sq(mx, my)
                if sq is None:
                    # Click on panel buttons handled after loop
                    continue

                if selected is not None:
                    valid_targets = {m.to_square for m in valid_moves}
                    if sq in valid_targets:
                        # Click-to-move: commit immediately
                        try_move(selected, sq)
                        drag_sq = None
                        continue
                    # else fall through to re-select or clear

                # Select a piece of the right colour
                piece = board.piece_at(sq)
                if piece and piece.color == board.turn:
                    selected    = sq
                    valid_moves = [m for m in board.legal_moves
                                   if m.from_square == sq]
                    drag_sq     = sq
                    drag_pos    = (mx, my)
                else:
                    selected    = None
                    valid_moves = []
                    drag_sq     = None

            # MOUSEMOTION – update drag cursor position
            if event.type == pygame.MOUSEMOTION:
                if drag_sq is not None:
                    drag_pos = (mx, my)

            # MOUSEBUTTONUP – drop piece or snap back
            if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                if drag_sq is not None:
                    drop_sq = px_sq(mx, my)
                    if drop_sq is not None and drop_sq != drag_sq:
                        moved = try_move(drag_sq, drop_sq)
                        if moved:
                            # Move committed – clear selection
                            selected    = None
                            valid_moves = []
                        # If not moved: keep selected highlighted, no anim
                    # If dropped on same square: keep selection, no move
                    drag_sq = None

        # ── Panel button clicks (check each frame after events) ──
        if panel.btn_menu.hovered(mx, my) and pygame.mouse.get_pressed()[0]:
            pass   # handled by MOUSEBUTTONDOWN below is tricky;
                   # we use a flag approach instead
        # Use a simpler approach: check on MOUSEBUTTONDOWN via a flag
        # (Panel buttons update each frame so we check in event loop)
        # Actually we check them with a clean single-click check:
        # reset a flag each frame
        # → simplest: just check collide in the MOUSEBUTTONDOWN event above
        # but panel isn't drawn yet.  Use a persistent "clicked this frame" set.

        # ── Draw ────────────────────────────────────────────────
        screen.fill(C_BG)

        # Board
        brd.draw_border(screen)
        brd.draw_squares(screen, board, selected, valid_moves, last_move)
        brd.draw_labels(screen)

        # Pieces: skip drag source (render under cursor) and anim source
        cur_anim = anim if (anim and not anim.done) else None
        brd.draw_pieces(screen, board, skip_sq=drag_sq, anim=cur_anim)

        if cur_anim:
            brd.draw_anim(screen, cur_anim)

        # Dragged piece: render under cursor, no skip-drawing here
        if drag_sq is not None:
            piece = board.piece_at(drag_sq)
            if piece:
                img = get_drag(piece)
                screen.blit(img, (drag_pos[0] - img.get_width()  // 2,
                                  drag_pos[1] - img.get_height() // 2))

        # Panel
        cw_str = " ".join(captured_w[-12:])
        cb_str = " ".join(captured_b[-12:])
        panel.draw(screen, board, history, time_left,
                   vs_ai, ai_busy, game_over, result_str,
                   white_name, black_name,
                   cw_str, cb_str,
                   mx, my, dt)

        pygame.display.flip()

    # (unreachable – loop exits via return)


# ── panel button clicks need a cleaner approach ───────────────────
# We override run_game to intercept clicks on panel buttons.
# The cleanest fix: track clicked-this-frame in the event loop.
# The above draw loop is correct; we just need to route clicks.
# Patch: re-enter the event loop section to add button click check.


# ══════════════════════════════════════════════════════════════════
#  FIXED run_game  (replaces above, adds panel button clicks)
# ══════════════════════════════════════════════════════════════════
def run_game(screen: pygame.Surface, settings: dict, engine: Engine) -> str:
    clock   = pygame.time.Clock()
    board   = chess.Board()
    sounds  = Sounds()
    brd     = BoardRenderer()
    panel   = Panel()

    vs_ai       = settings["vs_ai"]
    ai_color    = chess.BLACK
    difficulty  = settings.get("difficulty", "Intermediate")
    white_name  = "You"
    black_name  = f"AI  ({difficulty})" if vs_ai else "You"

    # Apply difficulty to engine right as the game starts
    if vs_ai:
        engine.set_difficulty(difficulty)

    time_left   = [settings["minutes"] * 60.0,
                   settings["minutes"] * 60.0]

    ai_busy     = False
    ai_result   = None

    selected    = None
    valid_moves = []
    last_move   = None
    drag_sq     = None
    drag_pos    = (0, 0)
    anim        = None

    history     = []
    captured_w  = []
    captured_b  = []
    game_over   = False
    result_str  = ""

    _SYM = {chess.PAWN:"p", chess.KNIGHT:"n", chess.BISHOP:"b",
            chess.ROOK:"r", chess.QUEEN:"q"}

    def human_turn() -> bool:
        if game_over:                       return False
        if vs_ai and board.turn == ai_color: return False
        if ai_busy:                         return False
        if anim and not anim.done:          return False
        return True

    def push(move: chess.Move):
        nonlocal last_move, game_over, result_str, anim, selected, valid_moves
        piece    = board.piece_at(move.from_square)
        captured = board.piece_at(move.to_square)
        if captured:
            sym = _SYM.get(captured.piece_type, "")
            if captured.color == chess.BLACK: captured_w.append(sym)
            else:                             captured_b.append(sym)
        sounds.for_move(board, move)
        history.append(board.san(move))
        if piece:
            anim = Anim(piece, move.from_square, move.to_square)
        board.push(move)
        last_move   = move
        selected    = None
        valid_moves = []
        if   board.is_checkmate():
            winner = "Black" if board.turn == chess.WHITE else "White"
            result_str = f"Checkmate – {winner} wins!"
            game_over  = True
            sounds.play("game_end")
        elif board.is_stalemate():
            result_str = "Stalemate – Draw";  game_over = True
        elif board.is_insufficient_material():
            result_str = "Draw – Insufficient material"; game_over = True
        elif board.is_fifty_moves():
            result_str = "Draw – 50-move rule"; game_over = True
        elif board.is_repetition(3):
            result_str = "Draw – Threefold repetition"; game_over = True
        elif board.is_check():
            sounds.play("check")

    def try_move(from_sq, to_sq) -> bool:
        candidates = [m for m in board.legal_moves
                      if m.from_square == from_sq and m.to_square == to_sq]
        if not candidates: return False
        move = candidates[0]
        piece = board.piece_at(from_sq)
        if piece and piece.piece_type == chess.PAWN:
            rank = chess.square_rank(to_sq)
            if (piece.color == chess.WHITE and rank == 7) or \
               (piece.color == chess.BLACK and rank == 0):
                promo = chess.Move(from_sq, to_sq, promotion=chess.QUEEN)
                if promo in board.legal_moves: move = promo
        push(move)
        return True

    def start_ai():
        nonlocal ai_busy, ai_result
        ai_busy = True; ai_result = None
        bc = board.copy()
        def _work():
            nonlocal ai_result, ai_busy
            ai_result = engine.best_move(bc); ai_busy = False
        threading.Thread(target=_work, daemon=True).start()

    while True:
        dt     = clock.tick(FPS) / 1000.0
        mx, my = pygame.mouse.get_pos()

        # Timer
        if not game_over:
            idx = 0 if board.turn == chess.WHITE else 1
            time_left[idx] = max(0.0, time_left[idx] - dt)
            if time_left[idx] == 0:
                winner = "Black" if idx == 0 else "White"
                result_str = f"{winner} wins on time!"; game_over = True

        # AI
        if vs_ai and not game_over:
            if not ai_busy and ai_result is not None:
                mv = ai_result; ai_result = None
                if mv in board.legal_moves: push(mv)
            elif (not ai_busy and ai_result is None
                  and board.turn == ai_color
                  and (anim is None or anim.done)):
                start_ai()

        # Events
        click_down = False
        for event in pygame.event.get():
            if event.type == pygame.QUIT:       return "quit"
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE: return "menu"
                if event.key == pygame.K_r:      return "new_game"

            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                click_down = True

                # Panel buttons first
                if panel.btn_menu.hovered(mx, my):    return "menu"
                if panel.btn_restart.hovered(mx, my): return "new_game"

                if not human_turn(): continue

                sq = px_sq(mx, my)
                if sq is None:
                    continue

                valid_targets = {m.to_square for m in valid_moves}

                if selected is not None and sq in valid_targets:
                    # Click-to-move
                    try_move(selected, sq)
                    drag_sq = None
                elif board.piece_at(sq) and board.piece_at(sq).color == board.turn:
                    selected    = sq
                    valid_moves = [m for m in board.legal_moves if m.from_square == sq]
                    drag_sq     = sq
                    drag_pos    = (mx, my)
                else:
                    selected = None; valid_moves = []; drag_sq = None

            if event.type == pygame.MOUSEMOTION and drag_sq is not None:
                drag_pos = (mx, my)

            if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                if drag_sq is not None:
                    drop_sq = px_sq(mx, my)
                    if drop_sq is not None and drop_sq != drag_sq:
                        moved = try_move(drag_sq, drop_sq)
                        if moved:
                            selected = None; valid_moves = []
                    drag_sq = None

        # Draw
        screen.fill(C_BG)

        brd.draw_border(screen)
        brd.draw_squares(screen, board, selected, valid_moves, last_move)
        brd.draw_labels(screen)

        cur_anim = anim if (anim and not anim.done) else None
        brd.draw_pieces(screen, board, skip_sq=drag_sq, anim=cur_anim)
        if cur_anim:
            brd.draw_anim(screen, cur_anim)

        if drag_sq is not None:
            piece = board.piece_at(drag_sq)
            if piece:
                img = get_drag(piece)
                screen.blit(img, (drag_pos[0] - img.get_width()  // 2,
                                  drag_pos[1] - img.get_height() // 2))

        cw_str = " ".join(captured_w[-12:])
        cb_str = " ".join(captured_b[-12:])
        panel.draw(screen, board, history, time_left,
                   vs_ai, ai_busy, game_over, result_str,
                   white_name, black_name, cw_str, cb_str,
                   mx, my, dt)

        pygame.display.flip()


# ══════════════════════════════════════════════════════════════════
#  ENTRY POINT
# ══════════════════════════════════════════════════════════════════
def main():
    pygame.init()
    pygame.mixer.init()

    screen = pygame.display.set_mode((WIN_W, WIN_H), pygame.NOFRAME | pygame.SCALED,
                                     vsync=1)
    try:
        # Try windowed with border if NOFRAME/SCALED fails
        if screen is None:
            screen = pygame.display.set_mode((WIN_W, WIN_H))
    except Exception:
        screen = pygame.display.set_mode((WIN_W, WIN_H))

    pygame.display.set_caption("Chess")

    # App icon
    icon_path = os.path.join(PIECES_DIR, "white_knight.png")
    if os.path.exists(icon_path):
        try:
            pygame.display.set_icon(pygame.image.load(icon_path))
        except Exception:
            pass

    init_fonts()
    preload_all()
    engine = Engine()

    action   = "menu"
    settings = None

    while True:
        if action == "menu":
            settings = run_menu(screen, engine)
            if settings is None:
                break
            action = "game"
        elif action in ("game", "new_game"):
            action = run_game(screen, settings, engine)
        elif action == "quit":
            break
        else:
            break

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()