# Gabarit ToF : point de départ pour un nouveau projet VL53L5CX + NanoEdge AI

NUCLEO-L476RG + **X-NUCLEO-53L5A1** (capteur ToF VL53L5CX, 8×8 zones) + **NanoEdge AI** (classification
N-classes).

Les trois parcours ToF (Pierre-Feuille-Ciseaux, Sentinelle, Gestes) partagent environ 80 % de leur
code : capteur, liaison série, librairie NanoEdge, boucle principale, outils PC, tests. Ce gabarit rassemble
cette partie commune, **prête à compiler et à flasher**, et laisse **deux fichiers à écrire** :

| Fichier | Ce que vous y décidez |
|---|---|
| `Src/signal.c` | **ce que voit l'IA** : comment les trames 8×8 du capteur deviennent un signal NanoEdge |
| `Src/decision.c` | **ce que fait la carte** d'un résultat : affichage, jeu, alarme, commande du PC… |

Tout le reste est commun et n'a pas à être modifié (sauf les réglages de `Inc/app_config.h`).

👉 **Première fois ?** Suivez un **parcours d'une journée** : il reconstruit un projet à partir du gabarit,
étape par étape, avec des expériences pour comprendre chaque réglage. Les fichiers sont prêts dans
[`exemples/`](exemples/).
- [**Gestes sans contact**](PARCOURS_GESTES.md) : une trajectoire de main, 4 grandeurs par trame, un signal par geste ;
- [**Pierre-Feuille-Ciseaux**](PARCOURS_PFC.md) : la forme de la main, 8 trames 8×8, un jeu contre la carte ;
- [**Sentinelle**](PARCOURS_SENTINELLE.md) : toute une scène en continu, normal ou anomalie, une alarme expliquée.

👉 **Pour votre propre projet**, suivez le guide en questions et réponses [`GUIDE.md`](GUIDE.md) : concevoir,
régler le signal, collecter, générer la librairie, écrire la décision, tester.

**Dès le premier flash**, le gabarit se comporte comme l'exemple de ST, en mieux construit : dès qu'une cible
est vue entre 4 et 40 cm, il prend 8 trames de distances (512 valeurs) et
- en **mode 0 (collecte)**, les envoie en une ligne CSV, que lit l'outil de collecte commun ;
- en **mode 1 (NanoEdge)**, les classe avec la librairie et écrit
  `RESULTAT classe 87%   (classe1 87% classe2 10% classe3 3%)`.

```
tof_template/
├── NUCLEO_L476RG_TOF_TEMPLATE/  projet STM32CubeIDE = copie du projet ST NUCLEO_L476RG_TOF_VL53L5A1
│   ├── Inc/app_config.h         réglages : mode, fenêtre de distance, taille du signal, confiance mini
│   ├── Src/signal.c (+ .h)      ** à adapter ** : construction du signal
│   ├── Src/decision.c (+ .h)    ** à adapter ** : ce que fait la carte d'un résultat
│   ├── Src/app.c                commun : boucle principale (capteur -> signal -> CSV ou NanoEdge -> décision)
│   ├── Src/tof_ai.c (+ .h)      commun : adaptateur NanoEdge (classes repérées par leur nom, deux API)
│   ├── Src/tof_sensor.c, uart_io.c   communs : capteur sur interruption, sorties série sans printf
│   └── X-CUBE-TOF1/App/app_x-cube-tof1.c   modifié : règle le capteur avec les valeurs de app_config.h
├── PARCOURS_GESTES.md           une journée : refaire les Gestes à partir du gabarit, pas à pas
├── PARCOURS_PFC.md              une journée : refaire Pierre-Feuille-Ciseaux, pas à pas
├── PARCOURS_SENTINELLE.md       une journée : refaire la Sentinelle, pas à pas
├── exemples/gestes/             les fichiers du parcours Gestes : app_config.h, signal.h, signal_v1.c,
│                                signal.c, decision.c, profil_collecte.json ; telecommande.py et
│                                simu_vol.py (les programmes du PC qui utilisent les gestes)
├── exemples/pierre_feuille_ciseaux/  ceux du parcours PFC : app_config.h, signal_v1.c, signal.c,
│                                decision.c, rps_game.c/.h, profil_collecte.json
├── exemples/sentinelle/         ceux du parcours Sentinelle : app_config.h, signal.c, scene.c/.h,
│                                decision.c, profil_collecte.json
├── GUIDE.md                     construire son propre projet, en questions et réponses
├── DIFFERENCES_ST.md            différences avec le projet de ST
├── tools/profil_collecte.json   profil de collecte : classes à renommer, 8 trames 8×8
├── tools/template_logger_gui.py collecte en interface graphique (outil commun outils/)
├── tools/template_logger.py     la même chose en ligne de commande
└── tests/                       tests PC (make test) : construction du signal, profil, outil commun
```

