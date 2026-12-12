# Construire son projet ToF pas à pas

Ce guide accompagne le [gabarit](README.md) sous forme de **questions et réponses**. Pour chaque question,
**cherchez d'abord votre propre réponse** (en équipe, sur papier), puis dépliez la réponse proposée.
Les exemples renvoient aux trois parcours : Pierre-Feuille-Ciseaux (PFC), la Sentinelle et les
Gestes. Les extraits de code de ce guide ont été compilés et essayés sur PC.

**Première fois ?** Commencez par un parcours d'une journée, qui reconstruit un projet pas à pas :
[Gestes](PARCOURS_GESTES.md), [Pierre-Feuille-Ciseaux](PARCOURS_PFC.md) ou [Sentinelle](PARCOURS_SENTINELLE.md) ; revenez ensuite à ce guide pour
votre propre projet.

Le chemin, en résumé :

| Étape | Questions | Fichier touché |
|---|---|---|
| A. Concevoir | 1 à 5 | aucun : papier et crayon |
| B. Mettre en place | 6 à 8 | copie du gabarit |
| C. Le signal | 9 à 13 | `Src/signal.c`, `Inc/app_config.h` |
| D. Collecter | 14 à 16 | `tools/profil_collecte.json` |
| E. NanoEdge AI Studio | 17 et 18 | `Inc/NanoEdgeAI.h`, `Src/libneai.a` |
| F. La décision | 19 à 21 | `Src/decision.c` |
| G. Tester et dépanner | 22 à 24 | `tests/` |

---

## A. Concevoir

### 1. Que doit reconnaître votre projet ?

<details><summary>Réponse</summary>

Écrivez la liste de vos **classes** : 2 à 6 situations différentes que la carte doit distinguer. Ces noms
deviendront les noms des fichiers CSV, puis des classes NanoEdge : choisissez des noms simples, sans espace
ni accent (`droit`, `penche`, `absent`).

- PFC : `pierre`, `feuille`, `ciseaux`. Sentinelle : `normal`, `anomalie`. Gestes : `gauche`, `droite`,
  `haut`, `bas`, `pousser`.
