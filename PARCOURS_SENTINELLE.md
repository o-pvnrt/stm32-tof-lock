# Parcours d'une journée : construire « la Sentinelle » à partir du gabarit

À la fin de la journée, votre carte **surveillera seule une scène** (un bureau, une étagère, une porte) et
lèvera une **alarme** dès que quelque chose n'est pas normal : quelqu'un qui passe, un objet ajouté, retiré
ou déplacé. Une **IA que vous aurez entraînée vous-mêmes** dit *s'il y a* une anomalie ; une carte 8 × 8,
calculée sans IA, montre *où* la scène a changé.

**Aucune connaissance préalable n'est supposée.** Suivez les étapes dans l'ordre, sans en sauter. Chaque
étape dit **quoi faire**, **ce que vous devez voir**, et propose des **expériences** : on change **un seul
réglage à la fois**, on observe, puis on revient à la valeur de départ. C'est ainsi qu'on comprend ce que
fait chaque réglage.

Les fichiers à recopier sont tout prêts dans [`exemples/sentinelle/`](exemples/sentinelle/) : vous n'avez
pas à taper de code, mais à **le lire et le comprendre**.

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
| 9 h 40 | [2. Ce que voit le capteur](#2-ce-que-voit-le-capteur) | vous savez ce que le capteur peut voir |
| 10 h 20 | [3. Toute la scène](#3-toute-la-scène) | la scène entière, à 0,5–1,5 m |
| 11 h 00 | [4. Surveiller en continu](#4-surveiller-en-continu) | 2 signaux par seconde, même quand rien ne bouge |
| 12 h 15 | *pause* | |
| 13 h 15 | [5. Collecter les exemples](#5-collecter-les-exemples) | 2 fichiers CSV : normal, anomalie |
| 14 h 15 | [6. Entraîner l'IA dans NanoEdge AI Studio](#6-entraîner-lia-dans-nanoedge-ai-studio) | une librairie à plus de 90 % |
| 15 h 00 | [7. La carte surveille](#7-la-carte-surveille) | une alarme expliquée |
| 15 h 40 | [8. Régler l'alarme](#8-régler-lalarme) | des mesures pour choisir les réglages |
| 16 h 15 | [9. Les limites de la Sentinelle](#9-les-limites-de-la-sentinelle) | ce qu'elle voit et ne voit pas |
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
4. 👉 **Tera Term** : un terminal série, pour lire ce qu'écrit la carte.
5. 👉 Récupérer le dépôt **sur le disque Windows**, par exemple dans `Documents` :
   ```
   cd $HOME\Documents
   git clone https://github.com/jonathanmisuel/ST_Phelma_Hackathon_etudiants.git
   ```
6. 👉 Prévoir **la scène** : un coin de table avec 3 ou 4 objets (une boîte, une bouteille, un livre
   debout), et de l'adhésif ou une pile de livres pour fixer la carte.

✅ `python --version` répond, CubeIDE et NanoEdge AI Studio s'ouvrent.

---

## 1. Matériel et premier flash

*Durée : 40 minutes. Fichiers : aucun à modifier.*

### 1.1 Monter et installer les cartes

1. ⚠️ Sortez les cartes de leur blister **avec précaution** : les broches, sous les cartes, sont pointues.
   Tenez-les par les bords.
2. 👉 Enfichez la carte **X-NUCLEO-53L5A1** (le capteur) sur la **NUCLEO-L476RG** : les connecteurs noirs
   s'emboîtent d'une seule façon.
3. 👉 Installez la carte **debout, capteur tourné vers la scène**, à **0,5 à 1,5 m** des objets, calée contre
   une pile de livres. Ne la fixez pas encore définitivement : vous la fixerez à l'étape 5.
4. 👉 Branchez le câble USB au PC.

### 1.2 Créer votre projet

1. 👉 Dans l'Explorateur de fichiers, copiez le dossier `ST_Phelma_Hackathon_etudiants\tof_template` et collez-le
   dans le même dossier `ST_Phelma_Hackathon_etudiants` sous le nom **`ma_sentinelle`**.
2. 👉 Dans CubeIDE : *File > Import > General > Existing Projects into Workspace* → *Browse* →
   `ST_Phelma_Hackathon_etudiants\ma_sentinelle\NUCLEO_L476RG_TOF_TEMPLATE` → *Finish*.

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
✅ Main à 20 cm devant le capteur : des lignes de 512 nombres défilent.

❓ **Que signifie « 15 trames/s » ?**
<details><summary>Réponse</summary>

Le capteur prend **15 « photos » de distances par seconde**. Chaque photo (une **trame**) contient
**64 distances**, une par case d'une grille 8 × 8 : le capteur voit un cône d'environ 45°, découpé en 64
petits secteurs. Ce n'est pas une image : seulement « à quelle distance est l'objet le plus visible dans
cette direction ». **Aucune photo n'est prise** : c'est un argument fort pour une surveillance qui respecte
la vie privée.
</details>

---

## 2. Ce que voit le capteur

*Durée : 40 minutes. Fichiers : aucun.*

1. 👉 **Fermez Tera Term** (un seul programme à la fois sur le port), puis dans PowerShell :
   ```
   cd $HOME\Documents\ST_Phelma_Hackathon_etudiants\ma_sentinelle
   python tools\template_logger_gui.py
   ```
2. 👉 Choisissez le port, *Connecter*. Mettez votre main devant le capteur.
3. 👉 Cochez **Distances (D)** : la distance en cm s'affiche dans chaque case.

✅ La grille montre une tache sous votre main.

❓ **Le capteur est réglé pour ignorer tout ce qui est au-delà de 40 cm (`TOF_MAX_MM 400`). Qu'est-ce que
cela change pour surveiller votre scène ?**
<details><summary>Réponse</summary>

Avec 40 cm, la scène (à 0,5–1,5 m) est **invisible** : seule une main toute proche déclenche un signal. Le
gabarit est réglé pour une main au-dessus du capteur ; pour une sentinelle, il faut voir **toute la scène**,
jusqu'au mur du fond. C'est l'étape 3.
</details>

🧪 **Expérience 1 : ce que le capteur distingue**. Main à plat, à 20 cm, puis à 40 cm ; puis un stylo,
puis une boîte, à 20 cm.

| Objet, distance | Prédiction : combien de cases ? | Observation |
|---|---|---|
| main, 20 cm | | |
| main, 40 cm | | |
| stylo, 20 cm | | |
| boîte, 20 cm | | |

<details><summary>Ce qu'il faut retenir</summary>

Chaque case couvre un angle d'environ 5,6° : à 1 m, une case voit un carré d'à peu près **10 cm** de côté,
à 2 m environ 20 cm. Un objet plus petit qu'une case ne fait que **modifier un peu** la distance moyenne de
cette case, et un objet fin (stylo) peut ne pas être vu du tout. Retenez-le pour choisir les objets de votre
scène.
</details>

---

## 3. Toute la scène

*Durée : 40 minutes. Fichiers : `Inc/app_config.h`, `tools/profil_collecte.json`.*

### 3.1 Recopier les fichiers

Dans l'Explorateur, depuis `ma_sentinelle\exemples\sentinelle\` vers votre projet
`ma_sentinelle\NUCLEO_L476RG_TOF_TEMPLATE\` :

| Fichier d'exemple | À copier vers (remplacer) |
|---|---|
| `app_config.h` | `Inc\app_config.h` |
| `profil_collecte.json` | `ma_sentinelle\tools\profil_collecte.json` |

On garde pour l'instant le `signal.c` du gabarit.

💡 Rien à changer dans `X-CUBE-TOF1/App/app_x-cube-tof1.c` : il reprend les valeurs de `app_config.h`., dont `TOF_MAX_MM` (sous le nom `MAX_THRESHOLD`).

👉 Dans CubeIDE : clic droit sur le projet > *Refresh* (F5), puis *Project > Clean*, *Build*, *Run*.

❓ **Qu'est-ce qui a changé dans `app_config.h` ?** Comparez les deux versions.
<details><summary>Réponse</summary>

| Réglage | Avant | Après | Pourquoi |
|---|---|---|---|
| `TOF_MAX_MM` | 400 | **2000** | toute la scène ; au-delà de 2 m, tout est « loin » (voir plus bas « Jusqu'à quelle distance… ») |
| `TOF_TARGET_CLOSEST` | 0 | **0** (inchangé) | on garde la cible « la plus forte », le réglage du capteur pour une scène |
| `SIGNAL_FRAMES`, `SIGNAL_AXES`, `SIGNAL_LEN` | 8, 1, 512 | **inchangés** | 8 trames de 64 cases |

Plus un bloc `SENT_…` pour la surveillance (étapes 7 et 8).
</details>

### 3.2 Voir la scène

👉 `python tools\template_logger_gui.py`, *Connecter*.

✅ La grille montre **toute la scène** : proche = clair, loin = sombre. Les objets se distinguent du mur.
✅ Des signaux arrivent en continu, sans que vous ayez à faire quoi que ce soit.

👉 Scène normale, personne devant : appuyez sur **R** (*Mémoriser la référence*), puis cochez **Écarts (E)**.
Déplacez un objet, passez la main devant.

✅ Les cases qui ont changé apparaissent : `+` rouge (quelque chose est apparu ou s'est rapproché), `−` bleu
(quelque chose a disparu ou s'est éloigné).

🧪 **Expérience 2 : `TOF_MAX_MM`**. Avec la vue Écarts, retirez un objet posé **devant
le mur du fond**.

| Valeur | Prédiction | Observation : voit-on le mur ? Le retrait de l'objet apparaît-il dans les Écarts ? |
|---|---|---|
| 1000 | | |
| 2000 (départ) | | |
| 3000 | | |

<details><summary>Ce qu'il faut retenir</summary>

Au-delà de `TOF_MAX_MM`, tout est « loin » (100). Avec 1000 mm, un objet posé à 1,2 m devant un mur à
1,5 m est « loin » quand il est là, et le mur derrière lui aussi quand on le retire : le signal ne change
pas, **le retrait est invisible**. Réglez `TOF_MAX_MM` **juste au-delà du fond de votre scène**. Avec 3000,
les mesures lointaines, peu fiables, entrent dans le signal (voir la question ci-dessous) : 2000 est le
bon réglage pour une scène à moins de 1,5 m.
</details>

❓ **Jusqu'à quelle distance la Sentinelle peut-elle surveiller une scène ?**
<details><summary>Réponse</summary>

Moins loin qu'on ne le croit. Le capteur envoie de la **lumière infrarouge** et mesure le temps qu'elle met à
revenir. Plus l'objet est loin, plus le retour est faible ; or la lumière ambiante, et surtout le **soleil**
(par une fenêtre) ou une lampe puissante, contient aussi de l'infrarouge, qui « couvre » ce retour. En
pratique, en grille 8 × 8 :
- de **0,5 à 1,5 m**, les mesures sont fiables ;
- vers **2 m**, c'est déjà la limite : plus de cases sans mesure, plus de bruit, et ça **change avec la
  lumière** au cours de la journée ;
- les objets **sombres ou brillants** renvoient moins bien la lumière que les objets clairs et mats.

Pour la Sentinelle, c'est grave : une case qui hésite entre « mesurée » et « sans mesure » selon la lumière
ressemble, pour l'IA, à un changement de la scène, donc à une fausse alarme. **Choisissez une scène proche
(moins de 1,5 m), avec des objets clairs, à l'abri du soleil direct**, et faites l'expérience 2 b.
</details>

🧪 **Expérience 2 b : la lumière**. Posez un objet clair à 1 m et un autre à 2 m, cochez **Distances (D)**,
puis observez la grille stores ouverts et stores fermés (ou lampe éteinte puis allumée vers la scène).

| Éclairage | Objet à 1 m : distance stable ? | Objet à 2 m : distance stable ? Cases vides ? |
|---|---|---|
| sombre (stores fermés) | | |
| clair (stores ouverts, lampe) | | |

🧪 **Expérience 3 : une scène vide**. Tournez la carte vers un endroit **dégagé sur plus de 2 m** (un
couloir, le plafond d'un amphithéâtre).

| Observation |
|---|
| Des signaux arrivent-ils ? Que dit le message de la carte ? |
| Passez devant : que se passe-t-il ? |

<details><summary>Ce qu'il faut retenir</summary>

Le `signal.c` du gabarit **attend une cible** (`SIGNAL_MIN_ZONES` cases dans la fenêtre) pour commencer un
signal : sans rien à moins de 2 m, il n'envoie rien (« En attente d'une cible »). Pour une main au-dessus
d'un capteur, c'est parfait ; pour une **sentinelle**, c'est un défaut : on ne pourrait pas apprendre à
quoi ressemble une scène normale *vide*, et la carte serait « aveugle » jusqu'à l'arrivée d'un intrus.
C'est ce que corrige l'étape 4. Remettez ensuite la carte face à votre scène.
</details>

---

## 4. Surveiller en continu

*Durée : 1 heure. Fichiers : `Src/signal.c`, `Src/scene.c`, `Inc/scene.h`.*

❓ **Une sentinelle doit-elle attendre qu'il se passe quelque chose pour regarder ?**
<details><summary>Réponse</summary>

Non : elle regarde **tout le temps**. On supprime donc le déclenchement : toutes les 8 trames (environ
0,5 s), on envoie un signal, que la scène bouge ou non. Ce sont des **fenêtres disjointes** : les trames 1 à
8, puis 9 à 16, etc. (contrairement à Pierre-Feuille-Ciseaux, où la fenêtre glisse d'une trame à la fois).
On obtient environ **2 signaux par seconde**, assez pour une alarme.
</details>

❓ **Certaines cases n'ont pas de mesure fiable (statut différent de 5, 6 ou 9 : pas de cible, mesure
douteuse). Quelle valeur leur donner ?**
<details><summary>Réponse</summary>

Une valeur **stable** : on les compte comme « loin » (100). Si on leur donnait une valeur au hasard, ou 0
(« tout près »), une case qui hésite entre « mesurée » et « pas mesurée » ferait **sauter** le signal d'une
trame à l'autre, et l'IA prendrait ce bruit pour un changement de la scène : de fausses alarmes.
</details>

### 4.1 La version finale du signal

👉 Depuis `exemples\sentinelle\` : `signal.c` vers `Src\` (remplacer), `scene.c` vers `Src\`, `scene.h`
vers `Inc\`. *Refresh*, *Build*, *Run*.

Ouvrez-les dans CubeIDE. Deux fonctions comptent ici :

**① `scene_zone_mm()` (dans `scene.c`) : la distance « propre » d'une case.**
- mesure fiable (statut 5, 6 ou 9) et entre 0 et `TOF_MAX_MM` : la distance mesurée ;
- mesure fiable mais plus loin que `TOF_MAX_MM` : `TOF_MAX_MM` (« loin ») ;
- mesure non fiable, ou pas de cible : `TOF_MAX_MM` aussi (voir la question ci-dessus).

Exemples, avec `TOF_MAX_MM` = 2000 : une case à 850 mm donne 850 ; une case à 2400 mm donne 2000 ; une case
sans mesure donne 2000.

**② `signal_push()` (dans `signal.c`) : les fenêtres.** À chaque trame, elle range les 64 cases à la suite
dans le signal, chacune convertie en `100 × distance / 2000` (850 mm donne 42,5 ; « loin » donne 100), et
compte les trames (`frames`). À la 8ᵉ, le signal est prêt (`return 1`) et le compte repart à 0. Il n'y a plus
de condition « une cible est là » : un signal part **toutes les 8 trames**, quoi qu'il arrive.

| Trames | 1 à 8 | 9 à 16 | 17 à 24 |
|---|---|---|---|
| Signal | n° 1 | n° 2 | n° 3 |

Le reste de `scene.c` (la référence, la carte des changements, l'alarme) servira à l'étape 7.

❓ **Un objet à 1,5 m : quelle valeur dans le signal ? Et de combien change-t-elle si l'objet recule de
3 cm ?**
<details><summary>Réponse</summary>

`100 × 1500 / 2000 = 75`. Une unité vaut 2000 / 100 = **20 mm** : reculer de 3 cm fait passer de 75 à 76,5.
Le bruit de mesure du capteur est de l'ordre de 1 à 2 cm : les petits déplacements se perdent dans le bruit.
</details>

✅ Dans l'interface : environ **2 signaux par seconde**, même scène immobile, même tournée vers un couloir
vide (refaites l'expérience 3 : maintenant, les signaux arrivent).
✅ La LED verte clignote au rythme des signaux.

### 4.2 Vérifier sur PC (facultatif, 5 minutes)

Dans le dépôt, `cd tof_template\tests` puis `make exemples` (WSL ou MSYS2, voir le README racine) : le
`signal.c` et le `scene.c` des exemples sont essayés sur une scène simulée.

✅ `ok : parcours Sentinelle : … signaux, … alarmes levees ou retirees sur la scene simulee`.

---

## 5. Collecter les exemples

*Durée : 1 heure. Fichiers : aucun (firmware en mode collecte, `APP_MODE 0`).*

👉 **Fixez maintenant la carte** (adhésif) face à la scène, **à sa place définitive** : l'IA va apprendre la
scène vue **depuis cet endroit**. Si la carte bouge, toute la scène change et ce sera une alarme.

L'IA apprend à partir d'**exemples étiquetés** : des signaux de la scène **normale**, et des signaux
d'**anomalies**.

📄 **D'où viennent les noms des classes ?** De la ligne `"classes"` du **profil de collecte**,
`tools\profil_collecte.json`, que vous avez copié depuis l'exemple : l'outil de collecte le lit au démarrage.

```json
"classes": ["normal", "anomalie"],
```

- **L'ordre donne les touches** : **1** `normal`, **2** `anomalie`.
- **Chaque nom devient un fichier** (`normal.csv`…), puis une classe dans NanoEdge AI Studio.
- Pour vérifier, ouvrez le fichier avec un éditeur de texte (Bloc-notes, VS Code). C'est ici que, pour votre
  propre projet, vous écrirez vos classes : le profil du gabarit de départ contient `classe1`, `classe2`,
  `classe3`, à renommer. Gardez des noms simples : minuscules, sans accent ni espace.

1. 👉 `python tools\template_logger_gui.py`, *Connecter*. Scène normale, personne devant : **R**, puis
   vérifiez dans **Écarts** que presque aucune case n'a changé.
2. 👉 Classe **1** (`normal`), **Espace**, puis **sortez du champ** pendant le compte à rebours. Ne touchez
   à rien pendant la passe : 300 signaux, environ **2 min 30**.
3. 👉 Classe **2** (`anomalie`), **Espace**, puis pendant toute la passe **provoquez des changements variés** :
   passez devant, retirez un objet, ajoutez-en un, déplacez-en un, à des endroits différents.
4. 👉 Une passe ratée (quelqu'un est passé pendant « normal ») : **Annuler la dernière passe**.
5. 👉 Recommencez : **2 ou 3 passes par classe**, dans des conditions différentes (lumière allumée ou
   éteinte, stores ouverts ou fermés).
6. 👉 Gardez à part une passe courte (*Signaux par passe* : 100) de chaque classe pour le test final :
   `python tools\template_logger_gui.py --out test`.

✅ Dans `ma_sentinelle\tools\` : `normal.csv` et `anomalie.csv`, avec **600 à 900 lignes** chacun, des
nombres proches pour les deux. Dans `tools\test\` : les mêmes, 100 lignes chacun.

❓ **La lumière de la pièce change entre le matin et l'après-midi. Faut-il le mettre dans « normal » ?**
<details><summary>Réponse</summary>

**Oui.** L'IA ne connaît que ce que vous lui avez montré : tout ce qui manque dans « normal » sera pris pour
une anomalie. Le capteur utilise de la lumière infrarouge : un éclairage fort, et surtout le soleil direct,
rendent ses mesures plus bruitées, d'autant plus que la scène est loin (expérience 2 b). Mettez dans
« normal » **toutes les variations acceptables** : lumière,
heure, une chaise un peu déplacée si cela ne doit pas déclencher l'alarme.
</details>

❓ **Faut-il des anomalies de toutes sortes, ou seulement celles qu'on veut détecter ?**
<details><summary>Réponse</summary>

Les plus **variées** possible : à des endroits différents de la scène, proches et lointaines, grandes et
petites. L'IA apprend à séparer « normal » de « tout le reste » : si toutes vos anomalies sont « quelqu'un
passe à gauche », elle risque de ne pas reconnaître un objet retiré à droite.
</details>

---

## 6. Entraîner l'IA dans NanoEdge AI Studio

*Durée : 45 minutes.*

1. 👉 *Create new project* → **N-Class classification**.
2. 👉 *Target* : **STM32L476RG** (ou NUCLEO-L476RG).
3. 👉 *Sensor* : **Generic**, avec **1 axe**. (512 points par signal : le Studio le déduit des fichiers.)
4. 👉 *Signals* : *Add signal > From file* pour `normal.csv` et `anomalie.csv` (séparateur : virgule).
   **Gardez le nom `normal`** : la carte cherche cette classe pour calculer la « proba normal ».
5. 👉 *Benchmark* : lancez-le (10 à 20 minutes, profitez-en pour préparer l'expérience 4).
6. 👉 *Validation* : importez les fichiers de `tools\test\`.
7. 👉 *Deployment* : *Float ABI* **hard**, *FPU* **fpv4-sp-d16**, puis *Compile* : un fichier `.zip`.

✅ Le benchmark atteint **au moins 90 %** (*balanced accuracy*), et la validation sur `test\` en reste
proche.

❓ **Comment lire la matrice de confusion ? Quelle erreur est la plus gênante ?**
<details><summary>Réponse</summary>

Une ligne par classe **réelle**, une colonne par classe **reconnue**.
- des **normaux classés « anomalie »** = des **fausses alarmes** : remède, des passes « normal » plus variées ;
- des **anomalies classées « normal »** = des **alarmes manquées** : remède, des anomalies plus variées.

La plus gênante dépend de l'usage : pour une alarme de musée, une alarme manquée est grave ; pour une
alarme qui réveille la nuit, les fausses alarmes la font vite débrancher. L'alarme avec hystérésis
(étape 7) et le seuil (étape 8) permettent de régler ce compromis **sans refaire l'IA**.
</details>

🧪 **Expérience 4 : la variété de « normal »** (dans le Studio, en relançant le benchmark, puis en
validant). Pour cette expérience, collectez une petite passe « normal » **lumière éteinte** (ou stores
fermés) dans `tools\test\` si vous ne l'avez pas.

| Données « normal » d'entraînement | Benchmark | Validation « normal » lumière éteinte : % reconnus normal |
|---|---|---|
| 1 seule passe, lumière allumée | | |
| toutes les passes | | |

<details><summary>Ce qu'il faut retenir</summary>

Le benchmark ne mesure que ce que vous lui avez donné. Une IA entraînée avec la seule lumière allumée peut
avoir un excellent benchmark et pourtant **déclencher l'alarme** dès qu'on éteint la lumière. Seule la
validation sur des situations **jamais vues** dit ce qui se passera en vrai.
</details>

---

## 7. La carte surveille

*Durée : 40 minutes. Fichiers : `Inc/NanoEdgeAI.h`, `Src/libneai.a`, `Src/decision.c`, réglage `APP_MODE`.*

1. 👉 Ouvrez le `.zip` du Studio ; copiez `NanoEdgeAI.h` vers `Inc\` et `libneai.a` vers `Src\` (remplacer).
   **Gardez une copie du `.zip`** ailleurs.
2. 👉 Depuis `exemples\sentinelle\` : `decision.c` vers `Src\` (remplacer).
3. 👉 Passez en mode surveillance : *Project > Properties > C/C++ Build > Settings > MCU GCC Compiler >
   Preprocessor*, *Add* : `APP_MODE=1`. (Ou `APP_MODE APP_MODE_NANOEDGE` dans `app_config.h`.)
4. 👉 *Refresh*, *Project > Clean*, *Build*. Ouvrez Tera Term.
5. 👉 ⚠️ **Scène normale, personne devant**, puis *Run* (ou RESET) : pendant la **première seconde**, la carte
   mémorise l'image de référence de la scène.

✅ Vous lisez :
```
  SENTINELLE - modele appris dans le Studio
  ...
[0:01] SURVEILLANCE ACTIVE (modele NanoEdge appris dans le Studio, rien a apprendre).
```
✅ La LED est **éteinte** : surveillance.

### 7.1 Voir ce que voit l'IA

👉 Tapez **`v`** : deux fois par seconde, la probabilité que la scène soit normale :
```
  proba normal  97% [###################-]
```
Le `|` dans la barre marque le seuil d'alarme (90 %). Tapez `v` à nouveau pour arrêter.

✅ Scène normale : la proba reste haute (au-dessus du seuil). Passez devant : elle chute.

### 7.2 Une alarme

👉 Retirez un objet de la scène et attendez 2 secondes.

✅ La LED **clignote vite**, et le terminal affiche :
```
[3:42] !!! ALARME #1 : la scene a change (proba normal 12%)
    Carte des changements (+ apparu/rapproche, - disparu/eloigne) : 3 zone(s)
      . . . . . . . .
      . . . . . . - -
      ...
```
👉 Remettez l'objet : `Retour a la normale apres 9 s (proba normal mini 8%)`, la LED s'éteint.

❓ **Pourquoi l'alarme ne se lève-t-elle pas dès le premier signal anormal ?** (lisez `alarm_update()` dans
`scene.c`)
<details><summary>Réponse</summary>

C'est une **hystérésis** : il faut `SENT_CONFIRM` (3) signaux anormaux **d'affilée** pour lever l'alarme, et
3 signaux normaux d'affilée pour la retirer. Un seul signal bizarre (un reflet, une mesure bruitée) ne
déclenche rien, et l'alarme ne « clignote » pas entre levée et retirée quand la proba hésite autour du
seuil. Le prix : environ 1,5 s de retard.
</details>

❓ **L'IA dit qu'il y a une anomalie. Qui dit *où* ?** (lisez `scene_ref_add()` et `scene_ref_diff()`)
<details><summary>Réponse</summary>

**Pas l'IA** : une règle simple. Pendant la première seconde, la carte calcule pour chaque case la
**moyenne** et l'**écart-type** (le bruit habituel) de sa distance. En cas d'alarme, une case est marquée
`+` si elle est plus proche que d'habitude d'au moins `SENT_MAP_SIGMAS` (4) écarts-types **et** au moins
`SENT_MAP_MIN_MM` (12 cm) ; `-` si elle est plus loin. L'IA détecte, la règle explique : chacune fait ce
qu'elle fait le mieux.
</details>

❓ **Qui fait quoi dans `decision.c` ?**
<details><summary>Réponse</summary>

| Fonction | Appelée | Rôle |
|---|---|---|
| `decision_init()` | au démarrage | trouve la classe `normal`, prépare la référence et l'alarme, affiche le menu |
| `decision_on_frame()` | à chaque trame | garde la dernière trame ; pendant la première seconde, l'ajoute à la référence |
| `decision_on_result()` | à chaque réponse de l'IA (2 par seconde) | calcule la proba normal, la barre `v`, met à jour l'alarme, affiche l'alarme et la carte |
| `decision_loop()` | sans arrêt | fait clignoter la LED pendant l'alarme |
| `decision_on_key()` | touche du terminal | `+` / `-` seuil, `v`, `c` carte, `h` menu |
</details>

⚠️ Beaucoup de zones changées sur la carte alors que rien n'a bougé ? Quelqu'un était devant au démarrage :
RESET avec la scène normale.

---

## 8. Régler l'alarme

*Durée : 35 minutes.* Ces réglages agissent **après** l'IA : **sans recollecter**. Pour chacun, faites
**10 essais d'anomalie** (5 passages rapides devant la scène, 5 objets retirés) et laissez **5 minutes** la
scène normale, personne devant ; notez les alarmes justes, les alarmes manquées et les fausses alarmes.

🧪 **Expérience 5 : le seuil**, en direct avec les touches **`+`** et **`-`** (pas besoin de recompiler !).
Gardez `v` actif pour voir la proba.

| Seuil | Alarmes justes / 10 | Fausses alarmes en 5 min |
|---|---|---|
| 50 % | | |
| 90 % (départ) | | |
| 99 % | | |

<details><summary>Ce qu'il faut retenir</summary>

Un seuil bas ne déclenche que sur les anomalies franches (alarmes manquées) ; un seuil haut déclenche dès que
l'IA doute (fausses alarmes). Regardez la proba normal avec `v` sur la scène normale : le seuil doit être
**sous** ses valeurs habituelles, et **au-dessus** des valeurs pendant une anomalie. Reportez la bonne valeur
dans `SENT_THRESHOLD` pour qu'elle reste après un RESET.
</details>

🧪 **Expérience 6 : `SENT_CONFIRM`** (dans `app_config.h`, *Build*, *Run*)

| Valeur | Passages rapides détectés / 5 | Fausses alarmes en 5 min | Retard de l'alarme |
|---|---|---|---|
| 1 | | | |
| 3 (départ) | | | |
| 8 | | | |

<details><summary>Ce qu'il faut retenir</summary>

Avec 1, la moindre erreur de l'IA est une alarme. Avec 8 (4 s d'anomalie continue), un passage rapide devant
la scène n'est **plus détecté** : il ne dure pas assez longtemps. Le bon réglage dépend de ce qu'on veut
surveiller : un objet retiré (qui reste absent) ou un passage (bref).
</details>

🧪 **Expérience 7 : `SENT_MAP_MIN_MM`**. Pendant une alarme (objet retiré), tapez **`c`** pour afficher la
carte.

| Valeur | Zones marquées : celles de l'objet ? d'autres, au hasard ? |
|---|---|
| 30 | |
| 120 (départ) | |
| 400 | |

---

## 9. Les limites de la Sentinelle

*Durée : 30 minutes.*

🧪 **Expérience 8 : le plus petit objet détecté**. Posez sur la scène, à 1 m puis à 2 m, des objets de plus
en plus petits (boîte, tasse, téléphone, stylo) ; pour chacun, l'alarme se lève-t-elle ?

| Objet | à 1 m | à 2 m |
|---|---|---|
| boîte | | |
| tasse | | |
| téléphone | | |
| stylo | | |

<details><summary>Ce qu'il faut retenir</summary>

Une case voit un carré d'environ 10 cm à 1 m, 20 cm à 2 m (expérience 1). Un objet qui couvre une petite
partie d'une case change peu sa distance, et ce changement peut se perdre dans le bruit. Pour surveiller de
petits objets : rapprocher la carte.
</details>

🧪 **Expérience 9 : la carte bouge**. Décalez la carte d'un centimètre, ou tournez-la un peu.

<details><summary>Ce qu'il faut retenir</summary>

Toute la scène change : alarme, et carte des changements pleine de `+` et de `-`. L'IA a appris la scène vue
**depuis cet endroit** ; si la carte doit être déplacée, il faut **recollecter** et régénérer la librairie.
</details>

❓ **Une alarme se déclenche sur une situation qui est désormais normale (un nouvel objet sur le bureau).
Comment la carte peut-elle l'apprendre ?**
<details><summary>Réponse</summary>

Avec ce projet, elle **ne le peut pas** : le modèle est appris dans le Studio puis **figé** dans la carte.
Il faut recollecter « normal » avec le nouvel objet et régénérer la librairie.

Pour aller plus loin : NanoEdge propose aussi des librairies **Anomaly detection**, qui apprennent **sur la
carte** la scène normale (un bouton, 20 secondes, et c'est appris) et peuvent la compléter à tout moment. Il faut
pour cela un autre projet dans le Studio (*Anomaly detection*) et quelques lignes de code de plus.
</details>

---

## 10. Préparer la démonstration

- **Fixez la carte** et préparez une scène simple : 3 objets sur une table. Collectez sur cette scène.
- Démonstration type : on retire un objet → alarme et `-` à sa place sur la carte ; on le remet → retour à
  la normale ; quelqu'un passe → alarme brève.
- Préparez **une phrase par étape** : ce que voit le capteur (et pourquoi ce n'est pas une caméra), la scène
  en continu, les classes normal et anomalie, l'hystérésis, la carte des changements sans IA.
- Montrez une **mesure chiffrée** : « 10 anomalies sur 10 détectées, aucune fausse alarme en 10 minutes » ;
  et le plus petit objet détecté à 1 m.
- Idées pour aller plus loin : l'apprentissage sur la carte (question de l'étape 9), compter les passages,
  surveiller une porte (voir [`idees_tof_nanoedge.md`](../idees_tof_nanoedge.md)).

---

## Si ça ne marche pas

| Ce que vous voyez | Cause et solution |
|---|---|
| `# ERREUR : init VL53L5CX` | carte du capteur mal enfoncée : la réenficher, puis RESET (bouton noir) |
| `# Aucune trame recue du capteur depuis 1 s !` | idem |
| `# En attente d'une cible` en collecte | le `signal.c` du gabarit attend une cible : copier celui de la Sentinelle (étape 4) |
| `scene.h: No such file` à la compilation | `scene.h` n'est pas dans `Inc\` ou `scene.c` pas dans `Src\` (étape 4) ; puis *Refresh* |
| `#error … (Inc/app_config.h) …` à la compilation | une valeur de `app_config.h` sort des limites du capteur : le message dit laquelle |
| `#error La librairie NanoEdge n'attend pas SIGNAL_LEN valeurs` | le projet du Studio n'est pas « Generic, 1 axe » avec 512 valeurs (étape 6), ou la librairie n'a pas été copiée |
| `# ERREUR : init NanoEdge` | `libneai.a` et `NanoEdgeAI.h` ne viennent pas du même `.zip` : recopier les deux |
| `# ERREUR : pas de classe "normal" dans la librairie` | la classe a été renommée dans le Studio : refaire le projet avec `normal.csv` et `anomalie.csv` |
| Pas de menu SENTINELLE mais « mode COLLECTE » | la carte est encore en collecte : `APP_MODE=1` (étape 7) |
| Alarme permanente dès le démarrage | la carte a bougé depuis la collecte, ou la scène a changé : la remettre en place, sinon recollecter |
| Fausses alarmes fréquentes | scène trop loin (plus de 1,5 m) ou au soleil : la rapprocher, l'abriter (expérience 2 b) ; regarder la proba avec `v` ; baisser le seuil (`-`), augmenter `SENT_CONFIRM`, ou collecter un « normal » plus varié |
| Carte des changements pleine sans raison | quelqu'un était devant au démarrage : RESET, scène normale |
| L'interface ou Tera Term n'ouvre pas le port | fermer l'autre programme (un seul à la fois sur le port) |
| « Not able to get mcu target » au débogage | voir [`CUBEIDE_IMPORT.md`](../CUBEIDE_IMPORT.md) |
