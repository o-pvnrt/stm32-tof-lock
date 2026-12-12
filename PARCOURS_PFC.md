# Parcours d'une journée : construire « Pierre-Feuille-Ciseaux contre le STM32 » à partir du gabarit

À la fin de la journée, vous jouerez à **pierre-feuille-ciseaux contre la carte** : vous montrez votre main
au-dessus du capteur, une **IA que vous aurez entraînée vous-mêmes** reconnaît votre coup, et la carte, qui a
choisi le sien avant (et le prouve), compte les points. Elle apprend même vos habitudes pour mieux vous battre.

**Aucune connaissance préalable n'est supposée.** Suivez les étapes dans l'ordre, sans en sauter. Chaque
étape dit **quoi faire**, **ce que vous devez voir**, et propose des **expériences** : on change **un seul
réglage à la fois**, on observe, puis on revient à la valeur de départ. C'est ainsi qu'on comprend ce que
fait chaque réglage.

Les fichiers à recopier sont tout prêts dans [`exemples/pierre_feuille_ciseaux/`](exemples/pierre_feuille_ciseaux/) :
vous n'avez pas à taper de code, mais à **le lire et le comprendre**.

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
| 10 h 20 | [3. La main seule](#3-la-main-seule) | le relief de la main, sans le fond ni le bras |
| 11 h 10 | [4. Une main au même endroit, en continu](#4-une-main-au-même-endroit-en-continu) | recentrage et fenêtre glissante |
| 12 h 15 | *pause* | |
| 13 h 15 | [5. Collecter les exemples](#5-collecter-les-exemples) | 3 fichiers CSV : pierre, feuille, ciseaux |
| 14 h 15 | [6. Entraîner l'IA dans NanoEdge AI Studio](#6-entraîner-lia-dans-nanoedge-ai-studio) | une librairie à plus de 90 % |
| 15 h 00 | [7. Jouer contre la carte](#7-jouer-contre-la-carte) | une manche complète |
| 15 h 40 | [8. Régler la décision](#8-régler-la-décision) | des mesures pour choisir les réglages |
| 16 h 20 | [9. Un adversaire qui apprend et ne triche pas](#9-un-adversaire-qui-apprend-et-ne-triche-pas) | |
| 16 h 45 | [10. Préparer la démonstration](#10-préparer-la-démonstration) | |

---

## 0. Avant le jour J (à faire chez soi, 1 heure)

Les téléchargements sont longs : faites-les **avant**.

1. 👉 **STM32CubeIDE** (st.com, compte myST gratuit) : l'éditeur et le compilateur du programme de la carte.
2. 👉 **NanoEdge AI Studio** (stm32ai.st.com, formulaire, licence reçue par courriel) : il fabrique l'IA.
   Lancez-le une fois pour vérifier qu'il démarre.
3. 👉 **Python 3** (python.org, cocher « Add Python to PATH »), puis dans PowerShell :
   ```
   pip install pyserial
   ```
4. 👉 **Tera Term** : un terminal série, pour lire ce qu'écrit la carte et jouer.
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
3. 👉 Posez l'ensemble **à plat, capteur vers le plafond**, avec **rien au-dessus dans les 40 cm**.
4. 👉 Branchez le câble USB au PC.

### 1.2 Créer votre projet

1. 👉 Dans l'Explorateur de fichiers, copiez le dossier `ST_Phelma_Hackathon_etudiants\tof_template` et collez-le
   dans le même dossier `ST_Phelma_Hackathon_etudiants` sous le nom **`mon_pfc`**.
2. 👉 Dans CubeIDE : *File > Import > General > Existing Projects into Workspace* → *Browse* →
   `ST_Phelma_Hackathon_etudiants\mon_pfc\NUCLEO_L476RG_TOF_TEMPLATE` → *Finish*.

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
cette direction ». Une main tenue à 15 cm couvre une bonne partie de la grille : on en voit la **forme**.
</details>

❓ **Pourquoi 512 nombres par ligne ?**
<details><summary>Réponse</summary>

Une ligne est un **signal** : ce que l'IA recevra pour décider. Ici, 8 trames à la suite × 64 cases =
512 distances. C'est le réglage de départ du gabarit, le même que l'exemple de ST, et c'est **celui qu'on
gardera** pour pierre-feuille-ciseaux : on va seulement changer **ce que valent** ces 512 nombres.
</details>

---

## 2. Ce que voit le capteur

*Durée : 40 minutes. Fichier : `Inc/app_config.h`.*

### 2.1 Voir la grille

1. 👉 **Fermez Tera Term** (un seul programme à la fois sur le port), puis dans PowerShell :
   ```
   cd $HOME\Documents\ST_Phelma_Hackathon_etudiants\mon_pfc
   python tools\template_logger_gui.py
   ```
2. 👉 Choisissez le port, *Connecter*. Montrez une main **à plat** (feuille) au-dessus du capteur, puis un
   **poing** (pierre), puis **deux doigts** (ciseaux).
3. 👉 Cochez **Distances (D)** : la distance en cm s'affiche dans chaque case.

✅ La grille montre une tache sous votre main ; plus la main est proche, plus elle est claire.

❓ **Voyez-vous facilement la différence entre pierre, feuille et ciseaux ? Pourquoi est-ce difficile ?**
<details><summary>Réponse</summary>

Avec 8 × 8 cases, une main est un **petit relief flou**, pas une photo : on ne compte pas les doigts. Mais
la tache n'a pas la même **étendue** (feuille : large ; pierre : ronde et petite), ni le même **relief** (les
doigts tendus des ciseaux sont plus loin que les phalanges du poing). Ce sont des différences subtiles :
c'est exactement le genre de tâche qu'une IA apprend mieux qu'une règle écrite à la main.
</details>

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

🧪 **Expérience 1 : `TOF_MAX_MM`**. Montrez une feuille, l'avant-bras vertical.

| Valeur | Prédiction | Observation : jusqu'à quelle hauteur la main est-elle vue ? L'avant-bras, le plafond, votre tête apparaissent-ils ? |
|---|---|---|
| 150 | | |
| 200 | | |
| 400 (départ) | | |

<details><summary>Ce qu'il faut retenir</summary>

Tout ce qui est plus loin que `TOF_MAX_MM` devient du **fond** (case vide). Pour pierre-feuille-ciseaux, on
veut la main **seule**, tenue assez près (10 à 18 cm) pour qu'elle couvre beaucoup de cases : au-delà de
**200 mm**, c'est l'avant-bras ou le reste de la pièce. On prendra 200 mm à l'étape 3.
</details>

🧪 **Expérience 2 : `TOF_TARGET_CLOSEST`**. Tenez la main à 15 cm, sous un plafond assez bas ou une
étagère.

| Valeur | Observation : la tache de la main est-elle nette ? Des cases « sautent »-elles ? |
|---|---|
| 0 (départ) | |
| 1 | |

<details><summary>Ce qu'il faut retenir</summary>

Dans chaque case, le capteur peut voir **plusieurs objets** (le bout d'un doigt et, derrière, le plafond).
Avec `0`, il rend le plus « visible » ; avec `1`, **le plus proche**. Pour une main, on veut toujours la plus
proche : **1**.
</details>

---

## 3. La main seule

*Durée : 50 minutes. Fichiers : `Inc/app_config.h`, `Src/signal.c`, `tools/profil_collecte.json`.*

❓ **La même main, tenue à 8 cm puis à 13 cm, donne des distances très différentes. Faut-il que l'IA
apprenne toutes les hauteurs ?**
<details><summary>Réponse</summary>

Non : la **hauteur** de la main ne dit rien du coup joué ; ce qui compte est sa **forme**. L'idée : au lieu
de donner à l'IA la distance de chaque case, on lui donne **de combien chaque case est plus loin que le
point de la main le plus proche du capteur**. Ces écarts décrivent la forme de la main (des doigts plus loin
que les phalanges, par exemple), et ils ne changent pas quand on monte ou descend la main.

**Un exemple.** Prenons 5 cases voisines de la grille, qui traversent une main : les phalanges, deux doigts,
l'avant-bras, puis le fond de la pièce.

| | phalanges | doigt | doigt | avant-bras | fond |
|---|---|---|---|---|---|
| Distances mesurées, main à **8 cm** | 80 mm | 90 mm | 110 mm | 230 mm | rien |
| Distances mesurées, main à **13 cm** | 130 mm | 140 mm | 160 mm | 280 mm | rien |
| **Écart** au point le plus proche (le même dans les deux cas) | 0 | 10 | 30 | 150 | — |
| **Valeur** envoyée à l'IA (la même dans les deux cas) | **100** | **93** | **80** | **0** | **0** |

Les distances changent avec la hauteur, mais les écarts, et donc les valeurs, restent les mêmes.

**La règle, en trois étapes**, pour chaque trame :
1. trouver la case la plus proche du capteur : c'est le sommet de la main (80 mm, puis 130 mm, dans
   l'exemple) ;
2. pour chaque case, calculer son **écart** à ce sommet ;
3. transformer l'écart en valeur :
   - écart 0 (le sommet de la main) → **100** ;
   - écart de `PFC_DEPTH_WINDOW_MM` = 120 mm, le bord de la main → **20** ;
   - entre les deux, proportionnellement : valeur = 20 + 80 × (1 − écart / 120). Pour un écart de 30 mm :
     20 + 80 × (1 − 30 / 120) = 20 + 80 × 0,75 = **80** ;
   - écart de plus de 120 mm (l'avant-bras, le fond) ou case sans mesure → **0**.

**Pourquoi 20, et pas 0, pour le bord de la main ?** Pour que 0 veuille dire une seule chose : « ce n'est pas
la main ». De 20 à 100, c'est la main, plus ou moins loin derrière son sommet.

Une limite : il faut que la main entière reste dans la fenêtre de distance (`TOF_MAX_MM`, 20 cm à
l'étape 3.1). Tenue trop haut, ses parties les plus éloignées passent au-delà et disparaissent du signal.
</details>

### 3.1 Recopier les fichiers

Dans l'Explorateur, depuis `mon_pfc\exemples\pierre_feuille_ciseaux\` vers votre projet
`mon_pfc\NUCLEO_L476RG_TOF_TEMPLATE\` :

| Fichier d'exemple | À copier vers (remplacer) |
|---|---|
| `app_config.h` | `Inc\app_config.h` |
| `signal_v1.c` | `Src\signal.c` (renommer en `signal.c`) |
| `profil_collecte.json` | `mon_pfc\tools\profil_collecte.json` |

(Rien à changer dans `X-CUBE-TOF1/App/app_x-cube-tof1.c` : il reprend les valeurs de `app_config.h`.)

👉 Dans CubeIDE : clic droit sur le projet > *Refresh* (F5), puis *Project > Clean*, *Build*, *Run*.

❓ **Qu'est-ce qui a changé dans `app_config.h` ?** Comparez les deux versions.
<details><summary>Réponse</summary>

| Réglage | Avant | Après | Pourquoi |
|---|---|---|---|
| `TOF_TARGET_CLOSEST` | 0 | **1** | la main, pas le plafond (expérience 2) |
| `TOF_MAX_MM` | 400 | **200** | au-delà de 20 cm, c'est le bras ou le fond (expérience 1) |
| `SIGNAL_MIN_ZONES` | 3 | **5** | une main tenue près couvre au moins 5 cases |
| `SIGNAL_FRAMES`, `SIGNAL_AXES`, `SIGNAL_LEN` | 8, 1, 512 | **inchangés** | 8 trames de 64 cases |

Plus deux blocs : `PFC_…` (la main, étapes 3 et 4) et `GAME_…` (le jeu, étapes 7 à 9).
</details>

### 3.2 Lire `signal_v1.c`

Ouvrez `Src/signal.c` (votre copie de `signal_v1.c`). Repérez :
- `signal_zone_ok()` : une case est utilisable si la mesure est **fiable** (statut 5, 6 ou 9) et **dans la
  fenêtre** `TOF_MIN_MM`…`TOF_MAX_MM` ;
- `hand_image()` : cherche la distance la plus courte (`dmin`), puis code chaque case de 20 à 100 selon
  son écart à `dmin` ; renvoie le nombre de cases de la main ;
- `signal_push()` : appelée 15 fois par seconde ; dès que la main est là, empile 8 trames, puis déclare le
  signal prêt (`return 1`).

❓ **Calculez la valeur d'une case 6 cm derrière le point le plus proche.**
<details><summary>Réponse</summary>

`20 + 80 × (1 − 60 / 120) = 20 + 40 = 60`. Le point le plus proche (écart 0) donne 100, une case à 12 cm
(écart 120) donne 20.
</details>

✅ Dans l'interface : la grille montre la main en relief (le plus clair = le plus proche), sans l'avant-bras
ni le fond. En dessous, les **8 trames** d'un signal.

🧪 **Expérience 3 : `PFC_DEPTH_WINDOW_MM`**. Montrez des ciseaux, l'avant-bras un peu incliné.

| Valeur | Prédiction | Observation : voit-on encore les deux doigts ? L'avant-bras apparaît-il ? |
|---|---|---|
| 40 | | |
| 120 (départ) | | |
| 300 | | |

<details><summary>Ce qu'il faut retenir</summary>

Trop petit : seul le bout des doigts (ou les phalanges) est gardé, la forme disparaît. Trop grand :
l'avant-bras et le poignet entrent dans le signal, et ils se ressemblent pour les trois coups. **12 cm**
garde la main entière, pas le bras.
</details>

🧪 **Expérience 4 : la position de la main**. Montrez une feuille **au centre**, puis **5 cm plus à gauche**,
puis **5 cm plus loin de vous**.

| Position | Observation : où est la tache dans la grille ? Le signal se ressemble-t-il d'une position à l'autre ? |
|---|---|
| centre | |
| à gauche | |
| plus loin | |

<details><summary>Ce qu'il faut retenir</summary>

La même feuille donne des signaux **différents** selon l'endroit où elle est tenue : la tache se déplace dans
la grille, ou sort à moitié. L'IA devrait apprendre chaque coup **à toutes les positions**, avec beaucoup
plus d'exemples. C'est ce que corrige l'étape 4.
</details>

---

## 4. Une main au même endroit, en continu

*Durée : 1 heure. Fichier : `Src/signal.c`.*

❓ **Comment rendre le signal identique, que la main soit au centre ou un peu à côté ?**
<details><summary>Réponse</summary>

En la **recentrant** : on calcule le **centre** de la main (la moyenne des positions des cases, chaque case
comptant d'autant plus qu'elle est proche), puis on **décale** toute l'image pour amener ce centre au milieu
de la grille. On limite le décalage à `PFC_MAX_SHIFT` cases (2) : au-delà, la main est trop au bord, une
partie est hors du champ et on ne peut pas la reconstituer.
</details>

❓ **Pendant une manche, on veut une réponse vite et souvent. Faut-il attendre 8 nouvelles trames pour
chaque signal ?**
<details><summary>Réponse</summary>

Non : on utilise une **fenêtre glissante**. On garde toujours les 8 **dernières** trames ; à chaque
nouvelle trame, la plus ancienne sort, la nouvelle entre, et un nouveau signal est prêt. En reconnaissance,
on a ainsi **15 signaux par seconde** (donc 15 avis de l'IA par seconde). En collecte, on n'en envoie qu'**un
toutes les 3 trames** (`PFC_EVERY`) : écrire 512 nombres à 115200 bauds prend le temps de 2 à 3 trames.
</details>

### 4.1 La version finale du signal

👉 Copiez `exemples\pierre_feuille_ciseaux\signal.c` vers `Src\signal.c` (il remplace la version 1).
*Refresh*, *Build*, *Run*.

### 4.2 Comprendre `signal.c`, fonction par fonction

Ouvrez `Src/signal.c` dans CubeIDE. Trois fonctions changent par rapport à la version 1.

**① `hand_image()`** fait exactement la même chose que dans la version 1 (le relief de la main, de 20 à 100,
0 ailleurs), puis, s'il y a bien une main (au moins `SIGNAL_MIN_ZONES` cases), appelle `recenter()`.

**② `recenter()` : déplacer la main vers le milieu de la grille.** Elle travaille en quatre temps.

1. **Le centre de la main.** C'est une moyenne des numéros de colonne (et de ligne) des cases, chaque case
   comptant **autant que sa valeur** : une case à 100 (tout près) pèse 5 fois plus qu'une case à 20 (le bord
   de la main). C'est le rôle de `sum`, `sx` et `sy` :
   ```
   centre en x = (somme de valeur × colonne) / (somme des valeurs) = sx / sum
   ```
2. **Le décalage à faire.** Le milieu de la grille est à 3,5 (entre les colonnes 3 et 4). Le décalage vaut
   `3,5 − centre`, arrondi au nombre entier le plus proche (`dx`, `dy`).
3. **La limite.** Le décalage est limité à `PFC_MAX_SHIFT` (2) cases dans chaque direction : une main trop
   au bord est en partie hors du champ, et la ramener au milieu donnerait une main « coupée ».
4. **Le déplacement.** Chaque case passe de la colonne `x` à `x + dx` (et de la ligne `y` à `y + dy`) dans un
   tableau provisoire `tmp`, recopié ensuite dans l'image. Les cases qui sortiraient de la grille sont
   perdues, celles qui se libèrent valent 0.

Exemple sur une ligne de la grille : une main à gauche, colonnes 1, 2, 3, de valeurs 100, 60, 20.
- Centre : (1 × 100 + 2 × 60 + 3 × 20) / (100 + 60 + 20) = 280 / 180 ≈ 1,56.
- Décalage : 3,5 − 1,56 = 1,94, arrondi à **2**.
- Résultat :
  ```
  avant :    0 100  60  20   0   0   0   0
  après :    0   0   0 100  60  20   0   0
  ```
La même main un peu moins à gauche (colonnes 2, 3, 4) : centre ≈ 2,56, décalage 0,94 arrondi à **1**, elle
arrive **au même endroit** (colonnes 3, 4, 5). C'est tout l'intérêt du recentrage : l'IA voit la même image.

La même main tout à gauche (colonnes 0, 1, 2) : centre ≈ 0,56, décalage 2,94 arrondi à 3, mais **limité à 2** :
elle arrive en colonnes 2, 3, 4, pas tout à fait au milieu. C'est le prix de la limite `PFC_MAX_SHIFT`.

**③ `signal_push()` : la fenêtre glissante.** Les 8 dernières trames de la main sont rangées dans un
**tampon circulaire**, `frames[8][64]` : 8 cases de 64 valeurs, que l'on remplit en tournant.

| Variable | Rôle |
|---|---|
| `head` | la case où ranger la prochaine trame ; après la case 7, on revient à 0 (`% SIGNAL_FRAMES`), en écrasant la trame la plus ancienne |
| `count` | combien de trames de la main sont rangées (au plus 8) ; remis à 0 quand la main disparaît |
| `since` | combien de trames depuis le dernier signal envoyé |
| `EVERY` | un signal toutes les `EVERY` trames : 1 en reconnaissance, `PFC_EVERY` = 3 en collecte |

À chaque trame : si pas de main, `count = 0` et on attend. Sinon, la trame est rangée dans `frames[head]`,
`head` avance, `count` augmente. Dès que `count` vaut 8 **et** que `since` atteint `EVERY`, le signal part : les
8 trames, de la plus ancienne à la plus récente. Quand le tampon est plein, la plus ancienne est justement dans
la case `head`, la prochaine à écraser : on lit donc `frames[head]`, `frames[head + 1]`… en tournant.

Exemple en collecte (`EVERY` = 3) : la main arrive à la trame 1.

| Trame | 1 à 7 | 8 | 9, 10 | 11 | 12, 13 | 14 |
|---|---|---|---|---|---|---|
| Signal envoyé | non : moins de 8 trames | trames **1 à 8** | non | trames **4 à 11** | non | trames **7 à 14** |

En reconnaissance (`EVERY` = 1), un signal part à chaque trame : 1 à 8, puis 2 à 9, puis 3 à 10…

❓ **La main tient 2 secondes, puis disparaît une trame, puis revient. Que se passe-t-il ?**
<details><summary>Réponse</summary>

À la trame sans main, `count` repasse à 0 : il faut de nouveau **8 trames** de la main (environ 0,5 s) avant
le prochain signal. On ne mélange jamais dans un même signal des trames d'avant et d'après la disparition.
</details>

✅ Dans l'interface : la tache reste **au centre de la grille**, même si vous décalez la main de quelques cm.
✅ En bas de l'interface : **environ 5 signaux par seconde** tant que la main est là, aucun sans main.

🧪 **Expérience 5 : `PFC_RECENTER` et `PFC_MAX_SHIFT`**. Refaites l'expérience 4 (centre, à gauche, plus
loin).

| Réglage | Observation : la tache reste-t-elle au centre ? Quand la main est très au bord ? |
|---|---|
| `PFC_RECENTER 0` | |
| `PFC_RECENTER 1`, `PFC_MAX_SHIFT 2` (départ) | |
| `PFC_RECENTER 1`, `PFC_MAX_SHIFT 4` | |

<details><summary>Ce qu'il faut retenir</summary>

Sans recentrage, on revient à l'expérience 4. Avec un décalage maximal trop grand, une main très au bord est
ramenée au centre **mais amputée** de la partie hors champ : un signal trompeur. 2 cases est un compromis ;
mieux vaut **apprendre au joueur** à tenir la main au-dessus du capteur.
</details>

🧪 **Expérience 6 : `SIGNAL_MIN_ZONES`** (cases nécessaires pour dire « une main est là »)

| Valeur | Observation : des signaux partent-ils sans main (un doigt qui passe) ? Une main tenue haut est-elle encore vue ? |
|---|---|
| 1 | |
| 5 (départ) | |
| 20 | |

### 4.3 Vérifier sur PC (facultatif, 5 minutes)

Dans le dépôt, `cd tof_template\tests` puis `make exemples` (WSL ou MSYS2, voir le README racine) : le `signal.c` des exemples est essayé sur 240 mains simulées.

✅ `ok : parcours PFC : … signaux en collecte, … en jeu`.

---

## 5. Collecter les exemples

*Durée : 1 heure. Fichiers : aucun (firmware en mode collecte, `APP_MODE 0`).*

L'IA apprend à partir d'**exemples étiquetés** : pour chaque coup, beaucoup de signaux de ce coup.

**Le projet a trois classes**, une par coup. Elles sont déjà dans le profil de collecte que vous avez copié à
l'étape 3.1 (`tools\profil_collecte.json`) :

| Touche | Classe | Comment faire le coup, la main au-dessus du capteur, à 10–18 cm |
|---|---|---|
| **1** | `pierre` | le **poing fermé**, pouce replié sur les doigts |
| **2** | `feuille` | la **main à plat**, doigts tendus et serrés, paume vers le capteur |
| **3** | `ciseaux` | l'**index et le majeur tendus et bien écartés**, les autres doigts repliés |

⚠️ **Gardez ces noms tels quels** (minuscules, sans accent) : ils deviennent les noms des fichiers CSV, puis
des classes dans NanoEdge AI Studio, et le programme du jeu (`decision.c`, étape 7) cherche les classes
`pierre`, `feuille` et `ciseaux` par leur nom.

Il n'y a **pas de classe « rien » ni « autre »** : sans main au-dessus du capteur, la carte n'envoie aucun
signal (voir la question à la fin de cette étape).

📄 **D'où viennent les noms des classes ?** De la ligne `"classes"` du **profil de collecte**,
`tools\profil_collecte.json`, que vous avez copié depuis l'exemple : l'outil de collecte le lit au démarrage.

```json
"classes": ["pierre", "feuille", "ciseaux"],
```

- **L'ordre donne les touches** : **1** `pierre`, **2** `feuille`, **3** `ciseaux`.
- **Chaque nom devient un fichier** (`pierre.csv`…), puis une classe dans NanoEdge AI Studio.
- Pour vérifier, ouvrez le fichier avec un éditeur de texte (Bloc-notes, VS Code). C'est ici que, pour votre
  propre projet, vous écrirez vos classes : le profil du gabarit de départ contient `classe1`, `classe2`,
  `classe3`, à renommer. Gardez des noms simples : minuscules, sans accent ni espace.

1. 👉 `python tools\template_logger_gui.py`, *Connecter*.
2. 👉 Choisissez la classe avec la touche **1** (`pierre`), puis **Espace** : un compte à rebours de 3 s,
   prenez la pose. La passe enregistre **300 signaux** en une minute environ (5 par seconde).
3. 👉 **Pendant la passe, bougez** : la hauteur (10 à 18 cm), la position, la rotation, l'inclinaison de la
   main, **sans jamais changer de coup**. Si la main sort du champ, la passe se met en pause.
4. 👉 Une passe ratée (mauvais coup, main souvent sortie) : **Annuler la dernière passe**.
5. 👉 Recommencez pour **2** feuille et **3** ciseaux.
6. 👉 Changez de personne et de main (gauche, droite) : **2 ou 3 passes par coup** au total.
7. 👉 Gardez à part une passe pour le test final : relancez avec
   `python tools\template_logger_gui.py --out test` et faites une passe courte (*Signaux par passe* : 100)
   de chaque coup, **avec une personne qui n'a pas encore collecté**.

✅ Dans `mon_pfc\tools\` : `pierre.csv`, `feuille.csv`, `ciseaux.csv`, avec **600 à 900 lignes** chacun, et
des nombres proches pour les trois. Dans `tools\test\` : les mêmes, 100 lignes chacun.

❓ **Faut-il faire les coups toujours de la même façon, pour que l'IA les reconnaisse bien ?**
<details><summary>Réponse</summary>

**Non, au contraire.** Variez tout ce qui **ne doit pas compter** : la hauteur, la position, la rotation,
la main, la personne, la façon de tenir les doigts. Gardez seulement ce qui **définit** le coup. L'IA apprend
ce qui est commun à tous vos exemples : s'ils sont tous identiques, elle ne reconnaîtra que ce coup-là, fait
exactement ainsi, par vous.
</details>

❓ **Il n'y a pas de classe « rien ». Que se passe-t-il quand aucune main n'est là ?**
<details><summary>Réponse</summary>

La carte **n'envoie rien** : sans au moins `SIGNAL_MIN_ZONES` cases, `signal_push()` ne produit pas de
signal. La présence de la main est détectée **sans IA**, par une règle simple ; l'IA n'a qu'à choisir entre
trois coups.
</details>

---

## 6. Entraîner l'IA dans NanoEdge AI Studio

*Durée : 45 minutes.*

1. 👉 *Create new project* → **N-Class classification**.
2. 👉 *Target* : **STM32L476RG** (ou NUCLEO-L476RG).
3. 👉 *Sensor* : **Generic**, avec **1 axe**. (512 points par signal : le Studio le déduit des fichiers.)
4. 👉 *Signals* : *Add signal > From file* pour chaque CSV de `tools\` (séparateur : virgule). **Gardez les
   noms** : `pierre`, `feuille`, `ciseaux` (le programme du jeu cherche les classes par ces noms).
5. 👉 *Benchmark* : lancez-le (10 à 20 minutes, profitez-en pour l'expérience 7).
6. 👉 *Validation* : importez les fichiers de `tools\test\` : chaque coup doit être reconnu.
7. 👉 *Deployment* : *Float ABI* **hard**, *FPU* **fpv4-sp-d16**, puis *Compile* : un fichier `.zip`.

✅ Le benchmark atteint **au moins 90 %** (*balanced accuracy*), et la validation sur `test\` en reste
proche.

❓ **Comment lire la matrice de confusion ?**
<details><summary>Réponse</summary>

Une ligne par coup **réel**, une colonne par coup **reconnu**. La diagonale = les bonnes réponses. Un nombre
hors diagonale (ligne « ciseaux », colonne « feuille ») = des ciseaux pris pour une feuille. Remède :
collecter **plus d'exemples variés** de ces deux coups, en les faisant bien distincts (doigts bien écartés
pour les ciseaux, main bien à plat pour la feuille), puis relancer le benchmark.
</details>

🧪 **Expérience 7 : la quantité et la variété des données** (dans le Studio, en relançant le benchmark)

| Données d'entraînement | Benchmark | Validation sur `test\` (une personne nouvelle) |
|---|---|---|
| 1 passe par coup, 1 personne | | |
| toutes les passes | | |

<details><summary>Ce qu'il faut retenir</summary>

Avec une seule personne, le benchmark est souvent **excellent** (les signaux se ressemblent tous) mais la
validation avec une personne nouvelle **chute** : l'IA a appris *votre* main. Avec plusieurs personnes, le
benchmark baisse un peu mais la validation tient : elle a appris *le coup*. Seule la validation sur des
données **jamais vues** dit ce qui se passera en jeu.
</details>

---

## 7. Jouer contre la carte

*Durée : 40 minutes. Fichiers : `Inc/NanoEdgeAI.h`, `Src/libneai.a`, `Src/decision.c`, `Inc/rps_game.h`,
`Src/rps_game.c`, réglage `APP_MODE`.*

1. 👉 Ouvrez le `.zip` du Studio ; copiez `NanoEdgeAI.h` vers `Inc\` et `libneai.a` vers `Src\` (remplacer).
   **Gardez une copie du `.zip`** ailleurs.
2. 👉 Depuis `exemples\pierre_feuille_ciseaux\` : `decision.c` vers `Src\` (remplacer), `rps_game.c` vers
   `Src\`, `rps_game.h` vers `Inc\`.
3. 👉 Passez en mode reconnaissance : *Project > Properties > C/C++ Build > Settings > MCU GCC Compiler >
   Preprocessor*, *Add* : `APP_MODE=1`. (Ou `APP_MODE APP_MODE_NANOEDGE` dans `app_config.h`.)
4. 👉 *Refresh*, *Project > Clean*, *Build*, *Run*. Ouvrez Tera Term.

✅ Vous lisez le menu :
```
=====================================
  PIERRE - FEUILLE - CISEAUX vs STM32
=====================================
  [B1] ou [espace] : jouer une manche
  [m] strategie    : ADAPTATIVE (j'apprends tes habitudes)
  ...
```

### 7.1 Voir ce que voit l'IA

👉 Tapez **`d`** dans Tera Term, puis montrez chaque coup :
```
  [direct] PIERRE 87%  (pierre 87% feuille 9% ciseaux 4%)  (14 zones)
```
C'est le coup que l'IA reconnaît, sa probabilité, puis la probabilité de chaque classe. Tapez `d` à nouveau
pour arrêter.

✅ Chaque coup est reconnu, en général à plus de 60 %.

### 7.2 Une manche

👉 Bouton **bleu B1** (ou Espace) : *« Pierre… Feuille… Ciseaux… CHIFOUMI ! »* (la LED clignote) ; au
« CHIFOUMI », montrez votre coup.

✅ La carte affiche le duel, le gagnant, le score :
```
     TOI            STM32
   FEUILLE          PIERRE
  >>> TU GAGNES ! FEUILLE bat PIERRE
  Score >> Toi 1 - 0 STM32   (egalites : 0)
```

❓ **Dans `Src/decision.c`, comment la carte décide-t-elle de votre coup ? Une seule réponse de l'IA
suffit-elle ?**
<details><summary>Réponse</summary>

Non : l'IA répond **15 fois par seconde** (une fois par signal). `decision_on_result()` compte un **vote**
pour le coup reconnu, **seulement** si sa probabilité atteint `DECISION_MIN_CONFIDENCE` (60 %). Dès qu'un coup
a `GAME_VOTES_NEEDED` (5) votes, il est retenu. Si `GAME_CAPTURE_MS` (2,5 s) passent sans cela, la manche est
annulée (« Je n'ai pas bien vu ta main »), sauf si un coup a au moins 2 votes. Plusieurs avis valent mieux
qu'un : une erreur isolée de l'IA, pendant que la main se met en place, ne décide pas de la manche.
</details>

❓ **Qui fait quoi dans `decision.c` ?**
<details><summary>Réponse</summary>

| Fonction | Appelée | Rôle |
|---|---|---|
| `decision_init()` | au démarrage | relie chaque classe NanoEdge à un coup par son **nom**, affiche le menu |
| `decision_on_key()` | touche ou bouton B1 | lance une manche, change de stratégie, remet le score à zéro… |
| `decision_loop()` | sans arrêt | le compte à rebours, la fin de la fenêtre de capture |
| `decision_on_result()` | à chaque réponse de l'IA | l'affichage en direct `d`, les votes |
| `decision_on_frame()` | à chaque trame | mélange le bruit des mesures au tirage au sort de la carte |

L'arbitrage, l'adversaire et les votes sont dans `rps_game.c`, du C pur testé sur PC.
</details>

⚠️ Pas de menu mais « mode COLLECTE » ? La carte est encore en collecte : `APP_MODE=1`. Un `git pull` qui
touche `app_config.h` remet le mode à 0 : c'est pourquoi on le règle plutôt dans le préprocesseur.

---

## 8. Régler la décision

*Durée : 40 minutes.* Ces réglages agissent **après** l'IA : on les change dans `app_config.h`, *Build*,
*Run*, **sans recollecter**. Pour chacun, jouez **10 manches** en notant : bon coup reconnu, mauvais coup,
manche annulée, et l'impression de rapidité.

🧪 **Expérience 8 : `DECISION_MIN_CONFIDENCE`**

| Valeur | Bons / 10 | Mauvais | Annulées |
|---|---|---|---|
| 0.40 | | | |
| 0.60 (départ) | | | |
| 0.85 | | | |

<details><summary>Ce qu'il faut retenir</summary>

Un seuil bas fait voter les réponses hésitantes, **dont des erreurs** ; un seuil haut ne garde que les
réponses sûres, mais si l'IA est souvent à 70 %, **plus aucun vote ne compte** et les manches sont annulées.
Le bon seuil dépend de la qualité de votre IA : regardez les pourcentages de l'affichage `d`.
</details>

🧪 **Expérience 9 : `GAME_VOTES_NEEDED`**

| Valeur | Bons / 10 | Mauvais | Rapidité de la réponse |
|---|---|---|---|
| 1 | | | |
| 5 (départ) | | | |
| 15 | | | |

<details><summary>Ce qu'il faut retenir</summary>

Avec 1 vote, la carte répond tout de suite, mais **la première réponse** compte, souvent pendant que la main
arrive et n'a pas encore sa forme : des erreurs. Avec 15 votes, il faut tenir la main une seconde entière
sans hésitation. 5 votes, soit un tiers de seconde de réponses concordantes, est un bon compromis.
</details>

🧪 **Expérience 10 : `GAME_CAPTURE_MS`**. Faites jouer quelqu'un qui montre son coup **lentement**.

| Valeur | Manches annulées / 10 |
|---|---|
| 1000 | |
| 2500 (départ) | |

---

## 9. Un adversaire qui apprend et ne triche pas

*Durée : 25 minutes.*

🧪 **Expérience 11 : la stratégie de la carte**. Jouez **20 manches** en suivant une habitude (par exemple :
toujours pierre après feuille, ou toujours le même coup). Notez le score. Tapez **`r`** (score à zéro),
**`m`** (stratégie *ALEATOIRE*), puis rejouez 20 manches avec la même habitude.

| Stratégie | Score Toi – STM32 | « … bien vu ! » sur 20 |
|---|---|---|
| ADAPTATIVE (départ) | | |
| ALEATOIRE | | |

❓ **Comment la carte apprend-elle vos habitudes ?** (lisez `rps_stm32_choose()` dans `rps_game.c`)
<details><summary>Réponse</summary>

Elle tient un tableau `markov[coup précédent][coup suivant]` : après chaque manche, elle ajoute 1 dans la
case « vous avez joué *ceci* après *cela* ». Pour choisir, elle regarde votre dernier coup, prédit le coup
que vous jouez **le plus souvent ensuite**, et joue celui qui le bat. `GAME_EXPLORATION_PCT` (20 %) des
coups restent au hasard, pour ne pas devenir elle-même prévisible. Contre un joueur vraiment au hasard, aucune
stratégie ne peut gagner plus d'une manche sur trois en moyenne.
</details>

❓ **La carte choisit son coup avant de voir votre main. Comment peut-on en être sûr ?**
<details><summary>Réponse</summary>

Au début de la manche, elle affiche une **empreinte** : un nombre calculé à partir de son coup et d'un
**secret** tiré au hasard (`rps_commit()`). À la fin, elle révèle son coup et le secret : vous pouvez
recalculer l'empreinte et vérifier qu'elle est la même. Si la carte avait changé de coup après avoir vu le
vôtre, l'empreinte ne correspondrait plus ; et le secret empêche de deviner son coup à partir de l'empreinte.
C'est le principe d'un **engagement**, utilisé en cryptographie (enchères, votes, jeux en ligne).
</details>

---

## 10. Préparer la démonstration

- **Fixez la carte** (adhésif) dans la position de la collecte, et notez la hauteur conseillée (10–18 cm).
- Préparez **une phrase par étape** : ce que voit le capteur, la main seule en relief, le recentrage, la
  fenêtre glissante, l'entraînement, les votes, l'adversaire qui apprend.
- Montrez une **mesure chiffrée** : « 9 manches sur 10 bien reconnues, avec une personne qui n'a pas
  collecté » ; et l'affichage `d` pour montrer ce que voit l'IA.
- Idées pour aller plus loin : une 4ᵉ classe (« lézard », « Spock »), un affichage sur le PC
  (voir [`idees_tof_nanoedge.md`](../idees_tof_nanoedge.md)).

---

## Si ça ne marche pas

| Ce que vous voyez | Cause et solution |
|---|---|
| `# ERREUR : init VL53L5CX` | carte du capteur mal enfoncée : la réenficher, puis RESET (bouton noir) |
| `# Aucune trame recue du capteur depuis 1 s !` | idem |
| `# En attente d'une cible` alors que la main est là | main trop haute (au-delà de `TOF_MAX_MM`, 20 cm), ou vue sur moins de `SIGNAL_MIN_ZONES` cases : la rapprocher |
| des signaux partent sans main | plafond ou objet à moins de 20 cm : baisser `TOF_MAX_MM` |
| `#error … (Inc/app_config.h) …` à la compilation | une valeur de `app_config.h` sort des limites du capteur : le message dit laquelle |
| `#error La librairie NanoEdge n'attend pas SIGNAL_LEN valeurs` | le projet du Studio n'est pas « Generic, 1 axe » avec 512 valeurs (étape 6), ou la librairie n'a pas été copiée |
| `# ERREUR : init NanoEdge` | `libneai.a` et `NanoEdgeAI.h` ne viennent pas du même `.zip` : recopier les deux |
| `# ERREUR : la librairie doit avoir les classes pierre, feuille et ciseaux` | les CSV ont été renommés dans le Studio : refaire le projet avec les noms `pierre`, `feuille`, `ciseaux` |
| `rps_game.h: No such file` à la compilation | `rps_game.h` n'est pas dans `Inc\` ou `rps_game.c` pas dans `Src\` (étape 7) ; puis *Refresh* |
| « Je n'ai pas bien vu ta main » à chaque manche | regardez l'affichage `d` : probabilités trop basses → baisser `DECISION_MIN_CONFIDENCE` ou mieux collecter ; « 0 zones » → main trop haute |
| L'IA hésite entre deux coups (`d` : 50 % / 45 %) | plus d'exemples variés de ces deux coups (étape 5), puis régénérer la librairie (étapes 6 et 7) |
| L'interface ou Tera Term n'ouvre pas le port | fermer l'autre programme (un seul à la fois sur le port) |
| « Not able to get mcu target » au débogage | voir [`CUBEIDE_IMPORT.md`](../CUBEIDE_IMPORT.md) |
