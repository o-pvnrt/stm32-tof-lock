#!/usr/bin/env python3
"""
tof_door_lock.py - 3-Door Gesture Lock interface (Tkinter).

Reads recognized gesture class names from the serial port and unlocks three smoothly animated
doors, each protected by its own 3-gesture sequence (sliding-window matching across all 3 doors).

Accepted serial line formats (case-insensitive):
  - Bare class name:          LEFT
  - @GESTE format:            @GESTE,LEFT,93,...
  - RESULTAT format:          RESULTAT LEFT 93%

Usage:
    python tools/tof_door_lock.py
    python tools/tof_door_lock.py --port COM5 --baud 115200
"""
import argparse
from collections import deque
import json
import math
import os
import queue
import random
import threading
import time
import tkinter as tk
from tkinter import messagebox, ttk

try:
    import serial
    import serial.tools.list_ports
except ImportError:
    serial = None


# --------------------------------------------------------------------------- #
# Gesture definitions                                                         #
# --------------------------------------------------------------------------- #
DEFAULT_CLASSES = [
    "PUSH",
    "DOWN",
    "DIAGONAL_DOWN_RIGHT",
    "DIAGONAL_DOWN_LEFT",
]

GESTURE_ALIASES = {
    "DOWN_RIGHT_DIAGONAL": "DIAGONAL_DOWN_RIGHT",
    "DOWN_LEFT_DIAGONAL":  "DIAGONAL_DOWN_LEFT",
}

GESTURE_META = {
    "PUSH":                ("◉", "Push"),
    "DOWN":                ("↓", "Down"),
    "DIAGONAL_DOWN_RIGHT": ("↘", "Diag DR"),
    "DIAGONAL_DOWN_LEFT":  ("↙", "Diag DL"),
}

SEQ_LEN = 3
NUM_DOORS = 3
BAUDS = ["115200", "9600", "230400", "460800", "921600"]
SERVO_CMD_OPEN = b"O"
SERVO_CMD_CLOSE = b"C"
HOUSE_AUTO_CLOSE_S = 4.0
DEFAULT_HOUSE_SEQ = ["PUSH", "DOWN", "DIAGONAL_DOWN_RIGHT"]

# --------------------------------------------------------------------------- #
# Clean Color Palette (Deep Navy, Cyan, Yellow, Magenta, Emerald)             #
# --------------------------------------------------------------------------- #
NAVY = "#03234B"
NAVY_SOFT = "#0A2E5C"
CYAN = "#3CB4E6"
CYAN_BG = "#E8F7FD"
CYAN_DARK = "#0D79A6"
YELLOW = "#FFD200"
YELLOW_HOVER = "#FFE042"
YELLOW_BG = "#FFF8D6"
YELLOW_DARK = "#8F7000"
MAGENTA = "#E6007E"
MAGENTA_BG = "#FCE8F3"
MAGENTA_DARK = "#A8005C"
GREEN = "#49B170"
GREEN_BG = "#E8F7EE"
GREEN_DARK = "#247A46"

BG = "#F4F6FA"
WHITE = "#FFFFFF"
SUBTLE = "#EDF1F7"
BORDER = "#DCE3EE"
TEXT = "#03234B"
MUTED = "#68778D"

DOOR_THEMES = [
    {"title": "Door 1", "accent": CYAN,    "accent_bg": CYAN_BG,    "accent_fg": CYAN_DARK},
    {"title": "Door 2", "accent": YELLOW,  "accent_bg": YELLOW_BG,  "accent_fg": YELLOW_DARK},
    {"title": "Door 3", "accent": MAGENTA, "accent_bg": MAGENTA_BG, "accent_fg": MAGENTA_DARK},
]


def load_classes():
    """Return the active gesture classes supported by the lock application."""
    return list(DEFAULT_CLASSES)


def gesture_glyph(name):
    return GESTURE_META.get(name, ("◆", name[:7]))[0]


def gesture_short(name):
    return GESTURE_META.get(name, ("◆", name[:7]))[1]


def blend_hex(c1, c2, t):
    """Linearly interpolate between two #RRGGBB hex colors for t in [0, 1]."""
    t = max(0.0, min(1.0, t))
    r1, g1, b1 = int(c1[1:3], 16), int(c1[3:5], 16), int(c1[5:7], 16)
    r2, g2, b2 = int(c2[1:3], 16), int(c2[3:5], 16), int(c2[5:7], 16)
    return f"#{int(r1 + (r2 - r1) * t):02x}{int(g1 + (g2 - g1) * t):02x}{int(b1 + (b2 - b1) * t):02x}"


# --------------------------------------------------------------------------- #
# Serial parsing & background reader                                          #
# --------------------------------------------------------------------------- #
def parse_gesture_line(line, valid_classes):
    """Parse an incoming serial line.

    Returns:
        ("gesture", canonical_class_name)  for a recognized class
        ("msg", text)                      for '# ...' diagnostic lines
        None                               for noise / '@MAIN' / duplicate '>>>' lines
    """
    raw = line.strip()
    if not raw:
        return None
    if raw.startswith("#"):
        return ("msg", raw.lstrip("# ").strip())
    if raw.startswith("@MAIN") or raw.startswith(">>>"):
        return None

    lookup = {c.upper(): c for c in valid_classes}
    candidate = None

    if raw.startswith("@GESTE,"):
        parts = raw.split(",")
        if len(parts) >= 2:
            candidate = parts[1].strip()
    elif raw.upper().startswith("RESULTAT "):
        parts = raw.split()
        if len(parts) >= 2:
            candidate = parts[1].strip()
    else:
        candidate = raw.split(",")[0].strip()

    if not candidate or candidate == "?":
        return None

    key = candidate.upper()
    key = GESTURE_ALIASES.get(key, key)
    canonical = lookup.get(key)
    if canonical:
        return ("gesture", canonical)
    return None


def list_serial_ports():
    if serial is None:
        return []
    try:
        ports = [f"{p.device} — {p.description}" for p in serial.tools.list_ports.comports()]
    except Exception:
        return []
    return sorted(ports, key=lambda s: ("STLink" not in s and "STM" not in s, s))


class SerialReader(threading.Thread):
    """Background bidirectional serial worker pushing RX events and flushing queued TX commands."""

    def __init__(self, port, baud, out_q):
        super().__init__(daemon=True)
        self.port = port
        self.baud = baud
        self.q = out_q
        self.tx_q = queue.Queue()
        self.stop_evt = threading.Event()

    def send(self, data):
        if not self.stop_evt.is_set():
            self.tx_q.put(data)

    def _flush_tx(self, ser):
        while True:
            try:
                payload = self.tx_q.get_nowait()
            except queue.Empty:
                break
            ser.write(payload)
            ser.flush()

    def run(self):
        if serial is None:
            self.q.put(("error", "pyserial is not installed (run: pip install pyserial)"))
            return
        ser = None
        for attempt in range(10):
            try:
                ser = serial.Serial(self.port, self.baud, timeout=0.05)
                break
            except serial.SerialException as e:
                text = str(e)
                busy = any(tok in text for tok in ("PermissionError", "Acc", "denied", "busy"))
                if not busy or attempt == 9 or self.stop_evt.is_set():
                    msg = f"Cannot open {self.port}: {e}"
                    if busy:
                        msg += "\nClose other serial terminals using this port first."
                    self.q.put(("error", msg))
                    return
                time.sleep(0.2)

        self.q.put(("connected", f"{self.port} ({self.baud})"))
        try:
            while not self.stop_evt.is_set():
                self._flush_tx(ser)
                raw = ser.readline()
                if raw:
                    self.q.put(("line", raw.decode("ascii", errors="ignore")))
        except Exception as e:
            self.q.put(("error", f"Serial connection lost: {e}"))
        finally:
            if ser is not None:
                try:
                    ser.close()
                except Exception:
                    pass
            self.q.put(("disconnected", ""))

    def stop(self):
        self.stop_evt.set()


# --------------------------------------------------------------------------- #
# Sequence helpers                                                            #
# --------------------------------------------------------------------------- #
def generate_door_sequences(classes, num_doors=NUM_DOORS, seq_len=SEQ_LEN):
    """Generate distinct random gesture sequences without >2 identical gestures in a row."""
    sequences = []
    seen = set()
    attempts = 0
    while len(sequences) < num_doors and attempts < 500:
        attempts += 1
        seq = []
        for _ in range(seq_len):
            choices = [c for c in classes if not (len(seq) >= 2 and seq[-1] == c and seq[-2] == c)]
            seq.append(random.choice(choices or classes))
        key = tuple(seq)
        if key not in seen:
            seen.add(key)
            sequences.append(seq)
    while len(sequences) < num_doors:
        sequences.append([random.choice(classes) for _ in range(seq_len)])
    return sequences


def matched_prefix_length(window, sequence):
    """Return length of the longest prefix of `sequence` that matches a suffix of `window`."""
    w = list(window)
    max_k = min(len(w), len(sequence))
    for k in range(max_k, 0, -1):
        if w[-k:] == sequence[:k]:
            return k
    return 0