- Prévoyez souvent une classe **« autre »** (rien de particulier, quelqu'un qui passe…) : sans elle, la carte
  range tout dans l'une de vos classes, même ce qui n'y ressemble pas.
- Le capteur voit **64 distances, 15 fois par seconde** : une **forme grossière** (une main, un corps) ou un
  **mouvement**, pas un détail de quelques millimètres (compter des doigts serrés, lire un texte).
</details>

### 2. Où placer le capteur, et à quelle distance ?

<details><summary>Réponse</summary>

Le capteur voit un cône d'environ **45°** : à 20 cm, un carré d'environ 16 cm de côté ; à 1 m, environ 80 cm.
Placez-le pour que **ce qui change d'une classe à l'autre** occupe une bonne partie de la grille, et notez la
distance utile : elle donnera `TOF_MIN_MM` et `TOF_MAX_MM` (question 11).

- PFC : à plat, main 4 à 20 cm au-dessus. Gestes : à plat, main 10 à 30 cm au-dessus. Sentinelle : face à
  une scène, à 0,5–1,5 m (2 m au plus).
- Fixez le capteur et notez sa position : **il ne faudra plus la changer** entre la collecte et la
  démonstration, car NanoEdge apprend la scène telle qu'il l'a vue.
</details>

### 3. La situation à reconnaître est-elle immobile ou en mouvement ?

<details><summary>Réponse</summary>

C'est la question qui décide de la forme du signal.

| Situation | Signal | Exemple |
|---|---|---|
| **immobile** (une pose, un objet présent) | **1 trame** suffit (64 valeurs) | posture devant l'écran, niveau d'un bac |
| **forme qui bouge un peu** | **quelques trames de distances** (8 × 64 = 512 valeurs) | PFC, Sentinelle, le gabarit par défaut |
| **mouvement** (un trajet, un geste) | **quelques grandeurs par trame**, suivies dans le temps | Gestes : 4 grandeurs × 32 instants |

Plus le signal est long, plus il faut d'exemples pour que NanoEdge apprenne. Commencez simple.
</details>

### 4. Quand la carte doit-elle produire un signal ?

<details><summary>Réponse</summary>

- **Dès qu'une cible apparaît** (le gabarit par défaut, PFC, Gestes) : on ne classe que lorsqu'il se passe
  quelque chose. Réglage : `SIGNAL_MIN_ZONES` (zones qui doivent voir une cible pour démarrer).
- **En continu** (la Sentinelle, une posture) : un signal après l'autre, même quand rien ne bouge. Réglage :
  `SIGNAL_MIN_ZONES 0`.
- **Sur un événement découpé** (Gestes : de l'entrée à la sortie de la main) : plus juste, mais plus de code
  (voir `exemples/gestes/signal.c` et le [parcours Gestes](PARCOURS_GESTES.md)).
</details>

### 5. Que doit faire la carte quand elle a reconnu quelque chose ?

<details><summary>Réponse</summary>

C'est la partie « application » : afficher, allumer la LED, compter, jouer, envoyer une commande au PC…
Notez aussi **ce qui doit se passer quand la carte hésite** (probabilité faible) : souvent, ne rien faire.

- PFC : un jeu (le STM32 joue son coup, compte les points). Sentinelle : une alarme, seulement après
  plusieurs signaux anormaux. Gestes : une ligne `@GESTE,…` que lit un programme sur le PC.

Ce sera `Src/decision.c` (partie F).
</details>

---

## B. Mettre en place

### 6. Comment créer mon projet à partir du gabarit ?

<details><summary>Réponse</summary>

1. Copier le dossier `tof_template/` sous le nom de votre projet, à la racine du dépôt (par exemple
   `posture/`) : les chemins vers `outils/` et `cubeide_cible.py` restent justes.
2. Si vous voulez garder le gabarit à côté dans CubeIDE, renommer dans la copie le dossier
   `NUCLEO_L476RG_TOF_TEMPLATE`, le fichier `.ioc`, et le nom dans `.project` et `.cproject`.
3. *File > Import > General > Existing Projects into Workspace* → le dossier du projet (voir
   [`CUBEIDE_IMPORT.md`](../CUBEIDE_IMPORT.md)).
</details>

### 7. Comment vérifier que le capteur fonctionne, avant d'écrire du code ?

<details><summary>Réponse</summary>

Compiler et flasher **sans rien modifier** (`APP_MODE 0`), ouvrir un terminal série (Tera Term, 115200
bauds) :

```
# Gabarit ToF : mode COLLECTE (une ligne CSV par signal)
# Pret. Un signal = 512 valeurs, des qu'une cible est entre 40 et 400 mm (115200 bauds)
# En attente d'une cible (15 trames/s, 0 zones dans la fenetre, il en faut 3)
```

Mettez la main à 20 cm : une ligne de 512 nombres part, la LED LD2 s'allume. Le nombre de **trames par
seconde doit être proche de 15**. Si un message `# ERREUR : init VL53L5CX` s'affiche, la carte d'extension
est mal enfoncée.
</details>

### 8. Comment voir ce que voit le capteur ?

<details><summary>Réponse</summary>

Fermer Tera Term, puis `python tools/template_logger_gui.py` (choisir le port, *Connecter*) : la grille 8×8
montre chaque signal, clair = proche. La case **Distances (D)** affiche les distances en cm dans chaque zone.
Sans carte : `--demo`. C'est le meilleur moyen de **régler la position du capteur** (question 2) et la
fenêtre de distance (question 11).
</details>

---

## C. Le signal (`Src/signal.c`)

### 9. Que fait `signal.c` par défaut ?

<details><summary>Réponse</summary>

Comme l'exemple de ST : dès que `SIGNAL_MIN_ZONES` zones voient une cible entre `TOF_MIN_MM` et
`TOF_MAX_MM`, il garde cette trame et les 7 suivantes. Chaque zone vaut `distance × 100 / TOF_MAX_MM`
(0 à 100) ; une zone sans cible valide dans la fenêtre vaut `100` (le fond). Le signal fait 8 × 64 = **512
valeurs**, rangées trame après trame.

Une trame (`tof_frame_t`) contient `distance_mm[64]` et `status[64]`. La zone n° `i` est en colonne
`i % 8`, ligne `i / 8`. `signal_zone_ok(f, i)` dit si la zone `i` a une mesure fiable (statut 5, 6 ou 9)
dans la fenêtre.
</details>

### 10. Mon projet a-t-il besoin de modifier `signal.c` ?

<details><summary>Réponse</summary>

Pas forcément. Beaucoup de projets se règlent **sans code**, dans `Inc/app_config.h` :

| Besoin | Réglage |
|---|---|
| une situation immobile (question 3) | `SIGNAL_FRAMES 1` : 64 valeurs |
| un signal en continu (question 4) | `SIGNAL_MIN_ZONES 0` |
| une autre distance de travail | `TOF_MIN_MM`, `TOF_MAX_MM` (question 11) |
| une main au-dessus d'un fond | `TOF_TARGET_CLOSEST 1` : la cible la plus proche par zone |

Modifiez `signal.c` seulement si l'IA doit voir **autre chose que des distances brutes** : une partie de la
scène (question 12) ou des grandeurs calculées (question 13).
</details>

### 11. Comment choisir `TOF_MIN_MM` et `TOF_MAX_MM` ?

<details><summary>Réponse</summary>

- `TOF_MIN_MM` : la distance la plus courte utile (au moins 40 mm, limite du capteur).
- `TOF_MAX_MM` : juste au-delà de la zone utile. **Tout ce qui est plus loin devient du fond** : un plafond,
  un mur, une personne derrière. Trop grand, le fond entre dans le signal et brouille l'apprentissage.

Ces deux valeurs règlent aussi le capteur : `X-CUBE-TOF1/App/app_x-cube-tof1.c` les reprend sous les noms
de ST (`MIN_THRESHOLD`, `MAX_THRESHOLD`). On ne les change que dans `app_config.h`.
</details>

### 12. Comment ne garder que la main, et pas le bras ni le fond ?

<details><summary>Réponse</summary>

On cherche la zone la plus proche (le bout de la main) et on ne garde que les zones **à moins de 15 cm
derrière elle**. C'est ce que fait PFC (`exemples/pierre_feuille_ciseaux/signal.c`, qui recentre aussi la
main dans la grille). Dans `Src/signal.c`, remplacez `signal_push()` par :

```c
int signal_push(const tof_frame_t *f)
{
    /* 1. La zone valide la plus proche : le bout de la main. */
    int dmin = TOF_MAX_MM + 1;
    zones = 0;
    for (int i = 0; i < TOF_ZONES; i++) {
        if (signal_zone_ok(f, i)) {
            zones++;
            if (f->distance_mm[i] < dmin) {
                dmin = f->distance_mm[i];
            }
        }
    }
    if (frames == 0 && zones < SIGNAL_MIN_ZONES) {
        return 0;
    }
    /* 2. On ne garde que les zones à moins de 150 mm derrière elle : la main, pas le bras ni le fond. */
    float *dst = &sig_buf[frames * TOF_ZONES];
    for (int i = 0; i < TOF_ZONES; i++) {
        int main = signal_zone_ok(f, i) && f->distance_mm[i] <= dmin + 150;
        dst[i] = main ? 100.0f * (float)f->distance_mm[i] / (float)TOF_MAX_MM : 100.0f;
    }
    if (++frames < SIGNAL_FRAMES) {
        return 0;
    }
    memcpy(sig_ready, sig_buf, sizeof(sig_ready));
    frames = 0;
    return 1;
}
```

Le signal garde sa forme (8 × 64 = 512 valeurs) : rien d'autre à changer.
</details>

### 13. Comment suivre un mouvement avec quelques grandeurs par trame ?

<details><summary>Réponse</summary>

Au lieu des 64 distances, on résume chaque trame en **4 grandeurs** : centre x et y de la cible, distance
moyenne, surface (nombre de zones). Sur 16 trames, le signal devient 16 instants × 4 axes = **64 valeurs**,
et suit le trajet de la main. C'est une version simplifiée des Gestes (qui découpent en plus chaque geste et
le rééchantillonnent sur 32 instants, pour ne pas dépendre de sa vitesse). Dans `Src/signal.c` :

