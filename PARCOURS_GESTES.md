# Parcours d'une journée : construire « Gestes sans contact » à partir du gabarit

À la fin de la journée, votre carte reconnaîtra **5 gestes de la main** faits au-dessus du capteur
(← gauche, → droite, ↑ haut, ↓ bas, ◉ pousser) grâce à une **IA que vous aurez entraînée vous-mêmes**, et ces
gestes feront défiler un diaporama sur le PC.

**Aucune connaissance préalable n'est supposée.** Suivez les étapes dans l'ordre, sans en sauter. Chaque
étape dit **quoi faire**, **ce que vous devez voir**, et propose des **expériences** : on change **un seul
réglage à la fois**, on observe, puis on revient à la valeur de départ. C'est ainsi qu'on comprend ce que
fait chaque réglage.

Les fichiers à recopier sont tout prêts dans [`exemples/gestes/`](exemples/gestes/), y compris les deux
programmes du PC qui utilisent les gestes (la télécommande et le simulateur de vol) : vous n'avez pas à
taper de code, mais à **le lire et le comprendre**.

📖 **Pour lire ce parcours mis en forme** (tableaux, réponses à déplier) : ouvrez-le sur la page GitHub du
dépôt, ou dans Visual Studio Code (**Ctrl+Maj+V**). Dans un éditeur de texte simple (Bloc-notes), il reste
lisible, mais les `**`, les `|` des tableaux et les balises `<details>` apparaissent tels quels.

### Les symboles

| Symbole | Signification |
|---|---|
| 👉 | une action à faire |
| ✅ | un contrôle : vous devez voir cela avant de continuer ; sinon, voir « Si ça ne marche pas » |
| 🧪 | une expérience : notez votre **prédiction** avant d'essayer, puis ce que vous **observez** |
| ❓ | une question : cherchez la réponse en équipe, puis dépliez la réponse proposée |
| ⚠️ | un piège fréquent |

### Le programme de la journée

