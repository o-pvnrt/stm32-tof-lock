#!/usr/bin/env python3
"""
simu_vol.py - Simulateur de vol simplifié piloté SANS CONTACT par le capteur ToF.

Pilotage combiné (firmware Gestes en APP_MODE 1) :
  - MANCHE   : main dans le champ = manche à balai ("@MAIN,x,y,d,zones" 15 fois/s)
               main à gauche/droite -> roulis (virage), avant/arrière -> tangage,
               main basse (près du capteur) -> plein gaz, main haute -> réduit ;
  - STABILISÉ: main retirée -> ailes à plat, altitude maintenue ;
  - AUTO     : gestes brefs reconnus par NanoEdge (ou les règles) = ordres au
               pilote automatique : ← → virage de 90°, ↑ ↓ +/- 100 m,
               ◉ pousser = larguer un colis sur les cibles au sol (score).

Sans carte :
    python simu_vol.py --demo       # pilote simulé
    python simu_vol.py              # puis clavier : flèches = manche, PgUp/PgDn = gaz,
                                    #   1..5 = gestes (gauche, droite, haut, bas, pousser)
Avec la carte :
    python simu_vol.py              # choisir le port puis "Connecter" (115200 bauds)

Dépendance : pip install pyserial (tkinter est fourni avec Python sous Windows)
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
except ImportError:
    serial = None


G = 9.81
ACTION_MAX_FRAMES = 15        # un geste plus long (> 1 s) = fin d'une séance de manche : ignoré
HAND_TIMEOUT_S = 0.4          # sans "@MAIN" depuis ce délai : main considérée absente
GLYPH = {"gauche": "←", "droite": "→", "haut": "↑", "bas": "↓", "pousser": "◉", "?": "?"}


# =========================================================================== #
# Physique (sans interface graphique : testable)                              #
# =========================================================================== #
def wrap180(a):
    return (a + 180.0) % 360.0 - 180.0


class Avion:
    """Modèle "arcade" : cap, roulis, tangage, vitesse, altitude, position (m, degrés)."""

    V_DECROCHAGE = 28.0

    def __init__(self):
        self.reset()

    def reset(self):
        self.x = self.y = 0.0          # m (x = est, y = nord)
        self.alt = 300.0               # m
        self.cap = 0.0                 # degrés, 0 = nord, sens horaire
        self.roulis = 0.0              # degrés, > 0 = incliné à droite
        self.tangage = 0.0             # degrés, > 0 = cabré
        self.v = 55.0                  # m/s
        self.gaz = 0.5                 # 0..1
        self.vz = 0.0
        self.crash = False
        self.decrochage = False

    def step(self, dt, roulis_cible, tangage_cible):
        if self.crash:
            return
        self.decrochage = self.v < self.V_DECROCHAGE
        if self.decrochage:
            tangage_cible = -12.0      # le nez tombe tout seul
        self.roulis += (max(-55.0, min(55.0, roulis_cible)) - self.roulis) * min(1.0, 2.5 * dt)
        self.tangage += (max(-25.0, min(25.0, tangage_cible)) - self.tangage) * min(1.0, 1.5 * dt)
        th = math.radians(self.tangage)
        v_cible = 30.0 + 50.0 * self.gaz
        self.v += ((v_cible - self.v) * 0.3 - G * math.sin(th) * 0.6) * dt
        self.v = max(15.0, self.v)
        self.cap = (self.cap + math.degrees(G * math.tan(math.radians(self.roulis)) / self.v) * dt) % 360.0
        vh = self.v * math.cos(th)
        self.x += vh * math.sin(math.radians(self.cap)) * dt
        self.y += vh * math.cos(math.radians(self.cap)) * dt
        self.vz = self.v * math.sin(th)
        self.alt += self.vz * dt
        if self.alt <= 0.0:
            if self.vz < -6.0 or abs(self.roulis) > 25.0:
                self.crash = True
            self.alt = 0.0
            self.tangage = max(self.tangage, 0.0)


class Pilote:
    """Combine manche (main), stabilisation automatique et ordres du pilote automatique."""

    def __init__(self, avion):
        self.a = avion
        self.cap_cible = None
        self.alt_cible = avion.alt
        self.manche = (0.0, 0.0)       # -1..1 (roulis, tangage)
        self.main = False

    @property
    def mode(self):
        if self.main:
            return "MANCHE"
        if self.cap_cible is not None or abs(self.alt_cible - self.a.alt) > 15:
            return "AUTO"
        return "STABILISÉ"

    def set_main(self, present, rx=0.0, ty=0.0, gaz=None):
        if present:
            self.manche = (rx, ty)
            if gaz is not None:
                self.a.gaz = gaz
            self.cap_cible = None                  # reprise en main : le pilote auto s'efface
        elif self.main:
            self.alt_cible = self.a.alt            # on lâche : on garde l'altitude du moment
        self.main = present

    def ordre(self, geste):
        """Ordre du pilote automatique. Retourne un texte pour l'affichage (None si ignoré)."""
        if geste in ("gauche", "droite"):
            base = self.cap_cible if self.cap_cible is not None else self.a.cap
            self.cap_cible = (base + (90.0 if geste == "droite" else -90.0)) % 360.0
            return f"virage à {geste} → cap {self.cap_cible:03.0f}°"
        if geste in ("haut", "bas"):
            self.alt_cible = max(50.0, self.alt_cible + (100.0 if geste == "haut" else -100.0))
            return f"{'montée' if geste == 'haut' else 'descente'} → {self.alt_cible:.0f} m"
        return None

    def step(self, dt):
        if self.main:
            roulis_c = self.manche[0] * 50.0
            tangage_c = self.manche[1] * 20.0
        else:
            roulis_c = 0.0
            if self.cap_cible is not None:
                err = wrap180(self.cap_cible - self.a.cap)
                roulis_c = max(-30.0, min(30.0, 1.2 * err))
                if abs(err) < 1.5:
                    self.cap_cible = None
            tangage_c = max(-10.0, min(10.0, 0.08 * (self.alt_cible - self.a.alt) - 0.5 * self.a.vz))
        self.a.step(dt, roulis_c, tangage_c)


