#!/usr/bin/env python3
"""
siege.py - Siège libre ou occupé : l'affichage sur PC (tkinter), dans le style de telecommande.py.

La carte, en mode reconnaissance (APP_MODE_NANOEDGE, avec votre librairie libre / occupe), envoie une ligne
par inférence, environ une par seconde :
    @SIEGE,<proba occupe %>,<inférence libre|occupe>,<état confirmé libre|occupe>,<seuil %>
par exemple « @SIEGE,97,occupe,occupe,50 ». Cet outil :
  - affiche une grande case VERTE (libre) ou ROUGE (occupé) selon la DERNIÈRE inférence ;
  - montre la probabilité « occupe », le seuil, et l'état confirmé par la carte (celui de la LED LD2,
    après SEAT_CONFIRM inférences d'affilée) ;
  - trace les 60 dernières inférences (une case par seconde) et compte les occupations.

Utilisation (depuis le dossier de votre projet) :
    python exemples/siege/siege.py            # carte réelle (115200 bauds)
    python exemples/siege/siege.py --demo     # siège simulé, sans carte

Dépendance : pip install pyserial  (tkinter est fourni avec Python sous Windows)
"""
import argparse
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

BAUDS = ["115200", "230400", "460800", "921600"]
HISTORY = 60                 # inférences gardées dans la frise (environ une minute)
STALE_S = 3.0                # sans « @SIEGE » depuis ce délai : la case devient grise

BG_CELL = "#1e2127"
BG = "#2b2f36"
FG = "#e6e6e6"
MUTED = "#9aa0a6"
ACCENT = "#4fc3f7"
REC = "#ef5350"
WARN = "#ffb74d"
OKC = "#81c784"
FREE = "#2e7d32"             # case verte : libre
BUSY = "#c62828"             # case rouge : occupé
IDLE = "#3a3f47"             # case grise : pas d'inférence


def parse_line(line):
    """('siege', dict) | ('msg', texte) | None (lignes vides, barres « proba occupe » du terminal)."""
    line = line.strip()
    if not line:
        return None
    if line.startswith("@SIEGE,"):
        parts = line.split(",")
        if len(parts) < 5 or not parts[1].isdigit():   # ligne tronquée (connexion en milieu de ligne)
            return None
        return ("siege", {"proba": int(parts[1]), "inference": parts[2], "etat": parts[3],
                          "seuil": int(parts[4]) if parts[4].isdigit() else 50})
    if "proba occupe" in line and "[" in line and ">>>" not in line and "<<<" not in line:
        return None                                    # la barre pour le terminal : déjà dessinée ici
    if set(line) <= set("= "):
        return None
    return ("msg", line.lstrip("# ").strip())