| Heure | Étape | Résultat |
|---|---|---|
| 9 h 00 | [1. Matériel et premier flash](#1-matériel-et-premier-flash) | la carte envoie des mesures |
| 9 h 40 | [2. Ce que voit le capteur](#2-ce-que-voit-le-capteur) | vous savez régler la fenêtre de distance |
| 10 h 20 | [3. Un premier signal de geste](#3-un-premier-signal-de-geste) | la trajectoire de la main s'affiche |
| 11 h 10 | [4. Découper les gestes](#4-découper-les-gestes) | un geste = un signal, quelle que soit sa vitesse |
| 12 h 15 | *pause* | |
| 13 h 15 | [5. Collecter les exemples](#5-collecter-les-exemples) | 5 fichiers CSV, un par geste |
| 14 h 15 | [6. Entraîner l'IA dans NanoEdge AI Studio](#6-entraîner-lia-dans-nanoedge-ai-studio) | une librairie à plus de 90 % |
| 15 h 00 | [7. La carte reconnaît les gestes](#7-la-carte-reconnaît-les-gestes) | `@GESTE,droite,93,…` dans le terminal |
| 15 h 30 | [8. Piloter le PC](#8-piloter-le-pc) | le diaporama défile d'un geste |
| 16 h 00 | [9. Améliorer la reconnaissance](#9-améliorer-la-reconnaissance) | des mesures pour choisir les réglages |
| 16 h 45 | [10. Préparer la démonstration](#10-préparer-la-démonstration) | |

---

## 0. Avant le jour J (à faire chez soi, 1 heure)

Les téléchargements sont longs : faites-les **avant**.

1. 👉 **STM32CubeIDE** (st.com, compte myST gratuit) : l'éditeur et le compilateur du programme de la carte.
2. 👉 **NanoEdge AI Studio** (stm32ai.st.com, formulaire, licence reçue par courriel) : il fabrique l'IA.
   Lancez-le une fois pour vérifier qu'il démarre.
3. 👉 **Python 3** (python.org, cocher « Add Python to PATH »), puis dans PowerShell :
   ```
   pip install pyserial pyautogui
   ```
4. 👉 **Tera Term** : un terminal série, pour lire ce qu'écrit la carte.
5. 👉 Récupérer le dépôt **sur le disque Windows**, par exemple dans `Documents` :
   ```
   cd $HOME\Documents
   git clone https://github.com/jonathanmisuel/ST_Phelma_Hackathon_etudiants.git
   ```

✅ `python --version` répond, CubeIDE et NanoEdge AI Studio s'ouvrent.

---

## 1. Matériel et premier flash

*Durée : 40 minutes. Fichiers : aucun à modifier.*

### 1.1 Monter les cartes

1. ⚠️ Sortez les cartes de leur blister **avec précaution** : les broches, sous les cartes, sont pointues.
   Tenez-les par les bords.
2. 👉 Enfichez la carte **X-NUCLEO-53L5A1** (le capteur) sur la **NUCLEO-L476RG** : les connecteurs noirs
   s'emboîtent d'une seule façon.
3. 👉 Posez l'ensemble **à plat, capteur vers le plafond**, avec **rien au-dessus dans les 35 cm**.
4. 👉 Branchez le câble USB au PC.

### 1.2 Créer votre projet

1. 👉 Dans l'Explorateur de fichiers, copiez le dossier `ST_Phelma_Hackathon_etudiants\tof_template` et collez-le
   dans le même dossier `ST_Phelma_Hackathon_etudiants` sous le nom **`mes_gestes`**.
2. 👉 Dans CubeIDE : *File > Import > General > Existing Projects into Workspace* → *Browse* →
   `ST_Phelma_Hackathon_etudiants\mes_gestes\NUCLEO_L476RG_TOF_TEMPLATE` → *Finish*.

⚠️ N'importez **que votre copie**, pas `tof_template` lui-même : deux projets du même nom ne peuvent pas
cohabiter dans CubeIDE. En cas de souci d'import, voir [`CUBEIDE_IMPORT.md`](../CUBEIDE_IMPORT.md).

### 1.3 Compiler et flasher

1. 👉 Sélectionnez le projet, puis le marteau (*Build*). En bas, la console doit finir par
   `Build Finished. 0 errors`.
2. 👉 Bouton *Run* (flèche verte) : le programme est copié dans la carte (« flasher »).
3. 👉 Ouvrez Tera Term : *Série*, le port « STLink », *Configuration > Port série* : **115200** bauds.
   Appuyez sur le bouton **noir** (RESET) de la carte.

✅ Vous lisez :
```
# Gabarit ToF : mode COLLECTE (une ligne CSV par signal)
# Pret. Un signal = 512 valeurs, des qu'une cible est entre 40 et 400 mm (115200 bauds)
# En attente d'une cible (15 trames/s, 0 zones dans la fenetre, il en faut 3)
```
✅ Main à 20 cm au-dessus du capteur : des lignes de 512 nombres défilent et la LED verte LD2 s'allume.

❓ **Que signifie « 15 trames/s » ?**
<details><summary>Réponse</summary>

Le capteur prend **15 « photos » de distances par seconde**. Chaque photo (une **trame**) contient
**64 distances**, une par case d'une grille 8 × 8 : le capteur voit un cône d'environ 45°, découpé en 64
petits secteurs. Ce n'est pas une image : seulement « à quelle distance est l'objet le plus visible dans
cette direction ».
</details>

---

## 2. Ce que voit le capteur

*Durée : 40 minutes. Fichier : `Inc/app_config.h`.*

### 2.1 Voir la grille

1. 👉 **Fermez Tera Term** (un seul programme à la fois sur le port), puis dans PowerShell :
   ```
   cd $HOME\Documents\ST_Phelma_Hackathon_etudiants\mes_gestes
   python tools\template_logger_gui.py
   ```
2. 👉 Choisissez le port, *Connecter*. Passez la main au-dessus du capteur.
3. 👉 Cochez **Distances (D)** : la distance en cm s'affiche dans chaque case.

✅ La grille montre une tache claire sous votre main ; plus la main est proche, plus elle est claire.

❓ **Pourquoi la grille paraît-elle inversée quand vous bougez la main ?**
<details><summary>Réponse</summary>

Le capteur regarde **vers le haut** : il voit votre main **par en dessous**. Ce qui est à votre droite
apparaît à gauche de sa grille, comme dans un miroir. Les cases *miroir ↔* et *miroir ↕* retournent
**l'affichage seulement** : l'IA, elle, apprendra très bien avec l'image « à l'envers ».
</details>

### 2.2 Régler la fenêtre de distance

Ouvrez `Inc/app_config.h` dans CubeIDE. Les réglages du capteur sont en haut :

```c
#define TOF_TARGET_CLOSEST 0       /* 1 = la cible la plus proche (une main) ; 0 = la plus forte */
#define TOF_MIN_MM         40      /* en dessous, ignoré */
#define TOF_MAX_MM         400     /* au-delà, c'est le fond */
```

💡 Ces valeurs règlent aussi le capteur : `X-CUBE-TOF1/App/app_x-cube-tof1.c` (le code de l'exemple ST) les
reprend sous les noms `MIN_THRESHOLD` et `MAX_THRESHOLD`. On ne les change donc **que dans `app_config.h`**.

Pour chaque expérience : modifiez, *Build*, *Run*, reconnectez l'interface, observez, **puis remettez la
valeur de départ**.

🧪 **Expérience 1 : `TOF_MAX_MM`**

| Valeur | Prédiction | Observation : à quelle hauteur la main est-elle encore vue ? Le plafond apparaît-il ? |
|---|---|---|
| 200 | | |
| 400 (départ) | | |
| 1500 | | |

<details><summary>Ce qu'il faut retenir</summary>

Tout ce qui est plus loin que `TOF_MAX_MM` devient du **fond** (case vide). Trop petit, la main n'est vue
que tout près du capteur ; trop grand, le plafond, un mur ou votre tête entrent dans le signal et
brouilleront l'IA. Pour des gestes à 10–30 cm, **350 mm** est un bon choix : on le prendra à l'étape 3.
</details>

🧪 **Expérience 2 : `TOF_TARGET_CLOSEST`**. Tenez la main à 25 cm, au-dessus d'un plafond assez bas ou d'une
étagère.

| Valeur | Observation : la tache de la main est-elle nette ? Des cases « sautent »-elles ? |
|---|---|
| 0 (départ) | |
| 1 | |

<details><summary>Ce qu'il faut retenir</summary>

Dans chaque case, le capteur peut voir **plusieurs objets** (la main et, derrière, le plafond). Avec `0`, il
rend le plus « visible » (souvent le plus grand) ; avec `1`, **le plus proche**. Pour suivre une main,
on veut toujours la plus proche : **1**.
</details>

---

## 3. Un premier signal de geste

*Durée : 50 minutes. Fichiers : `Inc/app_config.h`, `Inc/signal.h`, `Src/signal.c`,
`tools/profil_collecte.json`.*

❓ **L'IA doit reconnaître un mouvement. Faut-il lui donner les 64 distances de chaque trame ?**
<details><summary>Réponse</summary>

Non. Pour un geste, ce qui compte est **où est la main et comment elle se déplace**, pas la forme exacte de
chaque case. On résume chaque trame en **4 grandeurs** :
- **x** et **y** : le **centre** de la main dans la grille (moyenne des numéros de colonne et de ligne des cases
  qui la voient) ;
- **distance** : la distance moyenne de la main ;
- **surface** : le **nombre de cases** qui la voient (elle grandit quand la main s'approche).

Un geste devient alors 4 courbes dans le temps, au lieu de milliers de nombres : l'IA apprend bien plus vite,
avec moins d'exemples.
</details>

### 3.1 Recopier les fichiers du signal

Dans l'Explorateur, depuis `mes_gestes\exemples\gestes\` vers votre projet `mes_gestes\NUCLEO_L476RG_TOF_TEMPLATE\` :

| Fichier d'exemple | À copier vers (remplacer) |
|---|---|
| `app_config.h` | `Inc\app_config.h` |
| `signal.h` | `Inc\signal.h` |
| `signal_v1.c` | `Src\signal.c` (renommer en `signal.c`) |
| `decision.c` | `Src\decision.c` |
| `profil_collecte.json` | `mes_gestes\tools\profil_collecte.json` |

(Rien à changer dans `X-CUBE-TOF1/App/app_x-cube-tof1.c` : il reprend les valeurs de `app_config.h`.)

👉 Dans CubeIDE : clic droit sur le projet > *Refresh* (F5), puis *Project > Clean*, *Build*, *Run*.

❓ **Qu'est-ce qui a changé dans `app_config.h` ?** Comparez les deux versions.
<details><summary>Réponse</summary>

| Réglage | Avant | Après | Pourquoi |
|---|---|---|---|
| `TOF_TARGET_CLOSEST` | 0 | **1** | la main, pas le plafond (expérience 2) |
| `TOF_MAX_MM` | 400 | **350** | au-delà de 35 cm, c'est le fond (expérience 1) |
| `SIGNAL_AXES` | 1 | **4** | 4 grandeurs par instant : x, y, distance, surface |
| `SIGNAL_FRAMES` | 8 | **32** | 32 instants par geste |
| `SIGNAL_LEN` | 8 × 64 × 1 = 512 | **32 × 4 = 128** | la taille du signal envoyé à l'IA |

Plus un bloc `GEST_…` qui servira à l'étape 4.
</details>

### 3.2 Lire `signal_v1.c`

Ouvrez `Src/signal.c` (votre copie de `signal_v1.c`). Repérez :
- `signal_hand()` : pour une trame, parcourt les 64 cases, garde celles qui voient quelque chose dans la
  fenêtre (`signal_zone_ok`), et calcule le centre, la distance moyenne et le nombre de cases ;
- `signal_push()` : appelée 15 fois par seconde ; dès que la main est là, range les 4 grandeurs de chaque
  trame, et au bout de 32 trames déclare le signal prêt (`return 1`).

❓ **Dans `dst[0] = x;`, pourquoi x est-il entre 0 et 100, alors que les colonnes vont de 0 à 7 ?**
<details><summary>Réponse</summary>

Parce que `x` arrive **déjà converti** : `dst[0] = x;` ne fait que le ranger. La conversion a lieu plus
haut, dans `signal_hand()`, en deux temps.

**1. Le centre de la main, en numéro de colonne (0 à 7).** La zone n° `i` de la grille est dans la colonne
`i % 8` (le reste de la division par 8) et la ligne `i / 8`. Pour chaque zone qui voit la main
(`signal_zone_ok`), la boucle ajoute sa colonne à `sx` et compte la zone dans `n`. À la fin, `sx / n` est la
**colonne moyenne** des zones de la main : son centre, entre 0 et 7.

Exemple : la main est vue par 4 zones, dans les colonnes 2, 3, 3 et 4 → `sx` = 12, `n` = 4, centre = 3.

**2. Le passage à l'échelle 0 à 100.** La ligne
```c
*x = n ? sx / (float)n * 100.0f / (TOF_GRID - 1) : 50.0f;
```
multiplie ce centre par 100 / 7 (`TOF_GRID - 1` = 7) : la colonne 0 donne 0, la colonne 7 donne 100, et
notre centre 3 donne 3 × 100 / 7 ≈ **42,9**. Si aucune zone ne voit la main (`n` = 0), `x` vaut 50 : le milieu.
(`n ? A : B` se lit « si n n'est pas nul, A, sinon B ».) `y` se calcule de la même façon avec les lignes.

Les deux autres grandeurs sont converties dans `signal_push()`, juste en dessous :
- `dst[2] = d * 100 / TOF_MAX_MM` : la distance, 0 à 350 mm → 0 à 100 (une main à 175 mm donne 50) ;
- `dst[3] = zones * 100 / 64` : la surface, 0 à 64 zones → 0 à 100 (16 zones donnent 25).

**Pourquoi tout ramener entre 0 et 100 ?** Sans cela, la distance (0 à 350) varierait 50 fois plus que le
centre (0 à 7) : pour l'IA, qui compare des nombres, un petit déplacement de la main en profondeur
pèserait bien plus qu'un balayage complet de gauche à droite. À la même échelle, les 4 grandeurs comptent
autant.
</details>

### 3.3 Voir la trajectoire

👉 Fermez Tera Term ; `python tools\template_logger_gui.py`, *Connecter*, faites un balayage de la main de
gauche à droite.

✅ À chaque geste, la grille montre un **trait** : le chemin du centre de la main (cercle blanc = début,
flèche = fin), sa couleur donne la distance (clair = proche), les cercles la surface. En dessous, les 4
courbes.

🧪 **Expérience 3 : la vitesse du geste**. Faites le même balayage **lentement** (2 s), puis **vite** (0,3 s).

| Geste | Prédiction | Observation : le trait couvre-t-il toute la grille ? La fin est-elle vide ? |
|---|---|---|
| lent | | |
| rapide | | |

<details><summary>Ce qu'il faut retenir</summary>

`signal_v1.c` prend toujours **32 trames, soit 2,1 s**, à partir de l'arrivée de la main. Un geste lent est
**coupé** avant la fin ; un geste rapide est suivi de **trames vides** (la main est déjà partie). Pour l'IA,
le même geste fait à deux vitesses donnerait deux signaux très différents : il faudrait le lui apprendre à
toutes les vitesses. C'est ce que corrige l'étape 4.
</details>

🧪 **Expérience 4 : `SIGNAL_MIN_ZONES`** (cases nécessaires pour dire « une main est là »)

| Valeur | Observation : des signaux partent-ils sans main ? Une main éloignée est-elle encore vue ? |
|---|---|
| 1 | |
| 3 (départ) | |
| 10 | |

---

## 4. Découper les gestes

*Durée : 1 heure. Fichier : `Src/signal.c`.*

❓ **Comment savoir quand un geste commence et quand il se termine ?**
<details><summary>Réponse</summary>

Un geste = **un passage de la main** au-dessus du capteur : il commence quand la main **apparaît** (au moins
`SIGNAL_MIN_ZONES` cases) et se termine quand elle **disparaît**. Comme le capteur perd parfois la main une
trame, on attend `GEST_END_ABSENT` trames sans main avant de conclure. On ignore les passages **trop brefs**
(un parasite) et **trop longs** (une main posée, qui ne fait pas de geste).
</details>

❓ **Le geste dure maintenant 5 trames ou 25 trames selon la vitesse. Comment en faire toujours 32 instants ?**
<details><summary>Réponse</summary>

En **rééchantillonnant** : on répartit 32 instants régulièrement entre le début et la fin du geste, et pour
chacun on **interpole** entre les deux trames voisines (une moyenne pondérée). Un geste lent et un geste rapide
donnent alors presque le même signal : l'IA n'a plus à apprendre la vitesse.
</details>

### 4.1 La version finale du signal

👉 Copiez `exemples\gestes\signal.c` vers `Src\signal.c` (il remplace la version 1). *Refresh*, *Build*, *Run*.

### 4.2 Comprendre `signal.c`, fonction par fonction

Ouvrez `Src/signal.c` dans CubeIDE. Lisez les fonctions dans cet ordre.

**① `features()` : les 4 grandeurs d'une trame, la main seulement.** Elle calcule les mêmes grandeurs que
`signal_hand()` dans la version 1 (centre x et y, distance moyenne, nombre de cases), mais ne garde que les
cases **à moins de `GEST_DEPTH_WINDOW_MM` (15 cm) derrière la case la plus proche** du capteur. Exemple : le
bout des doigts à 150 mm, la paume à 170 mm, le poignet à 260 mm, l'avant-bras à 320 mm. La case la plus
proche est à 150 mm : on garde tout ce qui est à moins de 150 + 150 = 300 mm (doigts, paume, poignet), pas
l'avant-bras. Sans cela, le bras qui suit la main tirerait le centre vers lui.

**② `signal_push()` : un automate qui découpe les gestes.** Un automate est un programme qui a un **état**,
et qui change d'état selon ce qu'il voit. Ici, à chaque trame, il regarde si la main est **présente** (au
moins `SIGNAL_MIN_ZONES` = 3 cases) :

| État | Main présente | Main absente |
|---|---|---|
| `ATTENTE` (pas de geste) | un geste commence : on range la trame → `DANS_LE_GESTE` | on attend |
| `DANS_LE_GESTE` | on range la trame ; au-delà de `GEST_MAX_FRAMES` (45 trames, 3 s) : **trop long**, renvoie -2 → `MAIN_POSEE` | on compte les trames sans main (`absent`) ; à `GEST_END_ABSENT` (3) : **fin du geste** → `ATTENTE`, et renvoie 1 (ou -1 si le geste a moins de `GEST_MIN_FRAMES` trames : **trop bref**) |
| `MAIN_POSEE` (main immobile, déjà rejetée) | on attend qu'elle parte | après 3 trames sans main → `ATTENTE` |

Pourquoi attendre **3** trames sans main avant de finir le geste ? Le capteur perd parfois la main pendant une
seule trame : sans cette attente, un geste serait coupé en deux.

Exemple : la main est vue des trames 10 à 18, puis plus du tout. Trames 19 et 20 : `absent` vaut 1 puis 2, on
attend. Trame 21 : `absent` vaut 3, le geste est fini ; il a duré **9 trames** (10 à 18) : il est rééchantillonné
et le signal part.

**③ `resample()` : 9 trames, ou 25, deviennent toujours 32 instants.** Les 32 instants sont répartis
régulièrement du début à la fin du geste. L'instant k tombe à la position `t = k × (n − 1) / 31` dans les
trames du geste (`n` trames, numérotées de 0 à n − 1). Si t tombe entre deux trames, on prend une **moyenne
pondérée** des deux (une interpolation linéaire) :

```
valeur = trame i0 + a × (trame i1 − trame i0)      avec i0 = partie entière de t, i1 = i0 + 1, a = t − i0
```

Exemple avec n = 9 trames : l'instant k = 1 tombe à t = 8 / 31 ≈ 0,26, donc entre la trame 0 et la trame 1,
à 26 % du chemin. Si x valait 20 à la trame 0 et 30 à la trame 1, on prend 20 + 0,26 × (30 − 20) ≈ 22,6.
L'instant 0 est la première trame, l'instant 31 la dernière. Enfin, les 4 grandeurs sont ramenées entre 0
et 100, comme dans la version 1.

✅ Dans Tera Term : un geste franc produit **une seule** ligne de 128 nombres, à la **sortie** de la main.
Un passage éclair affiche `# Passage ignore : trop bref`. Une main immobile plus de 3 s :
`# Passage ignore : trop long`.

✅ Dans l'interface : le même balayage, lent ou rapide, donne maintenant le **même trait** d'un bord à l'autre.

🧪 **Expérience 5 : `GEST_END_ABSENT`** (trames sans main qui terminent le geste). Faites deux balayages
**rapprochés**, puis un balayage en écartant les doigts.

| Valeur | Observation : deux gestes rapprochés donnent-ils 1 ou 2 signaux ? Un geste est-il coupé en deux ? |
|---|---|
| 1 | |
| 3 (départ) | |
| 8 | |

<details><summary>Ce qu'il faut retenir</summary>

Trop petit : le geste est **coupé** dès que le capteur perd la main une trame. Trop grand : deux gestes
rapprochés **fusionnent**, et il faut attendre plus longtemps entre deux gestes. 3 trames (0,2 s) est un bon
compromis.
</details>

🧪 **Expérience 6 : `GEST_DEPTH_WINDOW_MM`**. Faites « pousser » (la main descend vers le capteur puis
remonte), l'avant-bras bien au-dessus du capteur.

| Valeur | Observation : la courbe de surface ; le centre de la main bouge-t-il vers le bras ? |
|---|---|
| 50 | |
| 150 (départ) | |
| 400 | |

### 4.3 Vérifier sur PC (facultatif, 5 minutes)

Dans le dépôt, `cd tof_template\tests` puis `make exemples` (WSL ou MSYS2, voir le README racine) : le `signal.c` des exemples est essayé sur 300 passages simulés.

✅ `ok : parcours Gestes : … gestes decoupes sur le flux simule`.

---

## 5. Collecter les exemples

*Durée : 1 heure. Fichiers : aucun (firmware en mode collecte, `APP_MODE 0`).*

L'IA apprend à partir d'**exemples étiquetés** : pour chaque geste, beaucoup d'exemples de ce geste.

📄 **D'où viennent les noms des classes ?** De la ligne `"classes"` du **profil de collecte**,
`tools\profil_collecte.json`, que vous avez copié depuis l'exemple : l'outil de collecte le lit au démarrage.

```json
"classes": ["gauche", "droite", "haut", "bas", "pousser"],
```

- **L'ordre donne les touches** : **1** `gauche`, **2** `droite`, **3** `haut`, **4** `bas`, **5** `pousser`.
- **Chaque nom devient un fichier** (`gauche.csv`…), puis une classe dans NanoEdge AI Studio.
- Pour vérifier, ouvrez le fichier avec un éditeur de texte (Bloc-notes, VS Code). C'est ici que, pour votre
  propre projet, vous écrirez vos classes : le profil du gabarit de départ contient `classe1`, `classe2`,
  `classe3`, à renommer. Gardez des noms simples : minuscules, sans accent ni espace.

1. 👉 `python tools\template_logger_gui.py`, *Connecter*.
2. 👉 Choisissez la classe avec la touche **1** (`gauche`), puis **Espace** : un compte à rebours, puis la
   passe commence. Faites le geste **30 fois**, en ressortant la main du champ entre deux gestes.
3. 👉 Un geste raté : **Retour arrière** le retire, la passe continue.
4. 👉 Recommencez pour **2** droite, **3** haut, **4** bas, **5** pousser.
5. 👉 Changez de personne : chaque membre de l'équipe fait une passe de chaque geste.
6. 👉 Gardez à part une passe de chaque geste pour le test final : relancez avec
   `python tools\template_logger_gui.py --out test` et faites 10 gestes de chaque.

✅ Dans `mes_gestes\tools\` : `gauche.csv`, `droite.csv`, `haut.csv`, `bas.csv`, `pousser.csv`, avec **au
moins 90 lignes** chacun (3 personnes × 30). Dans `tools\test\` : les mêmes, 10 lignes chacun.

❓ **Faut-il faire les gestes toujours de la même façon, pour que l'IA les reconnaisse bien ?**
<details><summary>Réponse</summary>

**Non, au contraire.** Variez tout ce qui **ne doit pas compter** : la vitesse, la hauteur (10 à 30 cm), la
position (un peu à gauche, à droite), la main, la personne. Gardez seulement ce qui **définit** le geste
(sa direction). L'IA apprend ce qui est commun à tous vos exemples : s'ils sont tous identiques, elle ne
reconnaîtra que ce geste-là, fait exactement ainsi.
</details>

⚠️ Pendant la collecte, l'avis des règles (« regles : droite ») n'existe pas dans ce projet : regardez
simplement le trait, et retirez les gestes ratés.

---

## 6. Entraîner l'IA dans NanoEdge AI Studio

*Durée : 45 minutes.*

1. 👉 *Create new project* → **N-Class classification**.
2. 👉 *Target* : **STM32L476RG** (ou NUCLEO-L476RG).
3. 👉 *Sensor* : **Generic**, avec **4 axes**. (32 points par axe : le Studio le déduit des fichiers.)
4. 👉 *Signals* : *Add signal > From file* pour chaque CSV de `tools\` (séparateur : virgule). **Gardez les
   noms** : `gauche`, `droite`, `haut`, `bas`, `pousser`.
5. 👉 *Benchmark* : lancez-le (10 à 20 minutes, profitez-en pour l'expérience 7).
6. 👉 *Validation* : importez les fichiers de `tools\test\` : chaque geste doit être reconnu.
7. 👉 *Deployment* : *Float ABI* **hard**, *FPU* **fpv4-sp-d16**, puis *Compile* : un fichier `.zip`.

✅ Le benchmark atteint **au moins 90 %** (*balanced accuracy*).

❓ **Comment lire la matrice de confusion ?**
<details><summary>Réponse</summary>

Une ligne par geste **réel**, une colonne par geste **reconnu**. La diagonale = les bonnes réponses. Un nombre
hors diagonale (ligne « pousser », colonne « bas ») = des « pousser » pris pour des « bas ». Remède :
collecter **plus d'exemples variés** de ces deux gestes, en les faisant bien distincts, puis relancer le
benchmark.
</details>

🧪 **Expérience 7 : la quantité et la variété des données** (dans le Studio, en relançant le benchmark)

| Données d'entraînement | Précision (*balanced accuracy*) |
|---|---|
| 2 gestes seulement (gauche, droite), 1 personne | |
| 5 gestes, 1 personne | |
| 5 gestes, toutes les personnes | |

<details><summary>Ce qu'il faut retenir</summary>

Deux classes très différentes sont faciles ; avec cinq, les confusions apparaissent. Plus de personnes
donnent souvent une précision **un peu plus basse au benchmark** mais une IA **bien plus fiable** avec
quelqu'un de nouveau : elle a appris le geste, pas votre façon de le faire.
</details>

---

## 7. La carte reconnaît les gestes

*Durée : 30 minutes. Fichiers : `Inc/NanoEdgeAI.h`, `Src/libneai.a`, réglage `APP_MODE`.*

1. 👉 Ouvrez le `.zip` du Studio ; copiez `NanoEdgeAI.h` vers `Inc\` et `libneai.a` vers `Src\` (remplacer).
   **Gardez une copie du `.zip`** ailleurs.
2. 👉 Passez en mode reconnaissance : *Project > Properties > C/C++ Build > Settings > MCU GCC Compiler >
   Preprocessor*, *Add* : `APP_MODE=1`. (Ou `APP_MODE APP_MODE_NANOEDGE` dans `app_config.h`.)
3. 👉 *Refresh*, *Project > Clean*, *Build*, *Run*. Ouvrez Tera Term.

✅ Vous lisez :
```
# Gabarit ToF : mode NANOEDGE
# Gestes reconnus : gauche droite haut bas pousser
```
puis, à chaque geste :
```
@GESTE,droite,93,nanoedge,trames=9
  >>> DROITE (93%)
```
et, tant que la main est au-dessus du capteur, des lignes `@MAIN,62,48,175,9` (sa position).

❓ **Dans `Src/decision.c`, qui écrit ces lignes, et quand ?**
<details><summary>Réponse</summary>

- `decision_on_result()` est appelée **une fois par geste**, avec la classe la plus probable et les
  probabilités. Elle écrit `@GESTE,…` (pour les programmes) et `>>> DROITE` (pour vous). Sous
  `DECISION_MIN_CONFIDENCE` (60 %), le geste est affiché `?` : l'IA n'est pas sûre.
- `decision_on_frame()` est appelée **à chaque trame** : elle écrit `@MAIN,x,y,distance,cases` tant que la
  main est vue, `@MAIN,-` quand elle part, et allume la LED.
- `decision_on_key()` : le bouton bleu B1 (ou la touche `h`) affiche combien de fois chaque geste a été vu.
</details>

⚠️ Aucune ligne `@GESTE` ? La carte est encore en collecte (message « mode COLLECTE ») : `APP_MODE=1`.
Un `git pull` qui touche `app_config.h` remet le mode à 0 : c'est pourquoi on le règle plutôt dans le
préprocesseur.

---

## 8. Piloter le PC

*Durée : 30 minutes.*

1. 👉 Depuis `mes_gestes\exemples\gestes\`, copiez `telecommande.py` et `simu_vol.py` vers
   `mes_gestes\tools\`. Fermez Tera Term, puis, toujours dans `mes_gestes` :
   ```
   python tools\telecommande.py
   ```
   (Sans carte, `python tools\telecommande.py --demo` montre ce qu'on doit obtenir.)
2. 👉 Port, *Connecter*. Le geste reconnu s'affiche en grand ; la grille montre la main en direct.
3. 👉 Si le point de la main ne suit pas votre main, cochez sous la grille *Inverser gauche / droite*,
   *Inverser haut / bas* ou *Échanger les axes* (cela ne change pas les gestes reconnus par l'IA).
4. 👉 Ouvrez un diaporama, choisissez le préréglage **Diaporama**, cochez **Télécommande active**, cliquez
   dans le diaporama : → diapo suivante, ← précédente.

✅ Le diaporama défile d'un geste de la main.

👉 Bonus : `python tools\simu_vol.py` : un simulateur de vol où la main sert de manche à balai, et
les gestes donnent les ordres (← → virage, ◉ largage).

---

## 9. Améliorer la reconnaissance

*Durée : 45 minutes.* Faites **20 gestes** (4 de chaque) et comptez dans `telecommande.py` : bonnes réponses,
erreurs, « ? ».

🧪 **Expérience 8 : `DECISION_MIN_CONFIDENCE`** (dans `app_config.h`, sans recollecter)

| Valeur | Bonnes réponses / 20 | Erreurs | « ? » |
|---|---|---|---|
| 0.40 | | | |
| 0.60 (départ) | | | |
| 0.85 | | | |

<details><summary>Ce qu'il faut retenir</summary>

Un seuil bas accepte plus de gestes, **dont des erreurs** ; un seuil haut refuse les gestes douteux (plus de
« ? ») mais **se trompe rarement**. Pour une télécommande, mieux vaut un « ? » qu'une diapo qui recule : on
préfère souvent un seuil assez haut.
</details>

🧪 **Expérience 9 : un nouvel utilisateur**. Quelqu'un qui n'a pas collecté fait les 20 gestes.

| Utilisateur | Bonnes réponses / 20 |
|---|---|
| a collecté | |
| n'a pas collecté | |

<details><summary>Ce qu'il faut retenir</summary>

Si la personne nouvelle est bien moins reconnue, l'IA a appris **vos** façons de faire : collectez avec plus de
personnes (étape 5), puis régénérez la librairie (étapes 6 et 7). C'est presque toujours **le levier le plus
efficace** : de meilleures données valent mieux qu'un meilleur réglage.
</details>

❓ **Le benchmark disait 95 %, mais la carte se trompe souvent. Pourquoi ?**
<details><summary>Réponse</summary>

Les conditions ont changé entre la collecte et l'essai : la carte a été déplacée ou tournée, la hauteur de la
main n'est pas la même, une autre personne fait les gestes, quelque chose est entré dans le champ (un
plafond plus bas, une lampe). Collectez **dans les conditions de la démonstration**.
</details>

---

## 10. Préparer la démonstration

- **Fixez la carte** (adhésif) dans la position de la collecte, et notez-la.
- Préparez **une phrase par étape** : ce que voit le capteur, les 4 grandeurs, le découpage et le
  rééchantillonnage, l'entraînement, vos mesures (expériences 7 à 9).
- Montrez une **mesure chiffrée** : « 18 gestes sur 20 reconnus, avec une personne qui n'a pas collecté ».
- Idées pour aller plus loin : de nouveaux gestes (cercle, au revoir), une classe « autre » pour les mouvements
  quelconques, la souris sans contact (voir [`idees_tof_nanoedge.md`](../idees_tof_nanoedge.md)).

---

## Si ça ne marche pas

| Ce que vous voyez | Cause et solution |
|---|---|
| `# ERREUR : init VL53L5CX` | carte du capteur mal enfoncée : la réenficher, puis RESET (bouton noir) |
| `# Aucune trame recue du capteur depuis 1 s !` | idem |
| `# En attente d'une cible` alors que la main est là | main trop haute (au-delà de `TOF_MAX_MM`), ou `SIGNAL_MIN_ZONES` trop grand |
| des signaux partent sans main | plafond ou objet à moins de 35 cm : baisser `TOF_MAX_MM` |
| `#error … (Inc/app_config.h) …` à la compilation | une valeur de `app_config.h` sort des limites du capteur : le message dit laquelle |
| `#error La librairie NanoEdge n'attend pas SIGNAL_LEN valeurs` | le projet du Studio n'est pas « Generic, 4 axes » (étape 6), ou la librairie n'a pas été copiée |
| `# ERREUR : init NanoEdge` | `libneai.a` et `NanoEdgeAI.h` ne viennent pas du même `.zip` : recopier les deux |
| Dans l'interface : `Ligne ignorée : 512 valeurs au lieu de 128` | la carte a encore l'ancien programme (gabarit de départ) : *Clean*, *Build*, *Run* |
| L'interface ou `telecommande.py` n'ouvre pas le port | fermer Tera Term (un seul programme à la fois) |
| Aucune ligne `@GESTE` | la carte est en mode collecte : `APP_MODE=1` (étape 7) |
| « Not able to get mcu target » au débogage | voir [`CUBEIDE_IMPORT.md`](../CUBEIDE_IMPORT.md) |
