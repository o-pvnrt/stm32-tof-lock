#!/usr/bin/env python3
"""
telecommande.py - Gestes sans contact : reconnaissance et télécommande (tkinter).

La carte, en mode reconnaissance (APP_MODE_NANOEDGE, avec votre librairie), envoie une ligne par geste
reconnu (« @GESTE,droite,93,nanoedge,regles=droite,trames=9 ») et la
position de la main 15 fois par seconde (« @MAIN,x,y,distance,zones »). Cet outil :
  - affiche le geste reconnu en grand, sa confiance, sa source et l'avis des règles ;
  - montre la main en direct sur la grille 8x8 (point clair = main proche) ;
  - transforme les gestes en touches du clavier : diaporama, lecteur vidéo, flèches
    (pip install pyautogui) ;
  - corrige l'orientation de la carte (inverser gauche/droite, haut/bas, échanger les axes) : le point de
    la main suit alors la main à l'écran, et l'avis des règles est renommé de la même façon. Le geste
    reconnu par NanoEdge n'est pas touché : ses noms sont ceux des classes de la collecte, déjà justes.

La collecte des gestes pour NanoEdge AI Studio se fait avec gestes_logger_gui.py.

Utilisation :
    python telecommande.py            # carte réelle (115200 bauds)
    python telecommande.py --demo     # gestes simulés, sans carte
    python telecommande.py --inverser-gd --inverser-hb --echanger-axes   # orientation (aussi dans la fenêtre)

Dépendances : pip install pyserial pyautogui  (tkinter est fourni avec Python sous Windows)
"""
import argparse
import math
import queue
import random
import threading
import time
import tkinter as tk
from tkinter import messagebox, ttk

try:
    import serial
    import serial.tools.list_ports
except ImportError:          # le mode --demo fonctionne sans pyserial
    serial = None
try:
    import pyautogui
except Exception:            # noqa: BLE001 - absent, ou pas d'écran disponible
    pyautogui = None


CLASSES = ["gauche", "droite", "haut", "bas", "pousser"]
GLYPH = {"gauche": "←", "droite": "→", "haut": "↑", "bas": "↓", "pousser": "◉", "?": "?"}
FAR_MM = 350                 # GEST_FAR_MM de Inc/app_config.h : au-delà, c'est le fond
BAUDS = ["115200", "230400", "460800", "921600"]
KEYS = ["(aucune)", "right", "left", "up", "down", "space", "pagedown", "pageup", "enter",
        "f5", "esc", "playpause", "volumeup", "volumedown", "nexttrack", "prevtrack"]
PRESETS = {
    "Diaporama": {"droite": "right", "gauche": "left", "haut": "f5", "bas": "esc", "pousser": "space"},
    "Lecteur vidéo": {"droite": "nexttrack", "gauche": "prevtrack", "haut": "volumeup",
                      "bas": "volumedown", "pousser": "playpause"},
    "Flèches": {"droite": "right", "gauche": "left", "haut": "up", "bas": "down", "pousser": "enter"},
}
HAND_TIMEOUT_S = 0.4         # sans « @MAIN » depuis ce délai : main considérée absente

PALETTE = [(68, 1, 84), (59, 82, 139), (33, 145, 140), (94, 201, 98), (253, 231, 37)]
BG_CELL = "#1e2127"
BG = "#2b2f36"
FG = "#e6e6e6"
MUTED = "#9aa0a6"
ACCENT = "#4fc3f7"
REC = "#ef5350"
WARN = "#ffb74d"
OKC = "#81c784"


# Orientation : le sens des axes du capteur dépend de la façon dont la carte est posée. La position de la
# main (@MAIN) et l'avis des règles (regles=...) sont dans les axes du capteur : l'interface les corrige
# pour qu'ils correspondent à ce que voit la personne. Le geste NanoEdge porte le nom d'une classe de la
# collecte : il est déjà juste et n'est pas renommé. Échanger les axes, puis inverser : 8 orientations.
DIRECTIONS = {"gauche": (-1, 0), "droite": (1, 0), "haut": (0, -1), "bas": (0, 1)}