class Monde:
    """Cibles au sol, colis largués, score."""

    def __init__(self, avion, seed=None):
        self.a = avion
        self.rng = random.Random(seed)
        self.colis = []               # dict(x, y, alt, vx, vy, vz, pose)
        self.impacts = []             # (x, y, points)
        self.score = 0
        self.cibles = [self._nouvelle_cible() for _ in range(3)]

    def _nouvelle_cible(self):
        ang = self.rng.uniform(0, 2 * math.pi)
        r = self.rng.uniform(400, 1500)
        return [self.a.x + r * math.sin(ang), self.a.y + r * math.cos(ang)]

    def larguer(self):
        if self.a.alt < 20:
            return False
        th, ps = math.radians(self.a.tangage), math.radians(self.a.cap)
        vh = self.a.v * math.cos(th)
        self.colis.append({"x": self.a.x, "y": self.a.y, "alt": self.a.alt,
                           "vx": vh * math.sin(ps), "vy": vh * math.cos(ps), "vz": self.a.vz, "pose": False})
        return True

    def step(self, dt):
        """Retourne la liste des messages d'impact de ce pas."""
        msgs = []
        for c in self.colis:
            if c["pose"]:
                continue
            c["vz"] -= G * dt
            c["x"] += c["vx"] * dt
            c["y"] += c["vy"] * dt
            c["alt"] += c["vz"] * dt
            if c["alt"] <= 0:
                c["alt"], c["pose"] = 0.0, True
                d, i = min((math.hypot(c["x"] - t[0], c["y"] - t[1]), i) for i, t in enumerate(self.cibles))
                pts = 200 if d < 15 else (100 if d < 40 else (25 if d < 80 else 0))
                self.score += pts
                self.impacts.append((c["x"], c["y"], pts))
                msgs.append(f"colis posé à {d:.0f} m de la cible : +{pts}" if pts else f"colis perdu ({d:.0f} m)")
                if pts >= 100:
                    self.cibles[i] = self._nouvelle_cible()
        self.colis = [c for c in self.colis if not c["pose"]]
        self.impacts = self.impacts[-30:]
        return msgs