# --------------------------------------------------------------------------- #
# Minimalist Smooth Animated Door Card                                        #
# --------------------------------------------------------------------------- #
class DoorWidget(tk.Frame):
    """Clean, smooth animated door card with minimalist geometry and 3-step sequence strip."""

    CANVAS_W = 268
    CANVAS_H = 256

    def __init__(self, parent, index, theme, sequence, show_codes_var):
        super().__init__(parent, bg=WHITE, highlightbackground=BORDER, highlightthickness=1)
        self.index = index
        self.theme = theme
        self.sequence = list(sequence)
        self.show_codes_var = show_codes_var

        self.unlocked = False
        self.progress = 0.0          # 0.0 = closed, 1.0 = fully open
        self.matched = 0             # 0..SEQ_LEN prefix currently matched
        self._anim_id = None
        self._anim_start = 0.0
        self._anim_duration = 0.95   # smooth unhurried glide

        # Clean top accent line
        self.top_bar = tk.Frame(self, bg=theme["accent"], height=3)
        self.top_bar.pack(fill="x")

        body = tk.Frame(self, bg=WHITE, padx=16, pady=14)
        body.pack(fill="both", expand=True)

        # Card header: title + minimal status pill
        hdr = tk.Frame(body, bg=WHITE)
        hdr.pack(fill="x", pady=(0, 12))
        tk.Label(
            hdr, text=theme["title"], bg=WHITE, fg=TEXT,
            font=("Segoe UI", 13, "bold")
        ).pack(side="left")

        self.status_lbl = tk.Label(
            hdr, text="Locked", bg=SUBTLE, fg=MUTED,
            font=("Segoe UI", 9, "bold"), padx=10, pady=2
        )
        self.status_lbl.pack(side="right")

        # Smooth door canvas
        self.canvas = tk.Canvas(
            body, width=self.CANVAS_W, height=self.CANVAS_H,
            bg=BG, highlightthickness=0
        )
        self.canvas.pack()

        # Sequence row
        self.step_frame = tk.Frame(body, bg=WHITE)
        self.step_frame.pack(fill="x", pady=(14, 0))
        self.step_cards = []
        for _ in range(SEQ_LEN):
            cell = tk.Frame(
                self.step_frame, bg=SUBTLE,
                highlightbackground=BORDER, highlightthickness=1, padx=2, pady=5
            )
            cell.pack(side="left", expand=True, fill="both", padx=2)
            glyph_lbl = tk.Label(cell, text="", bg=SUBTLE, fg=TEXT, font=("Segoe UI", 13, "bold"))
            glyph_lbl.pack()
            name_lbl = tk.Label(cell, text="", bg=SUBTLE, fg=MUTED, font=("Segoe UI", 7))
            name_lbl.pack()
            self.step_cards.append((cell, glyph_lbl, name_lbl))

        self.refresh_sequence_ui()
        self.draw_door()

    def set_sequence(self, new_sequence):
        self.sequence = list(new_sequence)
        self.reset()

    def reset(self):
        if self._anim_id is not None:
            self.after_cancel(self._anim_id)
            self._anim_id = None
        self.unlocked = False
        self.progress = 0.0
        self.matched = 0
        self.configure(highlightbackground=BORDER, highlightthickness=1)
        self.top_bar.configure(bg=self.theme["accent"])
        self.status_lbl.configure(text="Locked", bg=SUBTLE, fg=MUTED)
        self.refresh_sequence_ui()
        self.draw_door()

    def set_matched(self, count):
        if self.unlocked:
            return
        self.matched = count
        if count > 0:
            self.status_lbl.configure(
                text=f"{count} / {SEQ_LEN}",
                bg=self.theme["accent_bg"], fg=self.theme["accent_fg"]
            )
        else:
            self.status_lbl.configure(text="Locked", bg=SUBTLE, fg=MUTED)
        self.refresh_sequence_ui()
        self.draw_door()

    def unlock(self):
        if self.unlocked:
            return
        self.unlocked = True
        self.matched = SEQ_LEN
        self.configure(highlightbackground=GREEN, highlightthickness=2)
        self.top_bar.configure(bg=GREEN)
        self.status_lbl.configure(text="Opening...", bg=GREEN_BG, fg=GREEN_DARK)
        self.refresh_sequence_ui()
        self._anim_start = time.monotonic()
        self._step_animation()

    def _step_animation(self):
        elapsed = time.monotonic() - self._anim_start
        t = min(1.0, elapsed / self._anim_duration)
        # Quartic ease-out for silky-smooth deceleration
        self.progress = 1.0 - (1.0 - t) ** 4
        self.draw_door()
        if t < 1.0:
            self._anim_id = self.after(14, self._step_animation)
        else:
            self._anim_id = None
            self.progress = 1.0
            self.status_lbl.configure(text="Open", bg=GREEN, fg=WHITE)
            self.draw_door()

    def refresh_sequence_ui(self):
        show = self.show_codes_var.get()
        for i, (cell, glyph_lbl, name_lbl) in enumerate(self.step_cards):
            cls_name = self.sequence[i]
            is_done = self.unlocked or i < self.matched

            if self.unlocked:
                bg, border, fg_g, fg_n = GREEN_BG, GREEN, GREEN_DARK, GREEN_DARK
            elif is_done:
                bg, border, fg_g, fg_n = self.theme["accent_bg"], self.theme["accent"], TEXT, self.theme["accent_fg"]
            else:
                bg, border, fg_g, fg_n = SUBTLE, BORDER, (TEXT if show else MUTED), MUTED

            cell.configure(bg=bg, highlightbackground=border)
            glyph_lbl.configure(bg=bg, fg=fg_g)
            name_lbl.configure(bg=bg, fg=fg_n)

            if show or self.unlocked:
                glyph_lbl.configure(text=gesture_glyph(cls_name))
                name_lbl.configure(text=gesture_short(cls_name))
            else:
                glyph_lbl.configure(text="●" if is_done else "•")
                name_lbl.configure(text="✓" if is_done else str(i + 1))

    def draw_door(self):
        c = self.canvas
        c.delete("all")
        w, h = self.CANVAS_W, self.CANVAS_H

        # Clean doorway rectangle centered on soft light canvas
        fx0, fy0 = 64, 24
        fx1, fy1 = w - 64, h - 22
        fw = fx1 - fx0

        # Subtle ground line
        c.create_line(fx0 - 20, fy1, fx1 + 20, fy1, fill=BORDER, width=2)

        # Doorway opening (smoothly transitions from soft navy to clean mint green)
        open_t = self.progress
        opening_col = blend_hex("#DCE6F2", GREEN_BG, open_t)
        frame_col = blend_hex(NAVY, GREEN, open_t) if self.unlocked else NAVY
        c.create_rectangle(fx0, fy0, fx1, fy1, fill=opening_col, outline=frame_col, width=2)

        # Clean check mark revealed inside when open
        if open_t > 0.45:
            alpha = (open_t - 0.45) / 0.55
            cx = (fx0 + fx1) // 2 + 10
            cy = (fy0 + fy1) // 2
            badge_col = blend_hex(opening_col, GREEN, alpha)
            c.create_oval(cx - 18, cy - 18, cx + 18, cy + 18, fill=badge_col, outline="")
            c.create_text(cx, cy + 1, text="✓", fill=WHITE, font=("Segoe UI", 16, "bold"))

        # Minimal flat swinging door panel (hinged on left)
        angle = open_t * math.radians(80)
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)

        door_w = max(5.0, fw * cos_a)
        persp = 10.0 * sin_a

        x0 = fx0
        x1 = fx0 + door_w
        y_top = fy0 + persp
        y_bot = fy1 - persp * 0.5

        door_col = blend_hex(NAVY, NAVY_SOFT, sin_a * 0.6)
        c.create_polygon(
            x0, fy0,
            x1, y_top,
            x1, y_bot,
            x0, fy1,
            fill=door_col, outline=""
        )

        # Minimal circular handle
        if cos_a > 0.25:
            hx = x0 + 0.84 * door_w
            hy = (fy0 + fy1) / 2.0
            hr = max(2.5, 4.5 * cos_a)
            knob_col = GREEN if self.unlocked else self.theme["accent"]
            c.create_oval(hx - hr, hy - 4.5, hx + hr, hy + 4.5, fill=knob_col, outline="")