def duration(s):
    s = int(s)
    return f"{s // 60} min {s % 60:02d} s" if s >= 60 else f"{s} s"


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
                        msg += ("\n→ Le port est déjà utilisé par un autre programme : ferme PuTTY, "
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
    """Simule la carte : quelqu'un s'assoit, reste un moment, se lève ; parfois quelqu'un passe devant."""

    def __init__(self, out_q):
        super().__init__(daemon=True)
        self.q = out_q
        self.stop_evt = threading.Event()

    def run(self):
        self.q.put(("connected", "DÉMO (siège simulé)"))
        self.q.put(("line", "# Siege : mode DEMO (inferences simulees)\n"))
        state, streak, seated, left = "libre", 0, False, random.randint(4, 8)
        while not self.stop_evt.is_set():
            left -= 1
            if left <= 0:
                seated, left = not seated, random.randint(5, 15)
            passing = not seated and random.random() < 0.08          # quelqu'un passe devant : 1 s
            p = random.randint(80, 99) if seated else (random.randint(55, 80) if passing else random.randint(0, 12))
            inf = "occupe" if p >= 50 else "libre"
            streak = 0 if inf == state else streak + 1
            if streak >= 2:
                state, streak = inf, 0
                self.q.put(("line", (">>> SIEGE OCCUPE" if state == "occupe" else "<<< SIEGE LIBRE") + "\n"))
            self.q.put(("line", f"@SIEGE,{p},{inf},{state},50\n"))
            for _ in range(10):
                if self.stop_evt.is_set():
                    return
                time.sleep(0.1)

    def stop(self):
        self.stop_evt.set()


# --------------------------------------------------------------------------- #
# Interface                                                                   #
# --------------------------------------------------------------------------- #
class App(tk.Tk):
    BOX = 300
    STEP = 9                  # largeur d'une case de la frise

    def __init__(self, demo=False):
        super().__init__()
        self.title("Siège libre ou occupé · NanoEdge AI")
        self.configure(bg=BG)
        self.minsize(900, 600)
        self.demo = demo
        self.q = queue.Queue()
        self.source = None
        self.history = []                 # (inférence, proba) des dernières inférences
        self.last_t = 0.0
        self.state = None                 # état confirmé par la carte (LED)
        self.state_since = time.monotonic()
        self.start_t = time.monotonic()
        self.sessions = 0
        self.busy_s = 0.0
        self.count = 0
        self._style()
        self._build()
        self.refresh_ports()
        self._poll_id = self.after(50, self.poll)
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

        # ---- gauche : la grande case, la proba, la LED
        left = ttk.Frame(body)
        left.pack(side="left", fill="y")
        b = self.BOX
        self.box = tk.Canvas(left, width=b, height=b, bg=BG, highlightthickness=0)
        self.box.pack()
        self.box_rect = self.box.create_rectangle(4, 4, b - 4, b - 4, fill=IDLE, outline="")
        self.box_txt = self.box.create_text(b / 2, b / 2 - 18, text="—", fill="white",
                                            font=("Segoe UI", 40, "bold"))
        self.box_sub = self.box.create_text(b / 2, b / 2 + 34, text="en attente de la carte", fill="white",
                                            font=("Segoe UI", 13))
        self.proba_lbl = ttk.Label(left, text="proba occupé : —", font=("Segoe UI", 13))
        self.proba_lbl.pack(pady=(10, 2))
        self.bar = tk.Canvas(left, width=b, height=22, bg=BG_CELL, highlightthickness=0)
        self.bar.pack()
        self.bar_fill = self.bar.create_rectangle(0, 0, 0, 22, fill=ACCENT, outline="")
        self.bar_thr = self.bar.create_line(b / 2, 0, b / 2, 22, fill="white", width=2)
        ttk.Label(left, text="le trait blanc : le seuil (SEAT_THRESHOLD dans app_config.h)",
                  style="Muted.TLabel").pack(pady=(2, 10))
        led = ttk.Frame(left)
        led.pack(anchor="w")
        self.led = tk.Canvas(led, width=22, height=22, bg=BG, highlightthickness=0)
        self.led.pack(side="left")
        self.led_dot = self.led.create_oval(3, 3, 19, 19, fill=IDLE, outline="#666")
        self.led_lbl = ttk.Label(led, text="LED LD2 de la carte : —")
        self.led_lbl.pack(side="left", padx=6)
        ttk.Label(left, text="La case suit la dernière inférence (1 par seconde) ; la LED suit l'état\n"
                             "confirmé par la carte (2 inférences d'affilée, SEAT_CONFIRM).",
                  style="Muted.TLabel", justify="left").pack(anchor="w", pady=(4, 0))

        # ---- droite : frise, statistiques, messages
        right = ttk.Frame(body, padding=(16, 0, 0, 0))
        right.pack(side="left", fill="both", expand=True)
        f = ttk.LabelFrame(right, text=" Les dernières inférences ", padding=10)
        f.pack(fill="x")
        ttk.Label(f, text="Carte en mode NANOEDGE (APP_MODE=1), avec votre librairie libre / occupe.",
                  style="Muted.TLabel").pack(anchor="w")
        w = HISTORY * self.STEP
        self.strip = tk.Canvas(f, width=w, height=44, bg=BG_CELL, highlightthickness=0)
        self.strip.pack(anchor="w", pady=(8, 2))
        axis = ttk.Frame(f, width=w, height=20)
        axis.pack(anchor="w")
        axis.pack_propagate(False)
        ttk.Label(axis, text=f"← il y a {HISTORY} s", style="Muted.TLabel").pack(side="left")
        ttk.Label(axis, text="maintenant →", style="Muted.TLabel").pack(side="right")
        self.stats_lbl = ttk.Label(f, text="Occupations : —", font=("Segoe UI", 12))
        self.stats_lbl.pack(anchor="w", pady=(10, 0))
        ttk.Button(f, text="Remettre les statistiques à zéro", command=self.reset_stats).pack(anchor="w", pady=(8, 0))

        msgs = ttk.LabelFrame(right, text=" Messages de la carte ", padding=8)
        msgs.pack(fill="both", expand=True, pady=(10, 0))
        self.log = tk.Text(msgs, height=6, bg=BG_CELL, fg=FG, insertbackground=FG, relief="flat",
                           font=("Consolas", 10), wrap="word")
        self.log.pack(fill="both", expand=True)
        self.log.tag_configure("err", foreground=REC)
        self.log.tag_configure("info", foreground=ACCENT)
        self.log.tag_configure("warn", foreground=WARN)
        self.log.tag_configure("busy", foreground=REC)
        self.log.tag_configure("free", foreground=OKC)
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
                    if p[0] == "siege":
                        self.on_inference(p[1])
                    else:
                        t = p[1]
                        tag = ("err" if "ERREUR" in t else "busy" if "OCCUPE" in t and ">>>" in t
                               else "free" if "<<<" in t else None)
                        self.add_log(t, tag)
                elif kind == "connected":
                    self.conn_lbl.configure(text=f"● {payload}", foreground=OKC)
                    self.add_log(f"Connecté : {payload}", "info")
                elif kind == "error":
                    self.add_log(payload, "err")
                    self.disconnect()
        except queue.Empty:
            pass
        if self.last_t and time.monotonic() - self.last_t > STALE_S:
            self.box.itemconfigure(self.box_rect, fill=IDLE)
            self.box.itemconfigure(self.box_sub, text=f"pas d'inférence depuis {STALE_S:.0f} s")
        self.update_stats()
        self._poll_id = self.after(50, self.poll)

    def on_inference(self, info):
        now = time.monotonic()
        self.last_t = now
        self.count += 1
        occ = info["inference"] == "occupe"
        self.box.itemconfigure(self.box_rect, fill=BUSY if occ else FREE)
        self.box.itemconfigure(self.box_txt, text="OCCUPÉ" if occ else "LIBRE")
        self.box.itemconfigure(self.box_sub, text=f"dernière inférence · n° {self.count}")
        b = self.BOX
        self.proba_lbl.configure(text=f"proba occupé : {info['proba']} %   (seuil {info['seuil']} %)")
        self.bar.coords(self.bar_fill, 0, 0, b * info["proba"] / 100, 22)
        self.bar.itemconfigure(self.bar_fill, fill=BUSY if occ else FREE)
        x = b * info["seuil"] / 100
        self.bar.coords(self.bar_thr, x, 0, x, 22)
        # l'état confirmé par la carte (LED LD2)
        etat = info["etat"]
        if etat != self.state:
            if self.state == "occupe":
                self.busy_s += now - self.state_since
            if etat == "occupe" and self.state is not None:
                self.sessions += 1
            self.state, self.state_since = etat, now
        on = etat == "occupe"
        self.led.itemconfigure(self.led_dot, fill="#4caf50" if on else "#1b1d21")
        self.led_lbl.configure(text="LED LD2 de la carte : allumée · siège OCCUPÉ" if on
                               else "LED LD2 de la carte : éteinte · siège libre")
        self.history = (self.history + [(occ, info["proba"])])[-HISTORY:]
        self.draw_strip()

    def draw_strip(self):
        c, st = self.strip, self.STEP
        c.delete("all")
        off = HISTORY - len(self.history)
        for i, (occ, p) in enumerate(self.history):
            x = (off + i) * st
            h = 6 + 36 * p / 100
            c.create_rectangle(x + 1, 44 - h, x + st - 1, 44, fill=BUSY if occ else FREE, outline="")

    def update_stats(self):
        if self.state is None:
            return
        now = time.monotonic()
        busy = self.busy_s + (now - self.state_since if self.state == "occupe" else 0)
        total = max(1e-6, now - self.start_t)
        self.stats_lbl.configure(
            text=f"Occupations : {self.sessions}   ·   occupé {duration(busy)} sur {duration(total)} "
                 f"({100 * busy / total:.0f} %)\nÉtat actuel : {'OCCUPÉ' if self.state == 'occupe' else 'libre'} "
                 f"depuis {duration(now - self.state_since)}")

    def reset_stats(self):
        now = time.monotonic()
        self.start_t = self.state_since = now
        self.sessions = 1 if self.state == "occupe" else 0
        self.busy_s = 0.0

    def add_log(self, text, tag=None):
        self.log.configure(state="normal")
        self.log.insert("end-1c", text + "\n", tag or ())
        if int(self.log.index("end-1c").split(".")[0]) > 500:
            self.log.delete("1.0", "100.0")
        self.log.see("end")
        self.log.configure(state="disabled")

    def on_close(self):
        self.after_cancel(self._poll_id)
        self.disconnect()
        self.destroy()


def main(argv=None):
    ap = argparse.ArgumentParser(description="Siège libre ou occupé : affichage des inférences de la carte")
    ap.add_argument("--demo", action="store_true", help="siège simulé, sans carte")
    args = ap.parse_args(argv)
    App(demo=args.demo).mainloop()


if __name__ == "__main__":
    main()