```c
int signal_push(const tof_frame_t *f)
{
    /* Les zones valides de la trame : leur nombre, et les sommes pour les moyennes. */
    int n = 0;
    float sx = 0.0f, sy = 0.0f, sd = 0.0f;
    for (int i = 0; i < TOF_ZONES; i++) {
        if (signal_zone_ok(f, i)) {
            n++;
            sx += (float)(i % TOF_GRID);              /* colonne 0..7 */
            sy += (float)(i / TOF_GRID);              /* ligne 0..7   */
            sd += (float)f->distance_mm[i];
        }
    }
    zones = n;
    if (frames == 0 && n < SIGNAL_MIN_ZONES) {
        return 0;
    }
    /* 4 grandeurs par instant, entre 0 et 100, rangées x0, y0, d0, s0, x1, y1… */
    float *dst = &sig_buf[frames * SIGNAL_AXES];
    dst[0] = n ? sx / (float)n * 100.0f / (TOF_GRID - 1) : 50.0f;    /* centre x          */
    dst[1] = n ? sy / (float)n * 100.0f / (TOF_GRID - 1) : 50.0f;    /* centre y          */
    dst[2] = n ? sd / (float)n * 100.0f / (float)TOF_MAX_MM : 100.0f; /* distance moyenne  */
    dst[3] = (float)n * 100.0f / (float)TOF_ZONES;                    /* surface (zones)   */
    if (++frames < SIGNAL_FRAMES) {
        return 0;
    }
    memcpy(sig_ready, sig_buf, sizeof(sig_ready));
    frames = 0;
    return 1;
}
```