# --------------------------------------------------------------------------- #
# Game Mode: Corridor Door Runner with Escalating Traps                       #
# --------------------------------------------------------------------------- #
class GameModeView(tk.Frame):
    """Alternative game mode: perform a door's gesture to open and pass through it.

    Difficulty progression:
      - Rooms 1-3:  1 door (learn the flow, pass through on correct gesture)
      - Rooms 4-6:  2 doors (1 safe + 1 trap; crossing the trap kills you & resets)
      - Rooms 7-9:  3 doors (1 safe + 2 traps)
      - Rooms 10+:  3 doors + tightening countdown timer
    """

    def __init__(self, parent, classes, status_cb):
        super().__init__(parent, bg=BG)
        self.classes = list(classes)
        self.status_cb = status_cb

        self.room = 1
        self.score = 0
        self.best = 0
        self.state = "playing"          # playing | entering | passing | dying | dead
        self.doors = []                 # list of {"gesture": str, "safe": bool}
        self.active_idx = None
        self.death_reason = ""

        self._anim_id = None
        self._anim_start = 0.0
        self._anim_dur = 0.95
        self._anim_t = 0.0
        self._shake_t = 0.0
        self._shake_id = None
        self._shake_start = 0.0

        self._timer_id = None
        self._timer_end = 0.0
        self._timer_total = 0.0
        self._dead_at = 0.0

        self._build_ui()
        self.start_new_run(announce=False)

    def _build_ui(self):
        # ---- Clean HUD Bar ----
        hud = tk.Frame(self, bg=WHITE, padx=16, pady=10, highlightbackground=BORDER, highlightthickness=1)
        hud.pack(fill="x", padx=18, pady=(16, 10))

        self.room_lbl = tk.Label(hud, text="Room 1", bg=NAVY, fg=WHITE,
                                 font=("Segoe UI", 10, "bold"), padx=12, pady=5)
        self.room_lbl.pack(side="left")

        self.score_lbl = tk.Label(hud, text="Score: 0", bg=WHITE, fg=TEXT,
                                  font=("Segoe UI", 10, "bold"), padx=14)
        self.score_lbl.pack(side="left")

        self.best_lbl = tk.Label(hud, text="Best: 0", bg=WHITE, fg=MUTED,
                                 font=("Segoe UI", 10, "bold"))
        self.best_lbl.pack(side="left")

        self.diff_lbl = tk.Label(hud, text="1 Door", bg=CYAN_BG, fg=CYAN_DARK,
                                 font=("Segoe UI", 9, "bold"), padx=10, pady=4)
        self.diff_lbl.pack(side="left", padx=(18, 0))

        ttk.Button(hud, text="Restart", command=self.start_new_run).pack(side="right")

        # ---- Main Game Stage Card ----
        stage_card = tk.Frame(self, bg=WHITE, highlightbackground=BORDER, highlightthickness=1)
        stage_card.pack(fill="both", expand=True, padx=18)

        # Thin countdown timer bar (only active on high difficulty rooms)
        self.timer_canvas = tk.Canvas(stage_card, height=4, bg=SUBTLE, highlightthickness=0)
        self.timer_canvas.pack(fill="x")

        self.canvas = tk.Canvas(stage_card, bg=BG, highlightthickness=0, height=340)
        self.canvas.pack(fill="both", expand=True, padx=14, pady=14)
        self.canvas.bind("<Configure>", lambda e: self.redraw())

        # Centered Restart button overlaid only on Game Over
        self.retry_btn = ttk.Button(
            self.canvas, text="Start Again", style="Yellow.TButton", command=self.start_new_run
        )
        self._retry_win_id = None

    def stop_all_timers(self):
        for attr in ("_anim_id", "_shake_id", "_timer_id"):
            tid = getattr(self, attr)
            if tid is not None:
                self.after_cancel(tid)
                setattr(self, attr, None)

    def start_new_run(self, announce=True):
        self.stop_all_timers()
        self.room = 1
        self.score = 0
        self.death_reason = ""
        self._hide_retry_button()
        self._setup_room()
        if announce:
            self.status_cb("Game Mode — Perform the gesture shown on the safe door to pass through!", TEXT)

    def _num_doors_for_room(self, room):
        if room <= 3:
            return 1
        if room <= 6:
            return 2
        return 3

    def _time_limit_for_room(self, room):
        if room < 10:
            return 0.0
        return max(4.0, 8.0 - 0.35 * (room - 10))

    def _setup_room(self):
        self.stop_all_timers()
        self._hide_retry_button()
        n = self._num_doors_for_room(self.room)
        chosen = random.sample(self.classes, min(n, len(self.classes)))
        safe_idx = random.randrange(n)
        self.doors = [{"gesture": chosen[i], "safe": (i == safe_idx)} for i in range(n)]
        self.active_idx = None
        self._shake_t = 0.0

        # Update HUD
        self.room_lbl.configure(text=f"Room {self.room}")
        self.score_lbl.configure(text=f"Score: {self.score}")
        self.best_lbl.configure(text=f"Best: {self.best}")

        limit = self._time_limit_for_room(self.room)
        if n == 1:
            self.diff_lbl.configure(text="1 Door", bg=CYAN_BG, fg=CYAN_DARK)
        elif n == 2:
            self.diff_lbl.configure(text="2 Doors · Avoid Trap", bg=YELLOW_BG, fg=YELLOW_DARK)
        elif limit > 0:
            self.diff_lbl.configure(text=f"3 Doors · {limit:.1f}s Timer", bg=MAGENTA_BG, fg=MAGENTA_DARK)
        else:
            self.diff_lbl.configure(text="3 Doors · Avoid Traps", bg=MAGENTA_BG, fg=MAGENTA_DARK)

        # Gentle room entrance animation
        self.state = "entering"
        self._anim_start = time.monotonic()
        self._anim_dur = 0.24
        self._anim_t = 0.0
        self._tick_anim()

        # Start countdown timer if applicable
        self._timer_total = limit
        if limit > 0:
            self._timer_end = time.monotonic() + limit + self._anim_dur
            self._tick_timer()
        else:
            self._draw_timer_bar(0.0)

    def handle_gesture(self, name, source="serial"):
        if self.state == "dead":
            # Allow quick restart via PUSH after brief cooldown
            if name == "PUSH" and (time.monotonic() - self._dead_at) > 0.7:
                self.start_new_run()
            return
        if self.state != "playing":
            return

        match_idx = next((i for i, d in enumerate(self.doors) if d["gesture"] == name), None)
        if match_idx is None:
            self._start_shake()
            safe_g = next(d["gesture"] for d in self.doors if d["safe"])
            self.status_cb(
                f"No door matches {gesture_short(name)} — safe door requires {gesture_short(safe_g)}.",
                MUTED
            )
            return

        # Stop countdown while passing through door
        if self._timer_id is not None:
            self.after_cancel(self._timer_id)
            self._timer_id = None

        self.active_idx = match_idx
        door = self.doors[match_idx]
        self._anim_start = time.monotonic()
        self._anim_t = 0.0

        if door["safe"]:
            self.state = "passing"
            self._anim_dur = 0.90
            self.status_cb(f"Door opened ({gesture_short(name)}) — passing through!", GREEN_DARK)
        else:
            self.state = "dying"
            self._anim_dur = 0.90
            self.death_reason = f"You crossed the trap door ({gesture_glyph(name)} {gesture_short(name)})"
            self.status_cb(f"Trap door triggered ({gesture_short(name)})!", MAGENTA_DARK)
        self._tick_anim()

    def _start_shake(self):
        if self._shake_id is not None:
            self.after_cancel(self._shake_id)
        self._shake_start = time.monotonic()
        self._tick_shake()

    def _tick_shake(self):
        elapsed = time.monotonic() - self._shake_start
        dur = 0.28
        if elapsed >= dur:
            self._shake_t = 0.0
            self._shake_id = None
            self.redraw()
            return
        p = elapsed / dur
        self._shake_t = math.sin(p * math.pi * 4) * (1.0 - p) * 10.0
        self.redraw()
        self._shake_id = self.after(14, self._tick_shake)

    def _tick_timer(self):
        if self.state not in ("playing", "entering"):
            self._timer_id = None
            return
        rem = self._timer_end - time.monotonic()
        if rem <= 0:
            self._timer_id = None
            self._draw_timer_bar(0.0)
            self.death_reason = "Time ran out before crossing the safe door"
            self._enter_dead_state()
            return
        frac = max(0.0, min(1.0, rem / max(0.1, self._timer_total)))
        self._draw_timer_bar(frac)
        self._timer_id = self.after(30, self._tick_timer)

    def _draw_timer_bar(self, frac):
        tc = self.timer_canvas
        tc.delete("all")
        w = max(1, tc.winfo_width())
        if frac <= 0:
            return
        col = CYAN if frac > 0.45 else (YELLOW if frac > 0.22 else MAGENTA)
        tc.create_rectangle(0, 0, int(w * frac), 4, fill=col, outline="")

    def _tick_anim(self):
        elapsed = time.monotonic() - self._anim_start
        t = min(1.0, elapsed / max(0.01, self._anim_dur))
        self._anim_t = t
        self.redraw()

        if t < 1.0:
            self._anim_id = self.after(14, self._tick_anim)
            return

        self._anim_id = None
        if self.state == "entering":
            self.state = "playing"
            self.redraw()
        elif self.state == "passing":
            self.score += 1
            if self.score > self.best:
                self.best = self.score
            self.room += 1
            self._setup_room()
        elif self.state == "dying":
            self._enter_dead_state()

    def _enter_dead_state(self):
        self.stop_all_timers()
        self.state = "dead"
        self._dead_at = time.monotonic()
        self._draw_timer_bar(0.0)
        self.bell()
        self.status_cb(f"Game Over — Score: {self.score} (Best: {self.best}). Click Start Again or Push.", MAGENTA_DARK)
        self.redraw()

    def _hide_retry_button(self):
        if self._retry_win_id is not None:
            self.canvas.delete(self._retry_win_id)
            self._retry_win_id = None

    def redraw(self):
        c = self.canvas
        c.delete("all")
        self._retry_win_id = None
        w = max(600, c.winfo_width())
        h = max(300, c.winfo_height())

        if self.state == "dead":
            self._draw_dead_screen(w, h)
            return

        n = len(self.doors)
        if n == 0:
            return

        # Compute base door geometry (clean simple flat doors)
        door_w = 136
        door_h = min(204, max(145, h - 118))
        gap = 54 if n == 3 else 74
        total_w = n * door_w + (n - 1) * gap
        start_x = (w - total_w) / 2.0 + self._shake_t
        base_y = (h - door_h) / 2.0 + 24

        # Camera transform for smooth room-enter and zoom-through-door animation
        scale = 1.0
        pivot_x = w / 2.0
        pivot_y = base_y + door_h / 2.0
        open_progress = 0.0
        fade_t = 0.0
        fade_col = WHITE

        if self.state == "entering":
            ease = 1.0 - (1.0 - self._anim_t) ** 3
            scale = 0.90 + 0.10 * ease
        elif self.state in ("passing", "dying") and self.active_idx is not None:
            pivot_x = start_x + self.active_idx * (door_w + gap) + door_w / 2.0
            pivot_y = base_y + door_h / 2.0
            # Phase 1 (0.0 -> 0.42): door swings open; Phase 2 (0.42 -> 1.0): zoom smoothly through doorway
            open_raw = min(1.0, self._anim_t / 0.42)
            open_progress = 1.0 - (1.0 - open_raw) ** 4
            if self._anim_t > 0.36:
                zoom_raw = (self._anim_t - 0.36) / 0.64
                zoom_ease = zoom_raw ** 2.6
                scale = 1.0 + 2.8 * zoom_ease
                if zoom_raw > 0.52:
                    fade_t = (zoom_raw - 0.52) / 0.48
                    fade_col = GREEN_BG if self.state == "passing" else MAGENTA

        def tx(x):
            return pivot_x + (x - pivot_x) * scale

        def ty(y):
            return pivot_y + (y - pivot_y) * scale

        # Subtle ground line
        floor_y = ty(base_y + door_h)
        c.create_line(tx(start_x - 36), floor_y, tx(start_x + total_w + 36), floor_y, fill=BORDER, width=2)

        # Draw each simple flat door
        for i, d in enumerate(self.doors):
            fx0 = tx(start_x + i * (door_w + gap))
            fy0 = ty(base_y)
            fx1 = tx(start_x + i * (door_w + gap) + door_w)
            fy1 = ty(base_y + door_h)
            fw = fx1 - fx0

            is_active = (self.active_idx == i and self.state in ("passing", "dying"))
            d_open = open_progress if is_active else 0.0
            safe = d["safe"]

            # Clean indicator pill + gesture prompt above door (fades gently during zoom)
            if scale < 1.55:
                cx = (fx0 + fx1) / 2.0
                if n > 1:
                    pill_bg = GREEN_BG if safe else MAGENTA_BG
                    pill_fg = GREEN_DARK if safe else MAGENTA_DARK
                    pill_txt = "SAFE" if safe else "TRAP"
                    c.create_rectangle(cx - 28, fy0 - 60, cx + 28, fy0 - 42, fill=pill_bg, outline="")
                    c.create_text(cx, fy0 - 51, text=pill_txt, fill=pill_fg, font=("Segoe UI", 8, "bold"))

                g_name = d["gesture"]
                c.create_text(
                    cx, fy0 - 22,
                    text=f"{gesture_glyph(g_name)}  {gesture_short(g_name)}",
                    fill=TEXT if safe else MUTED,
                    font=("Segoe UI", 12, "bold")
                )

            # Doorway interior
            target_interior = GREEN_BG if safe else MAGENTA_BG
            opening_col = blend_hex("#DCE6F2", target_interior, d_open)
            frame_col = GREEN if (safe and n > 1) else (MAGENTA if not safe else NAVY)
            c.create_rectangle(fx0, fy0, fx1, fy1, fill=opening_col, outline=frame_col, width=2)

            # Simple symbol inside open doorway
            if d_open > 0.35:
                cx = (fx0 + fx1) / 2.0
                cy = (fy0 + fy1) / 2.0
                badge_r = max(14, int(18 * min(1.6, scale)))
                badge_col = GREEN if safe else MAGENTA
                c.create_oval(cx - badge_r, cy - badge_r, cx + badge_r, cy + badge_r, fill=badge_col, outline="")
                c.create_text(
                    cx, cy + 1,
                    text="✓" if safe else "✕",
                    fill=WHITE, font=("Segoe UI", max(13, int(15 * min(1.5, scale))), "bold")
                )

            # Flat swinging door leaf
            angle = d_open * math.radians(82)
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)
            leaf_w = max(4.0, fw * cos_a)
            persp = 10.0 * scale * sin_a

            x1 = fx0 + leaf_w
            y_top = fy0 + persp
            y_bot = fy1 - persp * 0.5

            base_leaf = NAVY if safe else "#2B1836"
            hi_leaf = NAVY_SOFT if safe else "#451F4F"
            c.create_polygon(
                fx0, fy0, x1, y_top, x1, y_bot, fx0, fy1,
                fill=blend_hex(base_leaf, hi_leaf, sin_a * 0.6), outline=""
            )

            # Minimal circular handle
            if cos_a > 0.25:
                hx = fx0 + 0.84 * leaf_w
                hy = (fy0 + fy1) / 2.0
                hr = max(2.5, 4.5 * scale * cos_a)
                vr = 4.5 * scale
                knob_col = GREEN if (safe and n > 1) else (CYAN if safe else MAGENTA)
                c.create_oval(hx - hr, hy - vr, hx + hr, hy + vr, fill=knob_col, outline="")

        # Smooth transition veil as you cross the doorway threshold
        if fade_t > 0.02:
            veil = blend_hex(BG, fade_col, min(1.0, fade_t * 1.1))
            if fade_t > 0.65:
                c.create_rectangle(0, 0, w, h, fill=veil, outline="")

    def _draw_dead_screen(self, w, h):
        c = self.canvas
        c.create_rectangle(0, 0, w, h, fill=MAGENTA_BG, outline="")

        cx, cy = w / 2.0, h / 2.0
        # Clean minimalist card
        cw, ch = 380, 224
        c.create_rectangle(cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2,
                           fill=WHITE, outline=MAGENTA, width=2)
        c.create_rectangle(cx - cw / 2, cy - ch / 2, cx + cw / 2, cy - ch / 2 + 5,
                           fill=MAGENTA, outline="")

        c.create_oval(cx - 24, cy - 82, cx + 24, cy - 34, fill=MAGENTA, outline="")
        c.create_text(cx, cy - 58, text="✕", fill=WHITE, font=("Segoe UI", 20, "bold"))

        c.create_text(cx, cy - 14, text="You Died", fill=NAVY, font=("Segoe UI", 20, "bold"))
        c.create_text(cx, cy + 14, text=self.death_reason, fill=MUTED, font=("Segoe UI", 10))
        c.create_text(
            cx, cy + 40,
            text=f"Rooms Cleared: {self.score}   ·   Best: {self.best}",
            fill=NAVY, font=("Segoe UI", 10, "bold")
        )
        self._retry_win_id = c.create_window(cx, cy + 80, window=self.retry_btn)