---

## 1. Démarrer

1. ⚠️ Sortir les cartes de leur blister avec précaution (broches pointues) ; enficher la X-NUCLEO-53L5A1
   sur la NUCLEO-L476RG, brancher le câble USB.
2. **Copier le dossier** `tof_template/` sous le nom de votre projet (par exemple `posture/`), et dans la
   copie, renommer le projet si vous voulez le garder à côté du gabarit dans CubeIDE : dossier
   `NUCLEO_L476RG_TOF_TEMPLATE`, fichier `.ioc`, et le nom dans `.project` et `.cproject`.
3. *File > Import > General > Existing Projects into Workspace* → le dossier du projet (voir
   [`CUBEIDE_IMPORT.md`](../CUBEIDE_IMPORT.md)). Compiler, flasher : le terminal (115200 bauds) affiche
   « # Gabarit ToF : mode COLLECTE », puis « # En attente d'une cible » chaque seconde.
4. Mettre la main devant le capteur : une ligne CSV de 512 nombres part, la LED LD2 s'allume pendant la
   construction du signal.

Le mode se choisit avec `APP_MODE` dans `Inc/app_config.h` (`0` collecte, `1` NanoEdge), ou dans les
symboles du préprocesseur (*Project > Properties > C/C++ Build > Settings > MCU GCC Compiler >
Preprocessor*, `APP_MODE=1`) pour qu'un `git pull` ne le change pas.

## 2. Le parcours NanoEdge