# =========================================================================== #
# Entrées : protocole série du firmware                                        #
# =========================================================================== #
def parse_line(line):
    """('main', (x, y, d, zones)) | ('main', None) | ('geste', dict) | ('msg', str) | None"""
    line = line.strip()
    if line.startswith("@MAIN,"):
        parts = line.split(",")
        if parts[1] == "-":
            return ("main", None)
        try:
            return ("main", tuple(int(p) for p in parts[1:5]))
        except ValueError:
            return None
    if line.startswith("@GESTE,"):
        parts = line.split(",")
        info = {"name": parts[1], "conf": 0, "trames": 0}
        try:
            info["conf"] = int(parts[2])
        except (IndexError, ValueError):
            pass
        for p in parts[3:]:
            if p.startswith("trames="):
                info["trames"] = int(p.split("=")[1])
        return ("geste", info)
    if line.startswith("#"):
        return ("msg", line.lstrip("# ").strip())
    return None


def main_vers_manche(x, y, d, inv_x=False, inv_y=False):
    """Position de la main (x, y 0..100 ; d mm) -> (roulis -1..1, tangage -1..1, gaz 0..1)."""
    def axe(v, inv):
        u = (v - 50.0) / 40.0
        u = 0.0 if abs(u) < 0.12 else u            # zone morte au centre
        u = max(-1.0, min(1.0, u))
        return -u if inv else u
    gaz = max(0.0, min(1.0, (300.0 - d) / 200.0))  # 100 mm -> 100 %, 300 mm -> 0 %
    return axe(x, inv_x), -axe(y, inv_y), gaz       # main vers le haut de la grille = cabrer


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
                        msg += " → port déjà utilisé (Tera Term, outil de collecte, telecommande.py, CubeIDE ?)"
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
    """Pilote simulé : séances de manche, puis gestes brefs."""

    def __init__(self, out_q):
        super().__init__(daemon=True)
        self.q = out_q
        self.stop_evt = threading.Event()

    def _sleep(self, s):
        end = time.monotonic() + s
        while time.monotonic() < end and not self.stop_evt.is_set():
            time.sleep(0.05)

    def run(self):
        self.q.put(("connected", "DÉMO (pilote simulé)"))
        t0 = time.monotonic()
        actions = ["droite", "pousser", "haut", "gauche", "pousser", "bas"]
        k = 0
        while not self.stop_evt.is_set():
            end = time.monotonic() + 6.0                 # manche : grandes courbes douces
            while time.monotonic() < end and not self.stop_evt.is_set():
                t = time.monotonic() - t0
                x = 50 + 32 * math.sin(t * 0.45)
                y = 50 + 12 * math.sin(t * 0.3)
                d = 170 + 40 * math.sin(t * 0.2)
                self.q.put(("line", f"@MAIN,{x:.0f},{y:.0f},{d:.0f},9\n"))
                time.sleep(1 / 15)
            self.q.put(("line", "@MAIN,-\n"))
            self._sleep(1.5)
            g = actions[k % len(actions)]
            k += 1
            self.q.put(("line", f"@GESTE,{g},{random.randint(80, 99)},demo,regles={g},trames={random.randint(6, 12)}\n"))
            self._sleep(5.0)

    def stop(self):
        self.stop_evt.set()


