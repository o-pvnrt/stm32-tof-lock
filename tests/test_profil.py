#!/usr/bin/env python3
"""test_profil.py - Le profil de collecte et les lanceurs du gabarit ToF sont cohérents avec le
firmware (Inc/app_config.h, Src/app.c). Si vous changez le signal, ce test dit quoi mettre à jour."""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
FW = os.path.join(ROOT, "NUCLEO_L476RG_TOF_TEMPLATE")
for _p in (os.path.join(ROOT, "tools"), os.path.join(ROOT, "..", "outils")):
    if os.path.isdir(_p) and _p not in sys.path:
        sys.path.insert(0, _p)
import collecte_coeur as cc  # noqa: E402

fails = 0


def check(cond, msg):
    global fails
    print(("  ok    : " if cond else "  ECHEC : ") + msg)
    fails += 0 if cond else 1


cfg = open(os.path.join(FW, "Inc", "app_config.h"), encoding="utf8").read()
d = {m.group(1): m.group(2) for m in re.finditer(r"#define\s+(\w+)\s+(\d+)\b", cfg)}
frames, axes = int(d["SIGNAL_FRAMES"]), int(d["SIGNAL_AXES"])
# SIGNAL_LEN : un nombre, ou l'expression par défaut (SIGNAL_FRAMES * TOF_ZONES * SIGNAL_AXES)
m = re.search(r"#define\s+SIGNAL_LEN\s+\(?([^/\n]*?)\)?\s*(/\*|$)", cfg, re.M)
expr = m.group(1).replace("TOF_ZONES", "64").replace("SIGNAL_FRAMES", str(frames)).replace("SIGNAL_AXES", str(axes))
length = int(eval(expr, {"__builtins__": {}}))
p = cc.Profile.load(os.path.join(ROOT, "tools", "profil_collecte.json"))
check(not p.warnings, "profil sans avertissement")
check(p.length == length, f"« longueur » du profil = SIGNAL_LEN = {length}")
if p.display == "grille":
    check(p.frames == frames and p.grid == 8 and axes == 1,
          "affichage en grille : SIGNAL_FRAMES trames 8x8 de distances (SIGNAL_AXES 1)")
    if p.near == "petit" and p.mm_per_unit:
        check(p.mm_per_unit * 100 == int(d["TOF_MAX_MM"]), "mm_par_unite x 100 = TOF_MAX_MM (distances en cm)")
elif p.display in ("courbes", "trajectoire"):
    check(len(p.axes) == axes and p.samples * axes == length,
          f"affichage en {p.display} : {axes} axes (SIGNAL_AXES) x « instants » = SIGNAL_LEN")
check(p.baud == 115200, "115200 bauds")
app = open(os.path.join(FW, "Src", "app.c"), encoding="utf8").read()
check('"# En attente' in app and p.waiting_prefix == "En attente", "message d'attente du firmware = « attente » du profil")
dec = open(os.path.join(FW, "Src", "decision.c"), encoding="utf8").read()
check('uart_puts("RESULTAT ")' in dec, "decision.c écrit des lignes « RESULTAT … » (outil générique)")
for script in ("template_logger_gui.py", "template_logger.py"):
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", script), "--help"],
                       capture_output=True, text=True, timeout=30)
    check(r.returncode == 0 and "--demo" in r.stdout, f"{script} --help")

print("\n" + ("TOUS LES TESTS PASSENT" if not fails else "DES TESTS ECHOUENT") + f" ({fails} echec(s))")
sys.exit(1 if fails else 0)