# --------------------------------------------------------------------------- #
# House Mode: Single Front Door with Real SG90 Servo Actuation                #
# --------------------------------------------------------------------------- #
class HouseModeView(tk.Frame):
    """House Mode: input one specific 3-gesture sequence to open the house door & actuate servo."""

    def __init__(self, parent, classes, status_cb, send_serial_cb):
        super().__init__(parent, bg=BG)
        self.classes = list(classes)
        self.status_cb = status_cb
        self.send_serial_cb = send_serial_cb

        self.sequence = [c for c in DEFAULT_HOUSE_SEQ if c in self.classes]
        while len(self.sequence) < SEQ_LEN:
            self.sequence.append(self.classes[len(self.sequence) % len(self.classes)])

        self.window = deque(maxlen=SEQ_LEN)
        self.show_code = tk.BooleanVar(value=True)
        self.matched = 0
        self.is_open = False
        self.progress = 0.0
        self._anim_target = 0.0
        self._anim_from = 0.0
        self._anim_start = 0.0
        self._anim_dur = 0.85
        self._anim_id = None
        self._close_deadline = 0.0
        self._close_tick_id = None

        self._build_ui()
        self._refresh_window_ui()
        self._refresh_sequence_ui()
        self.redraw()

    def _build_ui(self):
        # ---- 1. Sliding Window & Controls Strip ----
        top = tk.Frame(self, bg=WHITE, padx=16, pady=10, highlightbackground=BORDER, highlightthickness=1)
        top.pack(fill="x", padx=18, pady=(16, 12))

        self.last_gesture_lbl = tk.Label(
            top, text="Waiting for gesture…", bg=NAVY, fg=GREEN,
            font=("Segoe UI", 10, "bold"), padx=14, pady=7, width=22, anchor="w"
        )
        self.last_gesture_lbl.pack(side="left")

        slots_row = tk.Frame(top, bg=WHITE)
        slots_row.pack(side="left", fill="x", expand=True, padx=(14, 12))
        self.window_slots = []
        for i in range(SEQ_LEN):
            slot = tk.Label(
                slots_row, text=f"{i + 1}", bg=SUBTLE, fg=MUTED,
                font=("Segoe UI", 9, "bold"), padx=8, pady=6,
                highlightbackground=BORDER, highlightthickness=1
            )
            slot.pack(side="left", expand=True, fill="x", padx=3)
            self.window_slots.append(slot)

        ttk.Button(top, text="Clear", command=self.clear_window).pack(side="right")

        # ---- 2. Main House Card ----
        card = tk.Frame(self, bg=WHITE, highlightbackground=BORDER, highlightthickness=1)
        card.pack(fill="both", expand=True, padx=18)

        self.top_bar = tk.Frame(card, bg=GREEN, height=3)
        self.top_bar.pack(fill="x")

        body = tk.Frame(card, bg=WHITE, padx=18, pady=12)
        body.pack(fill="both", expand=True)

        # Header row inside card
        hdr = tk.Frame(body, bg=WHITE)
        hdr.pack(fill="x", pady=(0, 10))

        tk.Label(
            hdr, text="House Front Door", bg=WHITE, fg=TEXT,
            font=("Segoe UI", 13, "bold")
        ).pack(side="left")

        self.servo_badge = tk.Label(
            hdr, text="SERVO ACTIVE", bg=GREEN_BG, fg=GREEN_DARK,
            font=("Segoe UI", 8, "bold"), padx=9, pady=3
        )
        self.servo_badge.pack(side="left", padx=(10, 0))

        self.status_lbl = tk.Label(
            hdr, text="Locked", bg=SUBTLE, fg=MUTED,
            font=("Segoe UI", 9, "bold"), padx=11, pady=3
        )
        self.status_lbl.pack(side="right")

        self.lock_btn = ttk.Button(hdr, text="Lock Now", command=lambda: self.lock_now(send_cmd=True))
        self.lock_btn.pack(side="right", padx=(0, 8))

        self.rand_btn = ttk.Button(hdr, text="Random Code", style="Yellow.TButton", command=self.randomize_code)
        self.rand_btn.pack(side="right", padx=(0, 6))

        self.set_pw_btn = ttk.Button(
            hdr, text="Set Password", style="Cyan.TButton", command=self.open_set_password_dialog
        )
        self.set_pw_btn.pack(side="right", padx=(0, 6))

        self.hide_btn = ttk.Button(hdr, text="Hide Code", command=self.toggle_code)
        self.hide_btn.pack(side="right", padx=(0, 6))

        # ---- Center Stage: Big Bold Pure Symbols (Middle) + Animated House (Right) ----
        stage = tk.Frame(body, bg=WHITE)
        stage.pack(fill="both", expand=True)

        # Left/Center Hero Panel: Pure Large Bold Gesture Symbols (non-editable on click)
        gest_panel = tk.Frame(stage, bg=BG, padx=14, pady=14)
        gest_panel.pack(side="left", fill="both", expand=True, padx=(0, 14))

        step_row = tk.Frame(gest_panel, bg=BG)
        step_row.pack(fill="both", expand=True)
        self.step_cards = []
        for idx in range(SEQ_LEN):
            cell = tk.Frame(
                step_row, bg=WHITE, highlightbackground=BORDER, highlightthickness=2,
                padx=8, pady=8
            )
            cell.pack(side="left", expand=True, fill="both", padx=(0 if idx == 0 else 10, 0))

            icon_canvas = tk.Canvas(
                cell, bg=WHITE, highlightthickness=0, width=165, height=195
            )
            icon_canvas.pack(fill="both", expand=True)
            icon_canvas.bind("<Configure>", lambda e, i=idx: self._draw_step_icon(i))
            self.step_cards.append((cell, icon_canvas))

        # Right Panel: Compact Animated House Front Door
        self.canvas = tk.Canvas(stage, bg=BG, highlightthickness=0, width=255, height=255)
        self.canvas.pack(side="right", fill="y")
        self.canvas.bind("<Configure>", lambda e: self.redraw())

    def stop_all_timers(self):
        for attr in ("_anim_id", "_close_tick_id"):
            tid = getattr(self, attr)
            if tid is not None:
                self.after_cancel(tid)
                setattr(self, attr, None)

    def set_password(self, new_sequence):
        if len(new_sequence) != SEQ_LEN or not all(g in self.classes for g in new_sequence):
            return
        self.lock_now(send_cmd=self.is_open, announce=False)
        self.sequence = list(new_sequence)
        self.clear_window(announce=False)
        self._refresh_sequence_ui()
        pretty = " → ".join(gesture_short(g) for g in self.sequence)
        self.status_cb(f"House password saved: {pretty}", GREEN_DARK)

    def open_set_password_dialog(self):
        if self.is_open:
            self.lock_now(send_cmd=True, announce=False)

        dlg = tk.Toplevel(self)
        dlg.title("Set House Password")
        dlg.configure(bg=BG)
        dlg.resizable(False, False)
        dlg.transient(self.winfo_toplevel())
        dlg.grab_set()

        # Header
        hdr = tk.Frame(dlg, bg=NAVY, padx=18, pady=12)
        hdr.pack(fill="x")
        tk.Label(
            hdr, text="Set House Password", bg=NAVY, fg=WHITE,
            font=("Segoe UI", 12, "bold")
        ).pack(side="left")
        tk.Label(
            hdr, text=f"Pick {SEQ_LEN} gestures", bg=NAVY, fg=CYAN,
            font=("Segoe UI", 9, "bold")
        ).pack(side="right")

        body = tk.Frame(dlg, bg=WHITE, padx=18, pady=16)
        body.pack(fill="both", expand=True)

        draft = []

        # 3 symbol preview cards
        preview_row = tk.Frame(body, bg=WHITE)
        preview_row.pack(fill="x", pady=(0, 14))
        slot_canvases = []
        for idx in range(SEQ_LEN):
            frame = tk.Frame(
                preview_row, bg=SUBTLE, highlightbackground=BORDER, highlightthickness=2,
                padx=6, pady=6
            )
            frame.pack(side="left", expand=True, fill="both", padx=(0 if idx == 0 else 8, 0))
            sc = tk.Canvas(frame, bg=SUBTLE, highlightthickness=0, width=104, height=104)
            sc.pack()
            slot_canvases.append((frame, sc))

        def refresh_preview():
            for i, (frame, sc) in enumerate(slot_canvases):
                sc.delete("all")
                if i < len(draft):
                    frame.configure(bg=WHITE, highlightbackground=GREEN)
                    sc.configure(bg=WHITE)
                    self._draw_gesture_symbol(sc, draft[i], NAVY, CYAN)
                elif i == len(draft):
                    frame.configure(bg=WHITE, highlightbackground=CYAN)
                    sc.configure(bg=WHITE)
                    sc.create_text(52, 52, text=str(i + 1), fill=CYAN_DARK, font=("Segoe UI", 20, "bold"))
                else:
                    frame.configure(bg=SUBTLE, highlightbackground=BORDER)
                    sc.configure(bg=SUBTLE)
                    sc.create_text(52, 52, text=str(i + 1), fill=MUTED, font=("Segoe UI", 18, "bold"))
            save_btn.configure(state="normal" if len(draft) == SEQ_LEN else "disabled")

        def add_gesture(cls_name):
            if len(draft) < SEQ_LEN:
                draft.append(cls_name)
                refresh_preview()

        def clear_draft():
            draft.clear()
            refresh_preview()

        def save_and_close():
            if len(draft) == SEQ_LEN:
                self.set_password(draft)
                dlg.destroy()

        # 4 gesture picker buttons
        pick_row = tk.Frame(body, bg=WHITE)
        pick_row.pack(fill="x", pady=(0, 14))
        for idx, cls_name in enumerate(self.classes):
            btn = ttk.Button(
                pick_row,
                text=f"{gesture_glyph(cls_name)}  {gesture_short(cls_name)}",
                style="Sim.TButton",
                command=lambda name=cls_name: add_gesture(name),
            )
            btn.pack(side="left", expand=True, fill="x", padx=(0 if idx == 0 else 6, 0))

        # Action buttons
        actions = tk.Frame(body, bg=WHITE)
        actions.pack(fill="x")
        ttk.Button(actions, text="Clear", command=clear_draft).pack(side="left")
        save_btn = ttk.Button(actions, text="Save Password", style="Green.TButton", command=save_and_close)
        save_btn.pack(side="right")
        ttk.Button(actions, text="Cancel", command=dlg.destroy).pack(side="right", padx=(0, 8))

        refresh_preview()
        dlg.update_idletasks()
        root = self.winfo_toplevel()
        x = root.winfo_rootx() + max(20, (root.winfo_width() - dlg.winfo_width()) // 2)
        y = root.winfo_rooty() + max(20, (root.winfo_height() - dlg.winfo_height()) // 2)
        dlg.geometry(f"+{x}+{y}")

    def randomize_code(self):
        self.lock_now(send_cmd=self.is_open, announce=False)
        self.sequence = generate_door_sequences(self.classes, num_doors=1, seq_len=SEQ_LEN)[0]
        self.clear_window(announce=False)
        self._refresh_sequence_ui()
        pretty = " → ".join(gesture_short(g) for g in self.sequence)
        self.status_cb(f"New random house code: {pretty}", TEXT)

    def toggle_code(self):
        new_val = not self.show_code.get()
        self.show_code.set(new_val)
        self.hide_btn.configure(text="Hide Code" if new_val else "Show Code")
        self._refresh_sequence_ui()

    def clear_window(self, announce=True):
        self.window.clear()
        self._refresh_window_ui()
        if not self.is_open:
            self.matched = 0
            self.status_lbl.configure(text="Locked", bg=SUBTLE, fg=MUTED)
            self._refresh_sequence_ui()
        if announce:
            self.status_cb("House input buffer cleared.")

    def handle_gesture(self, name, source="serial"):
        if self.is_open:
            self.status_cb("House door is already open — waiting for auto-close.", MUTED)
            return

        self.window.append(name)
        self.last_gesture_lbl.configure(text=f"{gesture_glyph(name)}  {gesture_short(name)}", fg=YELLOW)
        self._refresh_window_ui()

        m = matched_prefix_length(self.window, self.sequence)
        if m == SEQ_LEN:
            self.unlock()
        else:
            self.matched = m
            if m > 0:
                self.status_lbl.configure(text=f"{m} / {SEQ_LEN}", bg=GREEN_BG, fg=GREEN_DARK)
            else:
                self.status_lbl.configure(text="Locked", bg=SUBTLE, fg=MUTED)
            self._refresh_sequence_ui()
            src = "Serial" if source == "serial" else "Test"
            self.status_cb(f"House ({src}): {gesture_short(name)}")

    def unlock(self):
        self.stop_all_timers()
        self.is_open = True
        self.matched = SEQ_LEN
        self.window.clear()
        self._refresh_window_ui()
        self._refresh_sequence_ui()
        self.top_bar.configure(bg=GREEN)
        self.bell()

        sent = self.send_serial_cb(SERVO_CMD_OPEN)
        if sent:
            self.status_cb("House door unlocked! Servo actuated (auto-closing in 4s).", GREEN_DARK)
        else:
            self.status_cb("House door unlocked! (Connect STM32 to actuate servo.)", GREEN_DARK)

        self._start_anim(target=1.0, duration=0.85)
        self._close_deadline = time.monotonic() + HOUSE_AUTO_CLOSE_S
        self._tick_auto_close()

    def lock_now(self, send_cmd=True, announce=True):
        was_open = self.is_open
        if self._close_tick_id is not None:
            self.after_cancel(self._close_tick_id)
            self._close_tick_id = None
        self.is_open = False
        self.matched = 0
        self.window.clear()
        self._refresh_window_ui()
        self._refresh_sequence_ui()
        self.status_lbl.configure(text="Locked", bg=SUBTLE, fg=MUTED)

        if self.progress > 0.01:
            self._start_anim(target=0.0, duration=0.65)
        else:
            self.progress = 0.0
            self.redraw()

        if send_cmd:
            self.send_serial_cb(SERVO_CMD_CLOSE)
        if announce and was_open:
            self.status_cb("House door locked.", TEXT)

    def _tick_auto_close(self):
        if not self.is_open:
            self._close_tick_id = None
            return
        rem = self._close_deadline - time.monotonic()
        if rem <= 0:
            self._close_tick_id = None
            self.lock_now(send_cmd=False, announce=False)
            self.status_cb("House door auto-closed.", MUTED)
            return
        secs = max(1, int(math.ceil(rem)))
        self.status_lbl.configure(text=f"Open · {secs}s", bg=GREEN, fg=WHITE)
        self._close_tick_id = self.after(120, self._tick_auto_close)

    def _start_anim(self, target, duration):
        if self._anim_id is not None:
            self.after_cancel(self._anim_id)
            self._anim_id = None
        self._anim_from = self.progress
        self._anim_target = target
        self._anim_start = time.monotonic()
        self._anim_dur = max(0.05, duration)
        self._step_anim()

    def _step_anim(self):
        elapsed = time.monotonic() - self._anim_start
        t = min(1.0, elapsed / self._anim_dur)
        ease = 1.0 - (1.0 - t) ** 4
        self.progress = self._anim_from + (self._anim_target - self._anim_from) * ease
        self.redraw()
        if t < 1.0:
            self._anim_id = self.after(14, self._step_anim)
        else:
            self._anim_id = None
            self.progress = self._anim_target
            self.redraw()

    def _refresh_window_ui(self):
        items = list(self.window)
        for i, lbl in enumerate(self.window_slots):
            if i < len(items):
                name = items[i]
                lbl.configure(
                    text=f"{gesture_glyph(name)} {gesture_short(name)}",
                    bg=GREEN_BG, fg=TEXT, highlightbackground=GREEN
                )
            else:
                lbl.configure(text=f"{i + 1}", bg=SUBTLE, fg=MUTED, highlightbackground=BORDER)

    def _refresh_sequence_ui(self):
        for i, (cell, icon_canvas) in enumerate(self.step_cards):
            is_done = self.is_open or i < self.matched
            is_next = (not self.is_open) and (i == self.matched)

            if self.is_open or is_done:
                bg, border, b_thick = GREEN_BG, GREEN, 2
            elif is_next:
                bg, border, b_thick = WHITE, CYAN, 3
            else:
                bg, border, b_thick = WHITE, BORDER, 2

            cell.configure(bg=bg, highlightbackground=border, highlightthickness=b_thick)
            icon_canvas.configure(bg=bg)
            self._draw_step_icon(i)

    @staticmethod
    def _draw_gesture_symbol(c, cls_name, fg, accent):
        c.delete("all")
        w = c.winfo_width()
        h = c.winfo_height()
        if w <= 1:
            w = int(c["width"])
        if h <= 1:
            h = int(c["height"])
        cx, cy = w / 2.0, h / 2.0
        s = min(w, h)

        stroke = max(10, int(s * 0.145))
        head = (int(s * 0.28), int(s * 0.34), int(s * 0.22))

        if cls_name == "DOWN":
            span = s * 0.42
            bar_w = max(12, int(s * 0.18))
            c.create_line(
                cx - bar_w * 0.5, cy - span - s * 0.04,
                cx + bar_w * 0.5, cy - span - s * 0.04,
                fill=accent, width=max(4, int(s * 0.04)), capstyle=tk.ROUND
            )
            c.create_line(
                cx, cy - span + s * 0.03,
                cx, cy + span,
                fill=fg, width=stroke, arrow=tk.LAST, arrowshape=head, capstyle=tk.ROUND
            )
        elif cls_name == "DIAGONAL_DOWN_RIGHT":
            d = s * 0.37
            c.create_line(
                cx - d, cy - d,
                cx + d, cy + d,
                fill=fg, width=stroke, arrow=tk.LAST, arrowshape=head, capstyle=tk.ROUND
            )
            dot = max(5, int(s * 0.055))
            c.create_oval(cx - d - dot, cy - d - dot, cx - d + dot, cy - d + dot, fill=accent, outline="")
        elif cls_name == "DIAGONAL_DOWN_LEFT":
            d = s * 0.37
            c.create_line(
                cx + d, cy - d,
                cx - d, cy + d,
                fill=fg, width=stroke, arrow=tk.LAST, arrowshape=head, capstyle=tk.ROUND
            )
            dot = max(5, int(s * 0.055))
            c.create_oval(cx + d - dot, cy - d - dot, cx + d + dot, cy - d + dot, fill=accent, outline="")
        elif cls_name == "PUSH":
            r_out = s * 0.41
            r_in = s * 0.145
            ring_w = max(6, int(s * 0.065))
            c.create_oval(
                cx - r_out, cy - r_out, cx + r_out, cy + r_out,
                outline=accent, width=ring_w
            )
            c.create_oval(
                cx - r_in, cy - r_in, cx + r_in, cy + r_in,
                fill=fg, outline=""
            )
            in_stroke = max(6, int(s * 0.07))
            in_head = (int(s * 0.12), int(s * 0.15), int(s * 0.10))
            outer = s * 0.43
            inner = s * 0.18
            for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
                c.create_line(
                    cx + dx * outer, cy + dy * outer,
                    cx + dx * inner, cy + dy * inner,
                    fill=fg, width=in_stroke, arrow=tk.LAST, arrowshape=in_head, capstyle=tk.ROUND
                )
        else:
            c.create_text(cx, cy, text=gesture_glyph(cls_name), fill=fg, font=("Segoe UI", int(s * 0.45), "bold"))

    def _draw_step_icon(self, idx):
        cell, c = self.step_cards[idx]
        show = self.show_code.get()
        is_done = self.is_open or idx < self.matched
        is_next = (not self.is_open) and (idx == self.matched)

        if self.is_open or is_done:
            fg, accent = GREEN_DARK, GREEN
        elif is_next:
            fg, accent = NAVY, CYAN
        else:
            fg, accent = "#3E5673", "#9BB4CE"

        if not show and not is_done:
            c.delete("all")
            w = c.winfo_width() if c.winfo_width() > 1 else int(c["width"])
            h = c.winfo_height() if c.winfo_height() > 1 else int(c["height"])
            cx, cy, s = w / 2.0, h / 2.0, min(w, h)
            r = s * 0.24
            c.create_oval(cx - r, cy - r, cx + r, cy + r, fill=SUBTLE, outline=BORDER, width=4)
            c.create_text(cx, cy, text="?", fill=MUTED, font=("Segoe UI", max(22, int(s * 0.28)), "bold"))
            return

        self._draw_gesture_symbol(c, self.sequence[idx], fg, accent)

    def redraw(self):
        c = self.canvas
        c.delete("all")
        w = max(230, c.winfo_width())
        h = max(230, c.winfo_height())

        cx = w / 2.0
        ground_y = h - 24

        # Ground line
        c.create_line(18, ground_y, w - 18, ground_y, fill=BORDER, width=2)

        # Compact house body proportions sized to right-hand panel
        house_w = min(194, max(150, w - 48))
        house_h = min(145, max(112, h - 104))
        hx0, hx1 = cx - house_w / 2.0, cx + house_w / 2.0
        hy0, hy1 = ground_y - house_h, ground_y

        # Chimney
        c.create_rectangle(hx1 - 42, hy0 - 46, hx1 - 22, hy0 - 6, fill=NAVY_SOFT, outline="")

        # House walls
        c.create_rectangle(hx0, hy0, hx1, hy1, fill=WHITE, outline=NAVY, width=2)

        # Pitched roof
        roof_peak_y = max(16, hy0 - 58)
        c.create_polygon(
            hx0 - 16, hy0 + 4,
            cx, roof_peak_y,
            hx1 + 16, hy0 + 4,
            fill=NAVY, outline=""
        )
        trim_col = GREEN if self.is_open else CYAN
        c.create_line(hx0 - 13, hy0 + 4, cx, roof_peak_y + 4, hx1 + 13, hy0 + 4, fill=trim_col, width=3)

        # Two side windows (warm glow when house is unlocked)
        win_fill = blend_hex("#DCE6F2", "#FFF3B0", self.progress)
        win_outline = blend_hex(NAVY, GREEN, self.progress)
        win_sz = 30
        for wx0 in (hx0 + 14, hx1 - 14 - win_sz):
            wy0 = hy0 + 28
            wx1, wy1 = wx0 + win_sz, wy0 + win_sz
            c.create_rectangle(wx0, wy0, wx1, wy1, fill=win_fill, outline=win_outline, width=2)
            c.create_line((wx0 + wx1) / 2, wy0, (wx0 + wx1) / 2, wy1, fill=win_outline, width=1)
            c.create_line(wx0, (wy0 + wy1) / 2, wx1, (wy0 + wy1) / 2, fill=win_outline, width=1)

        # Centered Front Door
        door_w = 56
        door_h = min(100, house_h - 24)
        dx0, dx1 = cx - door_w / 2.0, cx + door_w / 2.0
        dy0, dy1 = hy1 - door_h, hy1

        open_t = self.progress
        opening_col = blend_hex("#DCE6F2", GREEN_BG, open_t)
        frame_col = blend_hex(NAVY, GREEN, open_t) if self.is_open else NAVY
        c.create_rectangle(dx0, dy0, dx1, dy1, fill=opening_col, outline=frame_col, width=2)

        if open_t > 0.42:
            alpha = (open_t - 0.42) / 0.58
            bx, by = cx + 5, (dy0 + dy1) / 2.0
            badge_col = blend_hex(opening_col, GREEN, alpha)
            c.create_oval(bx - 12, by - 12, bx + 12, by + 12, fill=badge_col, outline="")
            c.create_text(bx, by + 1, text="✓", fill=WHITE, font=("Segoe UI", 12, "bold"))

        # Swinging front door leaf (hinged on left)
        angle = open_t * math.radians(82)
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        leaf_w = max(4.0, door_w * cos_a)
        persp = 7.0 * sin_a

        c.create_polygon(
            dx0, dy0,
            dx0 + leaf_w, dy0 + persp,
            dx0 + leaf_w, dy1 - persp * 0.4,
            dx0, dy1,
            fill=blend_hex(NAVY, NAVY_SOFT, sin_a * 0.6), outline=""
        )

        # Door handle
        if cos_a > 0.25:
            kx = dx0 + 0.82 * leaf_w
            ky = (dy0 + dy1) / 2.0 + 4
            kr = max(2.0, 3.6 * cos_a)
            c.create_oval(kx - kr, ky - 3.6, kx + kr, ky + 3.6, fill=YELLOW if not self.is_open else GREEN, outline="")

        # Doorstep
        c.create_rectangle(dx0 - 8, ground_y - 4, dx1 + 8, ground_y + 2, fill=BORDER, outline="")


# --------------------------------------------------------------------------- #
# Main Application                                                            #
# --------------------------------------------------------------------------- #
class DoorLockApp(tk.Tk):
    def __init__(self, initial_port=None, initial_baud=115200):
        super().__init__()
        self.title("Gesture Lock")
        self.configure(bg=BG)
        self.minsize(980, 690)

        self.classes = load_classes()
        self.window = deque(maxlen=SEQ_LEN)
        self.q = queue.Queue()
        self.reader = None
        self.mode = "lock"          # "lock" | "house" | "game"
        self.show_codes = tk.BooleanVar(value=True)
        self.initial_port = initial_port
        self.initial_baud = str(initial_baud)

        self._configure_styles()
        self._build_ui()
        self.refresh_ports()
        self.randomize_and_reset(log_msg=False)
        self.set_status("Ready — connect a serial port or use the test gestures below.")

        self._poll_id = self.after(30, self._poll_queue)
        self.protocol("WM_DELETE_WINDOW", self.on_close)

    def _configure_styles(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure(".", background=BG, foreground=TEXT, fieldbackground=WHITE, font=("Segoe UI", 9))

        s.configure(
            "TButton", background=WHITE, foreground=TEXT,
            bordercolor=BORDER, lightcolor=WHITE, darkcolor=BORDER,
            padding=(12, 6), font=("Segoe UI", 9, "bold")
        )
        s.map(
            "TButton",
            background=[("active", CYAN_BG), ("disabled", SUBTLE)],
            bordercolor=[("active", CYAN)],
            foreground=[("disabled", "#9AA7B8")]
        )

        # Primary Connect button (Cyan on Navy header)
        s.configure(
            "Cyan.TButton", background=CYAN, foreground=NAVY,
            bordercolor=CYAN, lightcolor=CYAN, darkcolor=CYAN,
            padding=(14, 6), font=("Segoe UI", 9, "bold")
        )
        s.map("Cyan.TButton", background=[("active", "#63C7F0")])

        # Signature Yellow CTA button (Change Sequences & Reset)
        s.configure(
            "Yellow.TButton", background=YELLOW, foreground=NAVY,
            bordercolor=YELLOW, lightcolor=YELLOW, darkcolor=YELLOW,
            padding=(14, 6), font=("Segoe UI", 9, "bold")
        )
        s.map("Yellow.TButton", background=[("active", YELLOW_HOVER)])

        # Magenta Mode Toggle button (Game Mode)
        s.configure(
            "Magenta.TButton", background=MAGENTA, foreground=WHITE,
            bordercolor=MAGENTA, lightcolor=MAGENTA, darkcolor=MAGENTA,
            padding=(12, 6), font=("Segoe UI", 9, "bold")
        )
        s.map("Magenta.TButton", background=[("active", "#FF249B")])

        # Green Mode Toggle button (House Mode)
        s.configure(
            "Green.TButton", background=GREEN, foreground=WHITE,
            bordercolor=GREEN, lightcolor=GREEN, darkcolor=GREEN,
            padding=(12, 6), font=("Segoe UI", 9, "bold")
        )
        s.map("Green.TButton", background=[("active", "#5CC483")])

        # Ghost button on Navy header
        s.configure(
            "NavGhost.TButton", background=NAVY_SOFT, foreground=WHITE,
            bordercolor="#1C4678", lightcolor=NAVY_SOFT, darkcolor="#1C4678",
            padding=(12, 6), font=("Segoe UI", 9, "bold")
        )
        s.map("NavGhost.TButton", background=[("active", "#13427A")], bordercolor=[("active", CYAN)])

        # Soft simulator pill button
        s.configure(
            "Sim.TButton", background=SUBTLE, foreground=TEXT,
            bordercolor=BORDER, lightcolor=SUBTLE, darkcolor=BORDER,
            padding=(6, 5), font=("Segoe UI", 8, "bold")
        )
        s.map("Sim.TButton", background=[("active", CYAN_BG)], bordercolor=[("active", CYAN)])

        s.configure(
            "TCombobox", fieldbackground=WHITE, background=SUBTLE,
            foreground=TEXT, bordercolor="#B8C7DC", arrowcolor=NAVY
        )
        s.map(
            "TCombobox",
            fieldbackground=[("readonly", WHITE)],
            foreground=[("readonly", TEXT)],
            selectbackground=[("readonly", CYAN_BG)],
            selectforeground=[("readonly", TEXT)],
        )
        self.option_add("*TCombobox*Listbox.background", WHITE)
        self.option_add("*TCombobox*Listbox.foreground", TEXT)
        self.option_add("*TCombobox*Listbox.selectBackground", CYAN)
        self.option_add("*TCombobox*Listbox.selectForeground", WHITE)

    def _build_ui(self):
        # ---- 1. Clean Navy Top Bar ----
        nav = tk.Frame(self, bg=NAVY, padx=18, pady=12)
        nav.pack(fill="x")

        tk.Label(
            nav, text="Gesture Lock", bg=NAVY, fg=WHITE,
            font=("Segoe UI", 15, "bold")
        ).pack(side="left")

        # Serial controls right inside the clean top bar
        serial_grp = tk.Frame(nav, bg=NAVY)
        serial_grp.pack(side="left", padx=(24, 0))

        self.port_cb = ttk.Combobox(serial_grp, width=22, state="readonly")
        self.port_cb.pack(side="left")
        ttk.Button(serial_grp, text="↻", width=3, style="NavGhost.TButton", command=self.refresh_ports).pack(
            side="left", padx=(4, 6)
        )
        self.baud_cb = ttk.Combobox(serial_grp, width=7, state="readonly", values=BAUDS)
        self.baud_cb.set(self.initial_baud if self.initial_baud in BAUDS else "115200")
        self.baud_cb.pack(side="left", padx=(0, 6))

        self.conn_btn = ttk.Button(serial_grp, text="Connect", style="Cyan.TButton", command=self.toggle_connect)
        self.conn_btn.pack(side="left")

        self.conn_dot = tk.Label(serial_grp, text="●", bg=NAVY, fg="#567294", font=("Segoe UI", 11))
        self.conn_dot.pack(side="left", padx=(8, 0))

        # Right-side action buttons
        self.mode_btn = ttk.Button(
            nav, text="Game Mode", style="Magenta.TButton", command=self.toggle_game_mode
        )
        self.mode_btn.pack(side="right")

        self.house_btn = ttk.Button(
            nav, text="House Mode", style="Green.TButton", command=self.toggle_house_mode
        )
        self.house_btn.pack(side="right", padx=(0, 8))

        self.lock_nav_grp = tk.Frame(nav, bg=NAVY)
        self.lock_nav_grp.pack(side="right", padx=(0, 8))

        self.reset_btn = ttk.Button(
            self.lock_nav_grp, text="New Codes",
            style="Yellow.TButton", command=self.randomize_and_reset
        )
        self.reset_btn.pack(side="right")

        self.toggle_codes_btn = ttk.Button(
            self.lock_nav_grp, text="Hide Codes", style="NavGhost.TButton", command=self.toggle_codes
        )
        self.toggle_codes_btn.pack(side="right", padx=(0, 6))

        # Signature sleek 3px color accent line
        ribbon = tk.Canvas(self, height=3, bg=CYAN, highlightthickness=0)
        ribbon.pack(fill="x")
        ribbon.bind("<Configure>", lambda e: self._draw_ribbon(ribbon, e.width))

        # ---- Main Content Container (switches between Lock Mode & Game Mode) ----
        self.content = tk.Frame(self, bg=BG)
        self.content.pack(fill="both", expand=True)

        # ---- Lock Mode View ----
        self.lock_view = tk.Frame(self.content, bg=BG)
        self.lock_view.pack(fill="both", expand=True)

        # Minimal Sliding Window Strip
        feed = tk.Frame(self.lock_view, bg=WHITE, padx=16, pady=10, highlightbackground=BORDER, highlightthickness=1)
        feed.pack(fill="x", padx=18, pady=(16, 14))

        self.last_gesture_lbl = tk.Label(
            feed, text="Waiting for gesture…", bg=NAVY, fg=CYAN,
            font=("Segoe UI", 10, "bold"), padx=14, pady=7, width=22, anchor="w"
        )
        self.last_gesture_lbl.pack(side="left")

        slots_row = tk.Frame(feed, bg=WHITE)
        slots_row.pack(side="left", fill="x", expand=True, padx=(14, 12))
        self.window_slots = []
        for i in range(SEQ_LEN):
            slot = tk.Label(
                slots_row, text=f"{i + 1}", bg=SUBTLE, fg=MUTED,
                font=("Segoe UI", 9, "bold"), padx=8, pady=6,
                highlightbackground=BORDER, highlightthickness=1
            )
            slot.pack(side="left", expand=True, fill="x", padx=3)
            self.window_slots.append(slot)

        ttk.Button(feed, text="Clear", command=self.clear_window).pack(side="right")

        # Main Stage: 3 Doors
        doors_stage = tk.Frame(self.lock_view, bg=BG)
        doors_stage.pack(fill="both", expand=True, padx=18)

        initial_seqs = generate_door_sequences(self.classes)
        self.doors = []
        for i in range(NUM_DOORS):
            door = DoorWidget(doors_stage, i, DOOR_THEMES[i], initial_seqs[i], self.show_codes)
            door.pack(side="left", expand=True, fill="both", padx=(0 if i == 0 else 14, 0))
            self.doors.append(door)

        # ---- Alternative House Mode View (hidden until toggled) ----
        self.house_view = HouseModeView(self.content, self.classes, self.set_status, self.send_serial)

        # ---- Alternative Game Mode View (hidden until toggled) ----
        self.game_view = GameModeView(self.content, self.classes, self.set_status)
        self.game_view.stop_all_timers()

        # ---- 4. Compact Test Input Strip ----
        sim = tk.Frame(self, bg=WHITE, padx=14, pady=10, highlightbackground=BORDER, highlightthickness=1)
        sim.pack(fill="x", padx=18, pady=(14, 10))

        tk.Label(
            sim, text="Test Input", bg=WHITE, fg=MUTED, font=("Segoe UI", 8, "bold")
        ).pack(anchor="w", pady=(0, 6))

        btn_grid = tk.Frame(sim, bg=WHITE)
        btn_grid.pack(fill="x")
        cols = len(self.classes)
        for idx, cls_name in enumerate(self.classes):
            r, c = divmod(idx, cols)
            btn = ttk.Button(
                btn_grid,
                text=f"{gesture_glyph(cls_name)}  {gesture_short(cls_name)}",
                style="Sim.TButton",
                command=lambda name=cls_name: self.on_gesture(name, source="sim"),
            )
            btn.grid(row=r, column=c, sticky="ew", padx=3, pady=2)
        for c in range(cols):
            btn_grid.columnconfigure(c, weight=1)

        # ---- 5. Minimal Status Footer ----
        self.status_bar = tk.Label(
            self, text="", bg=BG, fg=MUTED,
            font=("Segoe UI", 9), anchor="w", padx=20, pady=6
        )
        self.status_bar.pack(fill="x", side="bottom")

    @staticmethod
    def _draw_ribbon(canvas, width):
        canvas.delete("all")
        w = max(1, width)
        s1, s2 = int(w * 0.64), int(w * 0.85)
        canvas.create_rectangle(0, 0, s1, 3, fill=CYAN, outline="")
        canvas.create_rectangle(s1, 0, s2, 3, fill=YELLOW, outline="")
        canvas.create_rectangle(s2, 0, w, 3, fill=MAGENTA, outline="")

    # ----------------------------------------------------------------------- #
    # Controls & Actions                                                      #
    # ----------------------------------------------------------------------- #
    def set_status(self, text, color=MUTED):
        self.status_bar.configure(text=text, fg=color)

    def refresh_ports(self):
        ports = list_serial_ports()
        self.port_cb["values"] = ports
        pick = next((p for p in ports if self.initial_port and p.split(" — ")[0] == self.initial_port), None)
        if pick:
            self.port_cb.set(pick)
        elif ports and not self.port_cb.get():
            self.port_cb.set(ports[0])
        elif not ports:
            self.port_cb.set("")

    def toggle_connect(self):
        if self.reader:
            self.disconnect()
        else:
            self.connect()

    def connect(self):
        if serial is None:
            messagebox.showerror("Missing pyserial", "Install pyserial first:\n\npip install pyserial")
            return
        sel = self.port_cb.get()
        if not sel:
            messagebox.showwarning("No Serial Port", "No COM port found. Connect the device and click ↻.")
            return
        port = sel.split(" — ")[0]
        baud = int(self.baud_cb.get() or 115200)
        self.reader = SerialReader(port, baud, self.q)
        self.reader.start()
        self.conn_btn.configure(text="Disconnect")
        self.conn_dot.configure(fg=YELLOW)
        self.set_status(f"Connecting to {port}…", color=YELLOW_DARK)

    def disconnect(self):
        if self.reader:
            self.reader.stop()
            if self.reader.is_alive():
                self.reader.join(timeout=1.5)
            self.reader = None
        self.conn_btn.configure(text="Connect")
        self.conn_dot.configure(fg="#567294")
        self.set_status("Disconnected.")

    def toggle_game_mode(self):
        self.set_mode("lock" if self.mode == "game" else "game")

    def toggle_house_mode(self):
        self.set_mode("lock" if self.mode == "house" else "house")

    def set_mode(self, new_mode):
        if new_mode == self.mode:
            return

        # Cleanly leave current view
        if self.mode == "game":
            self.game_view.stop_all_timers()
            self.game_view.pack_forget()
        elif self.mode == "house":
            if self.house_view.is_open:
                self.house_view.lock_now(send_cmd=True, announce=False)
            self.house_view.stop_all_timers()
            self.house_view.pack_forget()
        else:
            self.lock_view.pack_forget()
            self.lock_nav_grp.pack_forget()

        self.mode = new_mode

        if new_mode == "lock":
            self.lock_view.pack(fill="both", expand=True)
            self.lock_nav_grp.pack(side="right", padx=(0, 8))
            self.house_btn.configure(text="House Mode", style="Green.TButton")
            self.mode_btn.configure(text="Game Mode", style="Magenta.TButton")
            self.set_status("Switched to 3-Door Lock Mode (servo inactive).")
        elif new_mode == "house":
            self.house_view.pack(fill="both", expand=True)
            self.house_btn.configure(text="← 3-Door", style="NavGhost.TButton")
            self.mode_btn.configure(text="Game Mode", style="Magenta.TButton")
            pretty = " → ".join(gesture_short(g) for g in self.house_view.sequence)
            self.set_status(f"House Mode (Servo Active) — Sequence: {pretty}", color=GREEN_DARK)
        else:
            self.game_view.pack(fill="both", expand=True)
            self.house_btn.configure(text="House Mode", style="Green.TButton")
            self.mode_btn.configure(text="← 3-Door", style="NavGhost.TButton")
            self.game_view.start_new_run()

    def toggle_codes(self):
        new_val = not self.show_codes.get()
        self.show_codes.set(new_val)
        self.toggle_codes_btn.configure(text="Hide Codes" if new_val else "Show Codes")
        for door in self.doors:
            door.refresh_sequence_ui()

    def send_serial(self, data):
        if self.reader is not None:
            self.reader.send(data)
            return True
        return False

    def randomize_and_reset(self, log_msg=True):
        seqs = generate_door_sequences(self.classes)
        self.window.clear()
        self.last_gesture_lbl.configure(text="Waiting for gesture…", fg="#8CB2D9")
        self._refresh_window_ui()
        for door, seq in zip(self.doors, seqs):
            door.set_sequence(seq)
        if log_msg:
            self.set_status("New random sequences generated and all doors reset.", color=TEXT)

    def clear_window(self):
        self.window.clear()
        self._refresh_window_ui()
        for door in self.doors:
            door.set_matched(0)
        self.set_status("Input buffer cleared.")

    # ----------------------------------------------------------------------- #
    # Gesture Processing & Matching                                           #
    # ----------------------------------------------------------------------- #
    def _refresh_window_ui(self):
        items = list(self.window)
        for i, lbl in enumerate(self.window_slots):
            if i < len(items):
                name = items[i]
                lbl.configure(
                    text=f"{gesture_glyph(name)} {gesture_short(name)}",
                    bg=CYAN_BG, fg=TEXT, highlightbackground=CYAN
                )
            else:
                lbl.configure(text=f"{i + 1}", bg=SUBTLE, fg=MUTED, highlightbackground=BORDER)

    def on_gesture(self, name, source="serial"):
        if self.mode == "game":
            self.game_view.handle_gesture(name, source=source)
            return
        if self.mode == "house":
            self.house_view.handle_gesture(name, source=source)
            return

        self.window.append(name)
        self.last_gesture_lbl.configure(text=f"{gesture_glyph(name)}  {gesture_short(name)}", fg=YELLOW)
        self._refresh_window_ui()

        unlocked_now = []
        for door in self.doors:
            if door.unlocked:
                continue
            m = matched_prefix_length(self.window, door.sequence)
            if m == SEQ_LEN:
                door.unlock()
                unlocked_now.append(door.theme["title"])
            else:
                door.set_matched(m)

        if unlocked_now:
            self.window.clear()
            self._refresh_window_ui()
            for door in self.doors:
                if not door.unlocked:
                    door.set_matched(0)
            self.bell()
            if all(d.unlocked for d in self.doors):
                self.set_status(f"{', '.join(unlocked_now)} unlocked — all doors are open!", color=GREEN_DARK)
            else:
                self.set_status(f"{', '.join(unlocked_now)} unlocked!", color=GREEN_DARK)
        else:
            src = "Serial" if source == "serial" else "Test"
            self.set_status(f"{src}: {name}")

    # ----------------------------------------------------------------------- #
    # Serial Queue Polling                                                    #
    # ----------------------------------------------------------------------- #
    def _poll_queue(self):
        try:
            for _ in range(100):
                kind, payload = self.q.get_nowait()
                if kind == "line":
                    parsed = parse_gesture_line(payload, self.classes)
                    if parsed:
                        if parsed[0] == "gesture":
                            self.on_gesture(parsed[1], source="serial")
                        elif parsed[0] == "msg":
                            self.set_status(f"Device: {parsed[1]}", color=CYAN_DARK)
                elif kind == "connected":
                    self.conn_dot.configure(fg=GREEN)
                    self.set_status(f"Connected to {payload}", color=GREEN_DARK)
                elif kind == "error":
                    self.set_status(payload, color=MAGENTA_DARK)
                    messagebox.showerror("Serial Error", payload)
                    self.disconnect()
                elif kind == "disconnected":
                    if self.reader is not None:
                        self.disconnect()
        except queue.Empty:
            pass
        self._poll_id = self.after(30, self._poll_queue)

    def on_close(self):
        self.disconnect()
        self.house_view.stop_all_timers()
        self.game_view.stop_all_timers()
        if self._poll_id is not None:
            self.after_cancel(self._poll_id)
        self.destroy()


def main():
    parser = argparse.ArgumentParser(description="3-Door Gesture Lock interface (Tkinter).")
    parser.add_argument("--port", help="Pre-select serial port (e.g. COM5)")
    parser.add_argument("--baud", type=int, default=115200, help="Serial baud rate (default: 115200)")
    args = parser.parse_args()

    app = DoorLockApp(initial_port=args.port, initial_baud=args.baud)
    app.mainloop()


if __name__ == "__main__":
    main()