def orient_gesture(name, flip_x=False, flip_y=False, swap=False):
    """Nom du geste vu par la personne ; « pousser », « ? »… ne changent pas."""
    if name not in DIRECTIONS:
        return name
    x, y = DIRECTIONS[name]
    if swap:
        x, y = y, x
    if flip_x:
        x = -x
    if flip_y:
        y = -y
    return next(n for n, v in DIRECTIONS.items() if v == (x, y))


def orient_point(x, y, flip_x=False, flip_y=False, swap=False):
    """Position de la main (0..100) vue par la personne, avec la même transformation que les gestes."""
    if swap:
        x, y = y, x
    if flip_x:
        x = 100 - x
    if flip_y:
        y = 100 - y
    return x, y


def near_color(d_mm):
    """Distance en mm -> couleur : main proche = clair, main loin = sombre."""
    t = max(0.0, min(1.0, 1.0 - d_mm / FAR_MM))
    x = t * (len(PALETTE) - 1)
    i = min(int(x), len(PALETTE) - 2)
    f = x - i
    a, b = PALETTE[i], PALETTE[i + 1]
    return "#%02x%02x%02x" % tuple(int(a[k] + (b[k] - a[k]) * f) for k in range(3))


def parse_line(line):
    """('msg', texte) | ('geste', dict) | ('main', (x, y, d, zones) ou None) | None pour le reste."""
    line = line.strip()
    if not line:
        return None
    if line.startswith("#"):
        return ("msg", line.lstrip("# ").strip())
    if line.startswith("@MAIN,"):
        parts = line.split(",")
        if parts[1] == "-":
            return ("main", None)
        try:
            return ("main", tuple(int(v) for v in parts[1:5]))
        except ValueError:
            return None
    if line.startswith("@GESTE,"):
        parts = line.split(",")
        if len(parts) < 4:
            return None
        info = {"name": parts[1], "conf": int(parts[2]) if parts[2].isdigit() else 0, "source": parts[3],
                "rules": "", "trames": 0}
        for p in parts[4:]:
            k, _, v = p.partition("=")
            if k == "regles":
                info["rules"] = v
            elif k == "trames" and v.isdigit():
                info["trames"] = int(v)
        return ("geste", info)
    return None


# --------------------------------------------------------------------------- #
# Sources de données                                                          #
# --------------------------------------------------------------------------- #
class SerialSource(threading.Thread):
    def __init__(self, port, baud, out_q):
        super().__init__(daemon=True)
        self.port, self.baud, self.q = port, baud, out_q
        self.stop_evt = threading.Event()

    def run(self):
        ser = None
        for attempt in range(10):     # Windows : "Accès refusé" tant qu'un autre programme tient le port
            try:
                ser = serial.Serial(self.port, self.baud, timeout=0.2)
                break
            except serial.SerialException as e:
                busy = any(s in str(e) for s in ("PermissionError", "Acc", "denied", "busy"))
                if not busy or attempt == 9 or self.stop_evt.is_set():
                    msg = f"Ouverture de {self.port} impossible : {e}"
                    if busy:
                        msg += ("\n→ Le port est déjà utilisé par un autre programme : ferme Tera Term, "
                                "l'outil de collecte ou la console série de STM32CubeIDE.")
                    self.q.put(("error", msg))
                    return
                time.sleep(0.2)
        self.q.put(("connected", f"{self.port} @ {self.baud} bauds"))
        try:
            while not self.stop_evt.is_set():
                raw = ser.readline()
                if raw:
                    self.q.put(("line", raw.decode("ascii", errors="ignore")))
        except Exception as e:  # noqa: BLE001
            self.q.put(("error", f"Liaison série perdue : {e}"))
        finally:
            ser.close()

    def stop(self):
        self.stop_evt.set()