1. **Collecter** (mode 0) : renommer les classes dans `tools/profil_collecte.json` (ce seront les noms des
   fichiers CSV, puis des classes NanoEdge), puis `python tools/template_logger_gui.py`. Classe avec les
   touches 1 à 9, **Espace** pour une passe, **Retour arrière** pour retirer un signal raté. Les options du
   profil sont résumées dans [`outils/README.md`, section « Le profil »](../outils/README.md#le-profil).
2. **Générer la librairie** dans NanoEdge AI Studio : projet **N-Class classification**, cible
   **STM32L476RG**, capteur **Generic, 1 axe**, 512 points (ou la taille de votre signal) ; un fichier par
   classe ; benchmark, validation, compilation **Float ABI hard, FPU fpv4-sp-d16**.
3. **Intégrer** : `NanoEdgeAI.h` → `Inc/`, `libneai.a` → `Src/` (en garder une copie hors du dépôt),
   `APP_MODE 1`, *Project > Clean*, compiler, flasher : une ligne `RESULTAT …` par signal.

La librairie fournie est le modèle de ST (512 valeurs) : le mode 1 compile et tourne avec elle, mais ses
classes ne veulent rien dire pour votre projet. Le firmware vérifie la librairie à la compilation : si
elle n'attend pas `SIGNAL_LEN` valeurs, un `#error` le dit.

## 3. Adapter le gabarit à votre projet

### `Src/signal.c` : ce que voit l'IA

| Fonction | Rôle |
|---|---|
| `signal_init()` | remise à zéro |
| `signal_push(trame)` | reçoit chaque trame (15 par seconde) ; retourne 1 quand un signal est prêt, 0 sinon ; -1 ou -2 pour un passage rejeté (trop bref, trop long), annoncé par `app.c` |
| `signal_get(buf)` | copie le signal prêt : `SIGNAL_LEN` valeurs, de préférence entre 0 et 100 |
| `signal_busy()`, `signal_zones()` | pour la LED et les messages d'attente |
| `signal_zone_ok(trame, i)` | outil : la zone i a-t-elle une mesure valide dans la fenêtre ? |

Une trame (`tof_frame_t`, `Inc/tof_frame.h`) contient 64 distances en mm (`distance_mm[i]`) et 64 statuts
(`status[i]` : 5, 6 ou 9 = mesure valide ; 255 = pas de cible). Zone n° i : colonne `i % 8`, ligne `i / 8`.

**Si la taille du signal change**, la modifier partout : `SIGNAL_FRAMES`, `SIGNAL_AXES`, `SIGNAL_LEN` dans
`Inc/app_config.h`, `longueur` et
`affichage` dans `tools/profil_collecte.json`, et le projet du Studio. Des `#error` et `make test` signalent
les oublis. Exemple complet, un signal à 4 axes comme les Gestes : [`GUIDE.md`](GUIDE.md), questions 13 et 16.

### `Src/decision.c` : ce que fait la carte

| Fonction | Rôle |
|---|---|
| `decision_init()` | au démarrage (mode 1) ; affiche par défaut les classes de la librairie |
| `decision_on_result(best, probs, n)` | un résultat : indice de la classe la plus probable, probabilités |
| `decision_on_frame(trame)` | à chaque trame (mode 1) : suivi en continu, par exemple la position d'une main envoyée au PC |
| `decision_loop(now)` | à chaque tour de boucle : temporisations, animations, LED |
| `decision_on_key(c)` | une touche du terminal série, ou le bouton bleu B1 (`c = 'B'`) |

Pour retrouver une classe par son nom : `tof_ai_class_index("pierre")` ; son nom : `tof_ai_class_name(k)`.
Sorties série : `uart_puts()`, `uart_put_int()`, `uart_put_pct()` (`Inc/uart_io.h`).

### Ce que font les trois parcours

| Projet | `signal.c` | `decision.c` | Voir |
|---|---|---|---|
| **Pierre-Feuille-Ciseaux** | ne garder que la main (fenêtre de profondeur derrière le point le plus proche), la **recentrer** dans la grille, 8 trames | un **jeu** : compte à rebours, coup du STM32, adversaire qui apprend vos habitudes, score | [`tof_template/PARCOURS_PFC.md`](tof_template/PARCOURS_PFC.md) |
| **Sentinelle** | **toute la scène**, en continu, sans déclenchement (`SIGNAL_MIN_ZONES` 0), fenêtre jusqu'à 2 m | une **alarme** qui ne se déclenche qu'après plusieurs signaux anormaux, et une carte des changements | [`tof_template/PARCOURS_SENTINELLE.md`](tof_template/PARCOURS_SENTINELLE.md) |
| **Gestes** | 4 grandeurs par trame (**centre** x, y, **distance**, **surface** de la main), un signal par passage de la main, rééchantillonné sur 32 instants (`SIGNAL_LEN` 128, `SIGNAL_AXES` 4) | une ligne `@GESTE,…` par geste, la position de la main en continu, pour piloter le PC | [`tof_template/PARCOURS_GESTES.md`](tof_template/PARCOURS_GESTES.md) |

D'autres idées pour ce capteur sont dans [`idees_tof_nanoedge.md`](../idees_tof_nanoedge.md) : coach de
posture devant l'écran, comptage à une porte, niveau de remplissage, thérémine, souris sans contact…

## 4. Réglages (`Inc/app_config.h`)

| Paramètre | Défaut | Rôle |
|---|---|---|
| `APP_MODE` | 0 | 0 collecte, 1 NanoEdge |
| `TOF_MIN_MM` / `TOF_MAX_MM` | 40 / 400 | fenêtre de distance (reprise par `app_x-cube-tof1.c` sous les noms `MIN_THRESHOLD` / `MAX_THRESHOLD`) |
| `TOF_TARGET_CLOSEST` | 0 | 1 = la cible la plus proche par zone (une main au-dessus d'un fond) ; 0 = la plus forte, comme ST |
| `SIGNAL_FRAMES`, `SIGNAL_AXES`, `SIGNAL_LEN` | 8, 1, 512 | forme du signal (voir plus haut) |
| `SIGNAL_MIN_ZONES` | 3 | zones dans la fenêtre pour déclencher un signal |
| `DECISION_MIN_CONFIDENCE` | 0.60 | sous cette probabilité, `RESULTAT ? pas reconnu` |

## 5. Outils PC

- **Collecte** : `tools/template_logger_gui.py` (outil commun `outils/`), avec l'affichage en grille 8×8 et
  les distances en cm (case *Distances*).
- **Reconnaissance** : l'outil générique
  [ST_Phelma_Hackathon_tools](https://github.com/JC-Toussaint/ST_Phelma_Hackathon_tools) lit les lignes
  `RESULTAT …` avec, dans son profil, la section :
  ```json
  "reconnaissance": {"motif": "^RESULTAT\\s+(?P<classe>\\S+)(?:\\s+(?P<confiance>\\d+)%)?", "rejet": ["?"]}
  ```

## 6. Tests sur PC

```bash
cd tests
make test     # construction du signal (signal.c), profil de collecte, outil commun, projet CubeIDE,
              # et parcours : les fichiers de exemples/ compilent et produisent des signaux
```

Sous Linux, WSL2 ou Windows (MSYS2) : voir « Tests » dans le README racine. **Si vous modifiez `signal.c`,
adaptez `tests/test_host.c`** : il décrit le comportement attendu, et vous évite de chercher un bogue sur
la carte.

## 7. Limites

- Le gabarit vise la **classification N-classes**, comme les trois projets. La détection d'anomalie avec
  apprentissage sur la carte (variante de la Sentinelle) utilise une autre API NanoEdge (projet *Anomaly detection* du Studio).
- En collecte, l'envoi d'une ligne de 512 valeurs prend jusqu'à 0,2 s : le signal suivant commence après.
  Pour des signaux qui se chevauchent (fenêtre glissante), voir Pierre-Feuille-Ciseaux.