# =========================================================================== #
# Interface                                                                   #
# =========================================================================== #
BG = "#2b2f36"
PANEL = "#1e2127"
FG = "#e6e6e6"
MUTED = "#9aa0a6"
ACCENT = "#4fc3f7"
WARN = "#ffb74d"
REC = "#ef5350"
OKC = "#81c784"
SKY = "#3d7ab8"
GROUND = "#8a6a3b"


def clip_demi_plan(poly, px, py, nx, ny):
    """Garde la partie du polygone du côté (x - p) . n >= 0 (Sutherland-Hodgman, un seul plan)."""
    out = []
    for i, (ax, ay) in enumerate(poly):
        bx, by = poly[(i + 1) % len(poly)]
        da = (ax - px) * nx + (ay - py) * ny
        db = (bx - px) * nx + (by - py) * ny
        if da >= 0:
            out.append((ax, ay))
        if (da >= 0) != (db >= 0):
            t = da / (da - db)
            out.append((ax + t * (bx - ax), ay + t * (by - ay)))
    return out


class App(tk.Tk):
    MAP = 560                 # px
    SCALE = 0.5               # px par mètre

    def __init__(self, demo=False):
        super().__init__()
        self.title("Simulateur de vol sans contact · VL53L5CX + NanoEdge")
        self.configure(bg=BG)
        self.resizable(False, False)
        self.avion = Avion()
        self.pilote = Pilote(self.avion)
        self.monde = Monde(self.avion)
        self.q = queue.Queue()
        self.source = None
        self.demo = demo
        self.last_main_t = 0.0
        self.keys = set()
        self.trace = []
        self.msg = ("Main au-dessus du capteur = manche · gestes brefs = pilote auto", MUTED, time.monotonic())
        self.inv_x = tk.BooleanVar(value=False)
        self.inv_y = tk.BooleanVar(value=False)
        self._build()
        self.bind("<KeyPress>", self.on_key)
        self.bind("<KeyRelease>", lambda e: self.keys.discard(e.keysym))
        self.refresh_ports()
        self.t_last = time.monotonic()
        self.after(33, self.tick)
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        if demo:
            self.connect()

    # ---- construction ----------------------------------------------------
    def _build(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure(".", background=BG, foreground=FG, fieldbackground="#3a3f47")
        s.configure("TButton", background="#3a3f47", foreground=FG, padding=5)
        s.map("TButton", background=[("active", "#4a505a")])
        s.configure("TCheckbutton", background=BG, foreground=FG, indicatorbackground="#3a3f47")
        s.map("TCheckbutton", background=[("active", BG)], indicatorbackground=[("selected", ACCENT)])
        s.map("TCombobox", fieldbackground=[("readonly", "#3a3f47")], foreground=[("readonly", FG)])
        self.option_add("*TCombobox*Listbox.background", "#3a3f47")
        self.option_add("*TCombobox*Listbox.foreground", FG)
        for cls in ("TButton", "TCheckbutton"):
            self.bind_class(cls, "<Key-space>", lambda e: None)

        top = ttk.Frame(self, padding=(10, 8))
        top.pack(fill="x")
        ttk.Label(top, text="Port").pack(side="left")
        self.port_cb = ttk.Combobox(top, width=26, state="readonly")
        self.port_cb.pack(side="left", padx=(6, 4))
        ttk.Button(top, text="↻", width=3, command=self.refresh_ports).pack(side="left")
        self.conn_btn = ttk.Button(top, text="Connecter (115200)", command=self.toggle_connect)
        self.conn_btn.pack(side="left", padx=8)
        self.conn_lbl = ttk.Label(top, text="● clavier seul", foreground=MUTED)
        self.conn_lbl.pack(side="left")
        ttk.Checkbutton(top, text="Inverser gauche/droite", variable=self.inv_x).pack(side="right", padx=4)
        ttk.Checkbutton(top, text="Inverser avant/arrière", variable=self.inv_y).pack(side="right", padx=4)
        ttk.Button(top, text="Recommencer (R)", command=self.reset).pack(side="right", padx=8)

        body = ttk.Frame(self, padding=(10, 0, 10, 8))
        body.pack()
        self.map = tk.Canvas(body, width=self.MAP, height=self.MAP, bg="#2f4a2f", highlightthickness=0)
        self.map.pack(side="left")
        self.inst = tk.Canvas(body, width=330, height=self.MAP, bg=PANEL, highlightthickness=0)
        self.inst.pack(side="left", padx=(10, 0))
        self.help = ttk.Label(self, foreground=MUTED, padding=(10, 0, 10, 8),
                              text="Clavier : flèches = manche · PgUp/PgDn = gaz · 1 ← 2 → 3 ↑ 4 ↓ 5 ◉ (gestes) · "
                                   "R = recommencer")
        self.help.pack(anchor="w")

    # ---- connexion -------------------------------------------------------
    def refresh_ports(self):
        ports = []
        if serial is not None:
            ports = [f"{p.device} — {p.description}" for p in serial.tools.list_ports.comports()]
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
                messagebox.showerror("pyserial manquant", "pip install pyserial")
                return
            sel = self.port_cb.get()
            if not sel:
                messagebox.showwarning("Port", "Aucun port série trouvé. Branche la carte puis clique sur ↻.")
                return
            self.source = SerialSource(sel.split(" — ")[0], 115200, self.q)
        self.source.start()
        self.conn_btn.configure(text="Déconnecter")

    def disconnect(self):
        if self.source:
            self.source.stop()
            if self.source.is_alive():
                self.source.join(timeout=1.5)
            self.source = None
        self.conn_btn.configure(text="Connecter (115200)")
        self.conn_lbl.configure(text="● clavier seul", foreground=MUTED)

    # ---- entrées -----------------------------------------------------------
    def say(self, text, color=FG):
        self.msg = (text, color, time.monotonic())

    def on_key(self, e):
        k = e.keysym
        self.keys.add(k)
        gestes = {"1": "gauche", "2": "droite", "3": "haut", "4": "bas", "5": "pousser"}
        if k in gestes:
            self.action({"name": gestes[k], "conf": 100, "trames": 8})
        elif k in ("r", "R"):
            self.reset()
        elif k == "Prior":
            self.avion.gaz = min(1.0, self.avion.gaz + 0.1)
        elif k == "Next":
            self.avion.gaz = max(0.0, self.avion.gaz - 0.1)

    def action(self, info):
        g = info["name"]
        if info.get("trames", 0) > ACTION_MAX_FRAMES:
            self.say(f"geste « {g} » ignoré : fin d'une séance de manche", MUTED)
            return
        if self.pilote.main:
            return                                   # main en cours de pilotage : pas d'ordre
        if g == "pousser":
            ok = self.monde.larguer()
            self.say("◉ colis largué !" if ok else "◉ trop bas pour larguer", ACCENT if ok else WARN)
            return
        txt = self.pilote.ordre(g)
        if txt:
            self.say(f"{GLYPH.get(g, '?')} {txt}", ACCENT)
        else:
            self.say("geste non reconnu", WARN)

    def poll_inputs(self):
        try:
            for _ in range(300):
                kind, payload = self.q.get_nowait()
                if kind == "line":
                    p = parse_line(payload)
                    if not p:
                        continue
                    if p[0] == "main":
                        if p[1] is None:
                            self.last_main_t = 0.0
                        else:
                            x, y, d, _ = p[1]
                            rx, ty, gaz = main_vers_manche(x, y, d, self.inv_x.get(), self.inv_y.get())
                            old = self.pilote.manche
                            if self.pilote.main:             # lissage léger
                                rx, ty = old[0] + 0.5 * (rx - old[0]), old[1] + 0.5 * (ty - old[1])
                            self.pilote.set_main(True, rx, ty, gaz)
                            self.last_main_t = time.monotonic()
                    elif p[0] == "geste":
                        self.action(p[1])
                    elif "ERREUR" in p[1]:
                        self.say(p[1], REC)
                elif kind == "connected":
                    self.conn_lbl.configure(text=f"● {payload}", foreground=OKC)
                elif kind == "status":                   # source qui se reconnecte seule : recherche, reconnexion...
                    self.say(payload, MUTED)
                    if "perdue" in payload:
                        self.conn_lbl.configure(text="● reconnexion…", foreground=WARN)
                elif kind == "error":
                    self.say(payload, REC)
                    self.disconnect()
        except queue.Empty:
            pass
        # clavier = manche de secours
        kx = ("Right" in self.keys) - ("Left" in self.keys)
        ky = ("Up" in self.keys) - ("Down" in self.keys)
        if kx or ky:
            self.pilote.set_main(True, float(kx), float(ky))
            self.last_main_t = time.monotonic()
        elif self.pilote.main and time.monotonic() - self.last_main_t > HAND_TIMEOUT_S:
            self.pilote.set_main(False)

    # ---- boucle ------------------------------------------------------------
    def reset(self):
        self.avion.reset()
        self.pilote = Pilote(self.avion)
        self.monde = Monde(self.avion)
        self.trace = []
        self.say("Nouveau vol", ACCENT)

    def tick(self):
        now = time.monotonic()
        dt = min(0.1, now - self.t_last)
        self.t_last = now
        self.poll_inputs()
        was_crash = self.avion.crash
        self.pilote.step(dt)
        for m in self.monde.step(dt):
            self.say(m, OKC if "+" in m and "+0" not in m else WARN)
        if self.avion.crash and not was_crash:
            self.say("CRASH ! (R pour recommencer)", REC)
        if not self.trace or math.hypot(self.avion.x - self.trace[-1][0], self.avion.y - self.trace[-1][1]) > 8:
            self.trace = (self.trace + [(self.avion.x, self.avion.y)])[-250:]
        self.draw_map()
        self.draw_instruments()
        self.after(33, self.tick)

    # ---- dessin : carte vue de dessus, nord en haut, avion au centre ---------
    def to_px(self, x, y):
        c = self.MAP / 2
        return c + (x - self.avion.x) * self.SCALE, c - (y - self.avion.y) * self.SCALE

    def draw_map(self):
        m, a = self.map, self.avion
        m.delete("all")
        step = 100
        half = self.MAP / 2 / self.SCALE
        x0 = math.floor((a.x - half) / step) * step
        y0 = math.floor((a.y - half) / step) * step
        for i in range(int(2 * half / step) + 2):
            px, _ = self.to_px(x0 + i * step, 0)
            _, py = self.to_px(0, y0 + i * step)
            m.create_line(px, 0, px, self.MAP, fill="#3a5a3a")
            m.create_line(0, py, self.MAP, py, fill="#3a5a3a")
        for t in self.monde.cibles:
            px, py = self.to_px(*t)
            for r, col in ((40, "#ffffff"), (15, REC)):
                m.create_oval(px - r * self.SCALE * 2, py - r * self.SCALE * 2, px + r * self.SCALE * 2,
                              py + r * self.SCALE * 2, outline=col, width=2)
            # flèche de bord vers la cible si elle est hors écran
            if not (0 <= px <= self.MAP and 0 <= py <= self.MAP):
                vx, vy = px - self.MAP / 2, py - self.MAP / 2
                k = (self.MAP / 2 - 16) / max(abs(vx), abs(vy))
                ex, ey = self.MAP / 2 + vx * k, self.MAP / 2 + vy * k
                dist = math.hypot(t[0] - self.avion.x, t[1] - self.avion.y)
                m.create_text(ex, ey, text="◎", fill=REC, font=("Segoe UI", 14, "bold"))
                m.create_text(ex - vx / abs(vx or 1) * 30 if abs(vx) * k >= self.MAP / 2 - 17 else ex,
                              ey - vy / abs(vy or 1) * 14 if abs(vy) * k >= self.MAP / 2 - 17 else ey,
                              text=f"{dist / 1000:.1f} km", fill=REC, font=("Segoe UI", 8))
        for x, y, pts in self.monde.impacts:
            px, py = self.to_px(x, y)
            m.create_text(px, py, text="✕", fill=OKC if pts else WARN, font=("Segoe UI", 11, "bold"))
        if len(self.trace) > 1:
            m.create_line(*[v for p in self.trace for v in self.to_px(*p)], fill="#b0c4b0", dash=(3, 3))
        for c in self.monde.colis:
            px, py = self.to_px(c["x"], c["y"])
            m.create_rectangle(px - 4, py - 4, px + 4, py + 4, fill=WARN, outline="")
        # avion : ombre décalée selon l'altitude, puis silhouette orientée selon le cap
        cx = cy = self.MAP / 2
        sh = min(40, a.alt / 15)
        self._plane(cx + sh, cy + sh, "#1f331f", 1.0)
        self._plane(cx, cy, REC if a.crash else "white", 1.0 - min(0.5, abs(a.roulis) / 110))
        m.create_text(10, 10, anchor="nw", fill=FG, font=("Segoe UI", 10),
                      text=f"Score : {self.monde.score}    ·    échelle : 1 carreau = 100 m")
        text, col, t = self.msg
        if time.monotonic() - t < 6:
            m.create_rectangle(0, self.MAP - 44, self.MAP, self.MAP, fill="#1e2a1e", outline="")
            m.create_text(self.MAP / 2, self.MAP - 22, text=text, fill=col, font=("Segoe UI", 12, "bold"),
                          width=self.MAP - 20, justify="center")

    def _plane(self, cx, cy, color, wing):
        h = math.radians(self.avion.cap)
        pts = [(0, -16), (3, -4), (16 * wing, 2), (16 * wing, 6), (3, 4), (2, 12), (6, 16), (-6, 16), (-2, 12),
               (-3, 4), (-16 * wing, 6), (-16 * wing, 2), (-3, -4)]
        poly = []
        for x, y in pts:
            poly += [cx + x * math.cos(h) - y * math.sin(h), cy + x * math.sin(h) + y * math.cos(h)]
        self.map.create_polygon(*poly, fill=color, outline="")

    # ---- dessin : instruments -------------------------------------------------
    def draw_instruments(self):
        c, a, p = self.inst, self.avion, self.pilote
        c.delete("all")
        W = 330
        # horizon artificiel
        cx, cy, r = W / 2, 120, 95
        # incliné à droite : le monde tourne en sens inverse -> horizon plus haut côté droit
        rl, off = math.radians(-a.roulis), a.tangage * 3.0
        dx, dy = math.cos(rl), math.sin(rl)
        nx, ny = -dy, dx                      # normale (vers le sol)
        bx, by = cx + nx * off, cy + ny * off
        c.create_oval(cx - r, cy - r, cx + r, cy + r, fill=SKY, outline="")
        disque = [(cx + r * math.cos(t * math.pi / 36), cy + r * math.sin(t * math.pi / 36)) for t in range(72)]
        sol = clip_demi_plan(disque, bx, by, nx, ny)
        if len(sol) >= 3:
            c.create_polygon(*[v for pt in sol for v in pt], fill=GROUND, outline="")
        # ligne d'horizon limitée au cadran
        h = r * r - off * off
        if h > 0:
            half = math.sqrt(h)
            c.create_line(bx - dx * half, by - dy * half, bx + dx * half, by + dy * half, fill="white", width=2)
        c.create_oval(cx - r, cy - r, cx + r, cy + r, outline="#555", width=3)
        c.create_line(cx - 45, cy, cx - 12, cy, fill=WARN, width=4)
        c.create_line(cx + 12, cy, cx + 45, cy, fill=WARN, width=4)
        c.create_oval(cx - 4, cy - 4, cx + 4, cy + 4, fill=WARN, outline="")
        # valeurs
        y = 240
        vals = [("Vitesse", f"{a.v * 3.6:5.0f} km/h", REC if a.decrochage else FG),
                ("Altitude", f"{a.alt:5.0f} m", REC if a.alt < 50 else FG),
                ("Vario", f"{a.vz:+5.1f} m/s", FG),
                ("Cap", f"{a.cap:5.0f}°", FG),
                ("Gaz", f"{a.gaz * 100:5.0f} %", FG)]
        for name, v, col in vals:
            c.create_text(20, y, anchor="w", text=name, fill=MUTED, font=("Segoe UI", 11))
            c.create_text(W - 20, y, anchor="e", text=v, fill=col, font=("Consolas", 14, "bold"))
            y += 26
        if a.decrochage:
            c.create_text(cx, 222, text="DÉCROCHAGE", fill=REC, font=("Segoe UI", 12, "bold"))
        # mode + manche
        mode = "CRASH" if a.crash else p.mode
        mcol = {"MANCHE": OKC, "AUTO": ACCENT, "STABILISÉ": MUTED, "CRASH": REC}[mode]
        c.create_text(20, 390, anchor="w", text="Mode", fill=MUTED, font=("Segoe UI", 11))
        c.create_text(W - 20, 390, anchor="e", text=mode, fill=mcol, font=("Segoe UI", 15, "bold"))
        info = ""
        if mode == "AUTO":
            info = (f"cap → {p.cap_cible:03.0f}°  " if p.cap_cible is not None else "") + f"alt → {p.alt_cible:.0f} m"
        elif mode == "STABILISÉ":
            info = f"ailes à plat, alt {p.alt_cible:.0f} m"
        c.create_text(W - 20, 412, anchor="e", text=info, fill=MUTED, font=("Segoe UI", 9))
        bx0, by0, s = 30, 432, 110
        c.create_rectangle(bx0, by0, bx0 + s, by0 + s, outline="#555", width=2)
        c.create_line(bx0 + s / 2, by0, bx0 + s / 2, by0 + s, fill="#444")
        c.create_line(bx0, by0 + s / 2, bx0 + s, by0 + s / 2, fill="#444")
        mx = bx0 + s / 2 + p.manche[0] * s / 2 * (1 if p.main else 0)
        my = by0 + s / 2 - p.manche[1] * s / 2 * (1 if p.main else 0)
        c.create_oval(mx - 9, my - 9, mx + 9, my + 9, fill=OKC if p.main else "#555", outline="")
        c.create_text(bx0 + s / 2, by0 + s + 12, text="manche (main)", fill=MUTED, font=("Segoe UI", 9))
        gx = bx0 + s + 30
        c.create_rectangle(gx, by0, gx + 18, by0 + s, outline="#555", width=2)
        c.create_rectangle(gx + 2, by0 + s - a.gaz * (s - 4) - 2, gx + 16, by0 + s - 2, fill=WARN, outline="")
        c.create_text(gx + 9, by0 + s + 12, text="gaz", fill=MUTED, font=("Segoe UI", 9))
        c.create_text(gx + 90, by0 + 30, text=f"{self.monde.score}", fill=FG, font=("Segoe UI", 26, "bold"))
        c.create_text(gx + 90, by0 + 62, text="points", fill=MUTED, font=("Segoe UI", 10))
        c.create_text(gx + 90, by0 + 88, text=f"{len(self.monde.colis)} colis en l'air", fill=MUTED, font=("Segoe UI", 9))

    def on_close(self):
        self.disconnect()
        self.destroy()


def main(argv=None):
    ap = argparse.ArgumentParser(description="Simulateur de vol piloté sans contact (VL53L5CX + NanoEdge)")
    ap.add_argument("--demo", action="store_true", help="pilote simulé, sans carte")
    args = ap.parse_args(argv)
    App(demo=args.demo).mainloop()


if __name__ == "__main__":
    main()