class DemoSource(threading.Thread):
    """Simule la carte en mode reconnaissance : la main traverse le champ (@MAIN), puis le geste (@GESTE)."""

    def __init__(self, out_q):
        super().__init__(daemon=True)
        self.q = out_q
        self.stop_evt = threading.Event()

    @staticmethod
    def path(g, n):
        """Positions (x, y 0..100, distance mm, zones) d'un geste de n trames."""
        off = random.uniform(-10, 10)
        d0 = random.uniform(150, 250)
        out = []
        for k in range(n):
            t = k / (n - 1)
            pos = 5 + 90 * t
            if g == "droite":
                x, y, d, z = pos, 50 + off, d0, 10
            elif g == "gauche":
                x, y, d, z = 100 - pos, 50 + off, d0, 10
            elif g == "bas":
                x, y, d, z = 50 + off, pos, d0, 10
            elif g == "haut":
                x, y, d, z = 50 + off, 100 - pos, d0, 10
            else:
                x, y, d, z = 50 + off, 50, 330 - 220 * math.sin(math.pi * t), 8 + 12 * math.sin(math.pi * t)
            out.append((int(x), int(y), int(d), int(z)))
        return out

    def run(self):
        self.q.put(("connected", "DÉMO (gestes simulés)"))
        self.q.put(("line", "# Gestes : mode DEMO (reconnaissance simulee)\n"))
        while not self.stop_evt.is_set():
            g = random.choice(CLASSES)
            n = random.randint(6, 14)
            for p in self.path(g, n):
                if self.stop_evt.is_set():
                    return
                self.q.put(("line", "@MAIN,%d,%d,%d,%d\n" % p))
                time.sleep(1 / 15)
            self.q.put(("line", "@MAIN,-\n"))
            self.q.put(("line", f"@GESTE,{g},{random.randint(70, 99)},demo,regles={g},trames={n}\n"))
            for _ in range(15):
                if self.stop_evt.is_set():
                    return
                time.sleep(0.1)

    def stop(self):
        self.stop_evt.set()