La **taille du signal change** : voir la question 16 pour tout ce qu'il faut mettre à jour (ici
`SIGNAL_FRAMES 16`, `SIGNAL_AXES 4`, `SIGNAL_LEN (SIGNAL_FRAMES * SIGNAL_AXES)`).
</details>

---

## D. Collecter

### 14. Combien d'exemples faut-il, et comment les varier ?

<details><summary>Réponse</summary>

Visez **100 à 300 signaux par classe**, en **plusieurs passes**, avec **plusieurs personnes**, en variant ce
qui ne doit pas compter (la position exacte, la vitesse, la main, l'éclairage) et jamais ce qui définit la
classe. Gardez une passe de chaque classe à part, pour la validation (`--out test`).

Pendant une passe, **Retour arrière** (*Suppr. dernier*) retire un signal raté ; *Annuler la dernière
passe* retire toute la passe.
</details>

### 15. Que faut-il changer dans `tools/profil_collecte.json` ?

<details><summary>Réponse</summary>

Au minimum, **les noms des classes** (question 1) et le **conseil** affiché pendant la collecte. Le lanceur
`template_logger_gui.py` ne change jamais : c'est le profil qui décrit le signal. Toutes les options sont
dans [`outils/README.md`, section « Le profil »](../outils/README.md#le-profil).

```json
"classes": ["droit", "penche", "absent"],
"conseil": {"droit": "assis normalement, dos contre le dossier…", "penche": "…", "absent": "…"},
```
</details>

### 16. J'ai changé la taille du signal : que faut-il mettre à jour ?

<details><summary>Réponse</summary>

**Quatre endroits**, sinon la compilation ou la collecte le signalent :

| Où | Quoi | Exemple de la question 13 |
|---|---|---|
| `Inc/app_config.h` | `SIGNAL_FRAMES`, `SIGNAL_AXES`, `SIGNAL_LEN` | `16`, `4`, `(SIGNAL_FRAMES * SIGNAL_AXES)` |
| `tools/profil_collecte.json` | `longueur`, `affichage` | voir ci-dessous |
| NanoEdge AI Studio | nombre d'axes, longueur par axe | Generic, **4 axes**, **16 points** |
| `tests/test_host.c` | le comportement attendu de `signal.c` | à adapter |

Pour un signal de grandeurs, l'affichage en **trajectoire** dessine le chemin de la cible sur la grille 8×8
(ou `"courbes"` pour de simples courbes) :

```json
"longueur": 64,
"affichage": {"type": "trajectoire", "taille": 8, "axes": ["x", "y", "distance", "surface"], "instants": 16},
```

`cd tests && make test` vérifie que le profil et `app_config.h` concordent.
</details>

---

## E. NanoEdge AI Studio

### 17. Comment régler le projet dans le Studio ?

<details><summary>Réponse</summary>

1. Projet **N-Class classification**, cible **STM32L476RG**.
2. Capteur **Generic**, avec **`SIGNAL_AXES` axes** et **`SIGNAL_LEN / SIGNAL_AXES` points par axe** : 1 axe
   × 512 points pour le gabarit par défaut, 4 axes × 16 points pour la question 13. Les CSV sont déjà dans
   l'ordre attendu (à chaque instant, les axes à la suite).
3. Importer **un fichier par classe**, en gardant les noms des fichiers.
4. Benchmark : viser **90 %** de précision équilibrée. La **matrice de confusion** montre les classes
   confondues : compléter ces classes, ou revoir le signal (partie C).
5. Validation dans l'émulateur avec les fichiers de test ; compilation **Float ABI hard, FPU fpv4-sp-d16**.
</details>

### 18. Comment intégrer la librairie dans le projet ?

<details><summary>Réponse</summary>

Depuis le `.zip` : `NanoEdgeAI.h` → `Inc/`, `libneai.a` → `Src/` (gardez-en une copie hors du dépôt).
Mettez **`APP_MODE` à 1**, de préférence dans les symboles du préprocesseur (*Project > Properties > C/C++
Build > Settings > MCU GCC Compiler > Preprocessor*, `APP_MODE=1`) pour qu'un `git pull` ne le remette pas
à 0. *Project > Clean*, compiler, flasher : une ligne `RESULTAT classe 87%   (…)` par signal.

Si la librairie n'attend pas `SIGNAL_LEN` valeurs, la compilation s'arrête sur un `#error` qui le dit.
</details>

---

## F. La décision (`Src/decision.c`)

### 19. Comment réagir à une classe précise ?

<details><summary>Réponse</summary>

`decision_on_result()` reçoit l'indice de la classe la plus probable et les probabilités. Retrouvez une
classe **par son nom** avec `tof_ai_class_index()` : l'ordre des classes dans la librairie n'a pas
d'importance. Exemple pour un coach de posture :

```c
void decision_on_result(int best, const float *probs, int n)
{
    (void)n;
    if (best < 0 || probs[best] < DECISION_MIN_CONFIDENCE) {
        return;                                   /* pas sûr : on ne change rien */
    }
    if (best == tof_ai_class_index("penche")) {   /* le nom d'une classe, celui du fichier CSV */
        uart_puts("# Redresse-toi !\r\n");
        HAL_GPIO_WritePin(LD2_GPIO_Port, LD2_Pin, GPIO_PIN_SET);
    } else {
        HAL_GPIO_WritePin(LD2_GPIO_Port, LD2_Pin, GPIO_PIN_RESET);
    }
}
```

Sorties disponibles : `uart_puts()`, `uart_put_int()`, `uart_put_pct()` (`Inc/uart_io.h`), la LED LD2.
</details>

### 20. Comment éviter qu'un seul résultat douteux déclenche une action ?

<details><summary>Réponse</summary>

Deux protections, à combiner :
- un **seuil de confiance** : `DECISION_MIN_CONFIDENCE` (0,60 par défaut) ;
- une **confirmation** : n'agir qu'après plusieurs résultats identiques à la suite. C'est ce que fait la
  Sentinelle pour son alarme.

```c
#define CONFIRMATION 3            /* résultats identiques à la suite avant d'annoncer */

static int last = -1, count = 0;

void decision_on_result(int best, const float *probs, int n)
{
    (void)n;
    if (best < 0 || probs[best] < DECISION_MIN_CONFIDENCE) {
        count = 0;                            /* un résultat douteux casse la série */
        return;
    }
    count = (best == last) ? count + 1 : 1;
    last = best;
    if (count == CONFIRMATION) {              /* annoncé une seule fois par série */
        uart_puts("ETAT ");
        uart_puts(tof_ai_class_name(best));
        uart_puts("\r\n");
    }
}
```
</details>

### 21. Comment faire une action dans le temps, ou réagir à une touche ?

<details><summary>Réponse</summary>

- `decision_loop(now)` est appelée à chaque tour de boucle, avec l'heure en ms (`HAL_GetTick()`) : pour une
  temporisation (« alerte si penché depuis plus de 10 s »), une animation de la LED, un compte à rebours
  (le jeu de PFC).
- `decision_on_key(c)` reçoit les touches tapées dans le terminal série, et `'B'` pour un appui sur le bouton
  bleu B1 : pour lancer une manche, remettre un score à zéro, changer de mode.

Pour piloter le PC, écrivez une ligne facile à lire par un programme (`ETAT penche`, `@GESTE,droite,93`) :
l'outil [ST_Phelma_Hackathon_tools](https://github.com/JC-Toussaint/ST_Phelma_Hackathon_tools) sait afficher
les résultats d'après une expression régulière de son profil (voir le [README](README.md), section 5).
</details>

---

## G. Tester et dépanner

### 22. Comment tester `signal.c` sans la carte ?

<details><summary>Réponse</summary>

`tests/test_host.c` fabrique des trames (une cible, rien, un objet trop loin) et vérifie le signal produit ;
`cd tests && make test` le compile et le lance sur le PC, avec le contrôle du profil. **Quand vous modifiez
`signal.c`, modifiez aussi ce test** : écrire ce que vous attendez avant d'essayer sur la carte fait gagner
beaucoup de temps.
</details>

### 23. Le benchmark est bon, mais la carte se trompe : que faire ?

<details><summary>Réponse</summary>

Presque toujours, **les conditions ont changé** entre la collecte et l'essai : capteur déplacé, autre
éclairage, autre personne, fond différent. Collectez dans les conditions de la démonstration, avec plus de
variété. Si deux classes restent confondues, l'IA ne voit pas ce qui les distingue : revoyez le signal
(fenêtre de distance, main seule, grandeurs).
</details>

### 24. Messages d'erreur fréquents

<details><summary>Réponse</summary>

| Message | Cause et solution |
|---|---|
| `#error La librairie NanoEdge n'attend pas SIGNAL_LEN valeurs` | le projet du Studio n'a pas la taille du signal (question 17), ou c'est encore la librairie modèle de ST |
| `#error … (Inc/app_config.h) …` | une valeur de `app_config.h` sort des limites du capteur : le message dit laquelle |
| `# ERREUR : init NanoEdge` | librairie non générée, ou moins de 2 classes |
| `# En attente d'une cible` en permanence | rien dans la fenêtre : `TOF_MAX_MM` trop petit, ou `SIGNAL_MIN_ZONES` trop grand |
| `Ligne ignorée : N valeurs au lieu de M` (outil de collecte) | `longueur` du profil différente de `SIGNAL_LEN`, ou carte en mode 1 |
| Aucun `RESULTAT` | carte encore en mode collecte (message « mode COLLECTE ») : `APP_MODE 1` |
| « Not able to get mcu target » au débogage | voir [`CUBEIDE_IMPORT.md`](../CUBEIDE_IMPORT.md) |
</details>