# --------------------------------------------------------------------------- #
# Interface                                                                   #
# --------------------------------------------------------------------------- #
class App(tk.Tk):
    CELL = 36

    def __init__(self, demo=False, flip_x=False, flip_y=False, swap=False):
        super().__init__()
        self.title("Gestes sans contact · reconnaissance et télécommande")
        self.configure(bg=BG)
        self.minsize(900, 600)
        self.demo = demo
        self.q = queue.Queue()
        self.source = None
        self.remote_on = tk.BooleanVar(value=False)
        self.preset = tk.StringVar(value="Diaporama")
        self.key_vars = {g: tk.StringVar(value=PRESETS["Diaporama"][g]) for g in CLASSES}
        self.history = []
        self.last_gesture_t = 0.0
        self.hand = None
        self.hand_t = 0.0
        self.flip_x = tk.BooleanVar(value=flip_x)
        self.flip_y = tk.BooleanVar(value=flip_y)
        self.swap = tk.BooleanVar(value=swap)
        self._style()
        self._build()
        self.refresh_ports()
        if pyautogui is None:
            self.add_log("Télécommande indisponible : pip install pyautogui", "warn")
        self._poll_id = self.after(30, self.poll)
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        if demo:
            self.connect()

    # ---- apparence -------------------------------------------------------
    def _style(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure(".", background=BG, foreground=FG, fieldbackground="#3a3f47")
        s.configure("TLabelframe", background=BG, foreground=MUTED, bordercolor="#444a53")
        s.configure("TLabelframe.Label", background=BG, foreground=MUTED)
        s.configure("TButton", background="#3a3f47", foreground=FG, bordercolor="#444a53", padding=6)
        s.map("TButton", background=[("active", "#4a505a"), ("disabled", "#30343b")],
              foreground=[("disabled", "#6b7078")])
        s.configure("Accent.TButton", background="#1f6f8b")
        s.map("Accent.TButton", background=[("active", "#2a87a8")])
        s.configure("TCheckbutton", background=BG, foreground=FG, indicatorbackground="#3a3f47")
        s.map("TCheckbutton", background=[("active", BG)],
              indicatorbackground=[("selected", ACCENT), ("!selected", "#3a3f47")])
        s.map("TCombobox", fieldbackground=[("readonly", "#3a3f47")], foreground=[("readonly", FG)],
              selectbackground=[("readonly", "#3a3f47")], selectforeground=[("readonly", FG)])
        self.option_add("*TCombobox*Listbox.background", "#3a3f47")
        self.option_add("*TCombobox*Listbox.foreground", FG)
        s.configure("Muted.TLabel", foreground=MUTED)

    # ---- construction ----------------------------------------------------
    def _build(self):
        top = ttk.Frame(self, padding=(12, 10))
        top.pack(fill="x")
        ttk.Label(top, text="Port").pack(side="left")
        self.port_cb = ttk.Combobox(top, width=28, state="readonly")
        self.port_cb.pack(side="left", padx=(6, 4))
        ttk.Button(top, text="↻", width=3, command=self.refresh_ports).pack(side="left")
        ttk.Label(top, text="Bauds").pack(side="left", padx=(14, 0))
        self.baud_cb = ttk.Combobox(top, width=8, values=BAUDS, state="readonly")
        self.baud_cb.set(BAUDS[0])
        self.baud_cb.pack(side="left", padx=6)
        self.conn_btn = ttk.Button(top, text="Connecter", style="Accent.TButton", command=self.toggle_connect)
        self.conn_btn.pack(side="left", padx=10)
        self.conn_lbl = ttk.Label(top, text="● déconnecté", style="Muted.TLabel")
        self.conn_lbl.pack(side="left")

        body = ttk.Frame(self, padding=(12, 0, 12, 8))
        body.pack(fill="both", expand=True)

        # ---- gauche : geste reconnu + main en direct
        left = ttk.Frame(body)
        left.pack(side="left", fill="y")
        self.big = tk.Label(left, text="—", font=("Segoe UI", 54, "bold"), bg=BG, fg=MUTED, width=8)
        self.big.pack()
        self.big_sub = ttk.Label(left, text="Fais un geste au-dessus du capteur", style="Muted.TLabel")
        self.big_sub.pack(pady=(0, 6))
        size = self.CELL * 8
        self.grid_cv = tk.Canvas(left, width=size, height=size, bg=BG, highlightthickness=0)
        self.grid_cv.pack()
        for y in range(8):
            for x in range(8):
                self.grid_cv.create_rectangle(x * self.CELL + 1, y * self.CELL + 1, (x + 1) * self.CELL - 1,
                                              (y + 1) * self.CELL - 1, fill=BG_CELL, outline="")
        self.hand_lbl = ttk.Label(left, text="Main : absente", style="Muted.TLabel", wraplength=size)
        self.hand_lbl.pack(pady=(4, 0))
        ori = ttk.LabelFrame(left, text=" Orientation de la carte ", padding=(8, 4))
        ori.pack(fill="x", pady=(8, 0))
        for text, var in (("Inverser gauche / droite", self.flip_x), ("Inverser haut / bas", self.flip_y),
                          ("Échanger les axes (carte tournée d'un quart de tour)", self.swap)):
            ttk.Checkbutton(ori, text=text, variable=var, command=self.on_orientation).pack(anchor="w")
        ttk.Label(ori, text="Régler pour que le point suive la main (l'avis des règles suit ; le geste NanoEdge "
                            "garde les noms de la collecte).",
                  style="Muted.TLabel", wraplength=size, justify="left").pack(anchor="w", pady=(2, 0))

        # ---- droite : historique, télécommande, messages
        right = ttk.Frame(body, padding=(16, 0, 0, 0))
        right.pack(side="left", fill="both", expand=True)
        f = ttk.LabelFrame(right, text=" Reconnaissance et télécommande ", padding=10)
        f.pack(fill="x")
        ttk.Label(f, text="Carte en mode NANOEDGE (APP_MODE=1), avec votre librairie.",
                  style="Muted.TLabel").grid(row=0, column=0, columnspan=3, sticky="w")
        self.hist_lbl = ttk.Label(f, text="Historique : —", font=("Segoe UI", 12))
        self.hist_lbl.grid(row=1, column=0, columnspan=3, sticky="w", pady=(6, 10))
        chk = ttk.Checkbutton(f, text="Télécommande active : envoyer des touches clavier à la fenêtre au premier plan",
                              variable=self.remote_on)
        chk.grid(row=2, column=0, columnspan=3, sticky="w")
        if pyautogui is None:
            chk.state(["disabled"])
            ttk.Label(f, text="→ installer pyautogui :  pip install pyautogui", foreground=WARN).grid(
                row=3, column=0, columnspan=3, sticky="w")
        ttk.Label(f, text="Préréglage").grid(row=4, column=0, sticky="w", pady=(8, 4))
        pcb = ttk.Combobox(f, values=list(PRESETS), textvariable=self.preset, state="readonly", width=16)
        pcb.grid(row=4, column=1, sticky="w", pady=(8, 4))
        pcb.bind("<<ComboboxSelected>>", lambda e: self.apply_preset())
        for i, g in enumerate(CLASSES):
            ttk.Label(f, text=f"{GLYPH[g]}  {g}").grid(row=5 + i, column=0, sticky="w", pady=1)
            ttk.Combobox(f, values=KEYS, textvariable=self.key_vars[g], state="readonly", width=16).grid(
                row=5 + i, column=1, sticky="w", pady=1)
        ttk.Label(f, text="Astuce : ouvre ta présentation, active la télécommande, puis\n"
                          "clique dans la présentation pour lui donner le focus.",
                  style="Muted.TLabel", justify="left").grid(row=10, column=0, columnspan=3, sticky="w", pady=(8, 0))

        msgs = ttk.LabelFrame(right, text=" Messages de la carte ", padding=8)
        msgs.pack(fill="both", expand=True, pady=(10, 0))
        self.log = tk.Text(msgs, height=6, bg=BG_CELL, fg=FG, insertbackground=FG, relief="flat",
                           font=("Consolas", 10), wrap="word")
        self.log.pack(fill="both", expand=True)
        self.log.tag_configure("err", foreground=REC)
        self.log.tag_configure("info", foreground=ACCENT)
        self.log.tag_configure("warn", foreground=WARN)
        self.log.configure(state="disabled")

    # ---- connexion -------------------------------------------------------
    def refresh_ports(self):
        ports = []
        if serial is not None:
            for p in serial.tools.list_ports.comports():
                ports.append(f"{p.device} — {p.description}")
        ports.sort(key=lambda s: ("STLink" not in s and "STM" not in s, s))
        self.port_cb["values"] = ports
        if not self.port_cb.get() and ports:
            self.port_cb.set(ports[0])

    def toggle_connect(self):
        if self.source:
            self.disconnect()
        else:
            self.connect()

    def connect(self):
        if self.demo:
            self.source = DemoSource(self.q)
        else:
            if serial is None:
                messagebox.showerror("pyserial manquant", "Installe-le avec :  pip install pyserial")
                return
            sel = self.port_cb.get()
            if not sel:
                messagebox.showwarning("Port", "Aucun port série trouvé. Branche la carte puis clique sur ↻.")
                return
            self.source = SerialSource(sel.split(" — ")[0], int(self.baud_cb.get()), self.q)
        self.source.start()
        self.conn_btn.configure(text="Déconnecter")

    def disconnect(self):
        if self.source:
            self.source.stop()
            if self.source.is_alive() and self.source is not threading.current_thread():
                self.source.join(timeout=1.5)      # libère le port avant toute reconnexion
            self.source = None
        self.conn_btn.configure(text="Connecter")
        self.conn_lbl.configure(text="● déconnecté", foreground=MUTED)

    # ---- réception -------------------------------------------------------
    def poll(self):
        try:
            for _ in range(200):
                kind, payload = self.q.get_nowait()
                if kind == "line":
                    p = parse_line(payload)
                    if not p:
                        continue
                    if p[0] == "geste":
                        self.on_gesture(p[1])
                    elif p[0] == "main":
                        self.hand, self.hand_t = p[1], time.monotonic()
                    else:
                        tag = "err" if "ERREUR" in p[1] else ("warn" if "ignore" in p[1] else None)
                        self.add_log(p[1], tag)
                elif kind == "connected":
                    self.conn_lbl.configure(text=f"● {payload}", foreground=OKC)
                    self.add_log(f"Connecté : {payload}", "info")
                elif kind == "status":                   # source qui se reconnecte seule : recherche, reconnexion...
                    self.add_log(payload, "info")
                    if "perdue" in payload:
                        self.conn_lbl.configure(text="● reconnexion…", foreground=WARN)
                elif kind == "error":
                    self.add_log(payload, "err")
                    self.disconnect()
        except queue.Empty:
            pass
        if time.monotonic() - self.last_gesture_t > 1.5:
            self.big.configure(fg=MUTED)
        if self.hand is not None and time.monotonic() - self.hand_t > HAND_TIMEOUT_S:
            self.hand = None
        self.draw_hand()
        self._poll_id = self.after(30, self.poll)

    def orientation(self):
        return self.flip_x.get(), self.flip_y.get(), self.swap.get()

    def on_orientation(self):
        opts = [o for o, v in zip(("--inverser-gd", "--inverser-hb", "--echanger-axes"), self.orientation()) if v]
        self.add_log("Orientation : " + (" ".join(opts) if opts else "celle de la carte (aucune correction)")
                     + "  — à reprendre au prochain lancement : python telecommande.py " + " ".join(opts), "info")

    def on_gesture(self, info):
        name = info["name"]
        if info["source"] != "nanoedge":             # démo, ou ancien firmware à règles : axes du capteur
            name = orient_gesture(name, *self.orientation())
        self.last_gesture_t = time.monotonic()
        self.big.configure(text=f"{GLYPH.get(name, '?')} {name}", fg=ACCENT if name != "?" else WARN)
        rules = orient_gesture(info["rules"], *self.orientation()) if info["rules"] else ""
        rules_txt = f" · règles : {rules}" if rules else ""
        self.big_sub.configure(text=f"{info['conf']} % · {info['source']}{rules_txt}")
        self.history = ([GLYPH.get(name, "?")] + self.history)[:12]
        self.hist_lbl.configure(text="Historique : " + "  ".join(self.history))
        if self.remote_on.get() and pyautogui is not None and name in self.key_vars:
            key = self.key_vars[name].get()
            if key and key != "(aucune)":
                try:
                    pyautogui.press(key)
                    self.add_log(f"Télécommande : {name} → touche « {key} »", "info")
                except Exception as e:  # noqa: BLE001
                    self.add_log(f"Télécommande : échec de la touche {key} ({e})", "err")

    def draw_hand(self):
        c, cell = self.grid_cv, self.CELL
        c.delete("main")
        if self.hand is None:
            self.hand_lbl.configure(text="Main : absente (carte en APP_MODE 1 pour la voir en direct)")
            return
        x, y, d, zones = self.hand
        x, y = orient_point(x, y, *self.orientation())
        px, py = x * 7 / 100 * cell + cell / 2, y * 7 / 100 * cell + cell / 2
        rad = 6 + min(64, zones) / 64 * 3 * cell
        c.create_oval(px - rad, py - rad, px + rad, py + rad, fill=near_color(d), outline="white", tags="main")
        self.hand_lbl.configure(text=f"Main : x {x}  y {y}  ·  {d / 10:.0f} cm  ·  {zones} zones")

    def add_log(self, text, tag=None):
        self.log.configure(state="normal")
        self.log.insert("end-1c", text + "\n", tag or ())
        if int(self.log.index("end-1c").split(".")[0]) > 500:
            self.log.delete("1.0", "100.0")
        self.log.see("end")
        self.log.configure(state="disabled")

    # ---- télécommande ------------------------------------------------------
    def apply_preset(self):
        for g, k in PRESETS[self.preset.get()].items():
            self.key_vars[g].set(k)

    def on_close(self):
        self.after_cancel(self._poll_id)
        self.disconnect()
        self.destroy()


def main(argv=None):
    ap = argparse.ArgumentParser(description="Gestes sans contact : reconnaissance et télécommande")
    ap.add_argument("--demo", action="store_true", help="gestes simulés, sans carte")
    ap.add_argument("--inverser-gd", action="store_true", help="orientation : inverser gauche et droite")
    ap.add_argument("--inverser-hb", action="store_true", help="orientation : inverser haut et bas")
    ap.add_argument("--echanger-axes", action="store_true",
                    help="orientation : échanger gauche/droite et haut/bas (carte tournée d'un quart de tour)")
    args = ap.parse_args(argv)
    App(demo=args.demo, flip_x=args.inverser_gd, flip_y=args.inverser_hb, swap=args.echanger_axes).mainloop()


if __name__ == "__main__":
    main()
