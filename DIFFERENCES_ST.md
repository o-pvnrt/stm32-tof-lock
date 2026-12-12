# Différences avec le projet ST d'origine

**Projet de référence** : `NUCLEO_L476RG_TOF_VL53L5A1`, fourni par ST dans
`../ST-exemple/NUCLEO_L476RG_TOF_VL53L5A1.zip` (NUCLEO-L476RG + X-NUCLEO-53L5A1, X-CUBE-TOF1, librairie
NanoEdge AI modèle).
**Projet modifié** : `NUCLEO_L476RG_TOF_TEMPLATE/`, une copie complète du projet ST, construite comme les
projets Pierre-Feuille-Ciseaux, Sentinelle et Gestes.

Aucun fichier de `Src/` ni de `Inc/` fourni par ST n'est modifié : l'application est **ajoutée**. Les seuls
fichiers ST modifiés sont `X-CUBE-TOF1/App/app_x-cube-tof1.c` et `app_x-cube-tof1.h` (une déclaration).
`main.c` est inchangé.

## Fichiers ajoutés

| Fichier | Rôle | À modifier ? |
|---|---|---|
| `Inc/app_config.h` | Réglages : mode, fenêtre de distance, taille du signal, confiance mini | oui (réglages) |
| `Src/signal.c`, `Inc/signal.h` | Construction du signal NanoEdge à partir des trames ; par défaut, comme l'exemple ST | **oui** |
| `Src/decision.c`, `Inc/decision.h` | Ce que fait la carte d'un résultat ; par défaut, une ligne `RESULTAT …` | **oui** |
| `Src/app.c`, `Inc/app.h` | Boucle principale non bloquante : capteur, signal, CSV ou NanoEdge, décision, touches, B1 | non |
| `Src/tof_ai.c`, `Inc/tof_ai.h` | Adaptateur NanoEdge : classes repérées par leur nom, API récente et ancienne | non |
| `Src/tof_sensor.c`, `Inc/tof_sensor.h`, `Inc/tof_frame.h` | Capteur : lecture sur l'interruption INT, relecture de secours toutes les 100 ms (identique aux trois projets) | non |
| `Src/uart_io.c`, `Inc/uart_io.h` | Sorties texte et CSV sur USART2 sans `printf` | non |

## Fichiers ST modifiés

| Fichier | Changement |
|---|---|
| `X-CUBE-TOF1/App/app_x-cube-tof1.c` | La boucle infinie de l'exemple est supprimée ; `MX_X_CUBE_TOF1_Init()` appelle `app_init()` et `MX_X_CUBE_TOF1_Process()` appelle `app_loop()`, dans des blocs `USER CODE`. **Les réglages de l'exemple gardent leurs noms** et sont appliqués par `TOF1_SensorConfig()` ; leurs valeurs (et les commentaires de ST) sont dans `Inc/app_config.h`, le seul endroit où les changer. Différences : `RS_IT_DEFAULT` (toutes les trames) au lieu de `RS_IT_IN_WINDOW`, `MIN_THRESHOLD` 40 mm au lieu de 100, `NEAI_MODE` = `APP_MODE`, cible la plus proche si `TOF_TARGET_CLOSEST`. Des `#error` vérifient les limites de l'exemple ST (puissance de 2, 40 à 4000 mm, 15 Hz au plus en 8x8) |
| `X-CUBE-TOF1/App/app_x-cube-tof1.h` | Déclaration de `TOF1_SensorConfig()` |
| `.project`, `.cproject`, `.ioc` | Nom du projet uniquement (`NUCLEO_L476RG_TOF_TEMPLATE`) |

## Différences de comportement

| | Projet ST | Gabarit |
|---|---|---|
| Boucle | `MX_X_CUBE_TOF1_Process()` ne rend jamais la main | `app_loop()` non bloquante, appelée en boucle par `main.c` |
| Signal | 8 trames dès qu'une cible est entre 100 et 400 mm | 8 trames dès que 3 zones voient une cible entre 40 et 400 mm (`Src/signal.c`, modifiable) |
| Valeurs | distances en mm, `0.0` hors de la fenêtre, flottants séparés par des espaces | distance × 100 / 400 (0 à 100), `100` hors de la fenêtre, entiers séparés par des virgules |
| Reconnaissance | « Class found: … » | `RESULTAT classe 87%   (probabilité de chaque classe)` (`Src/decision.c`, modifiable) |
| Erreurs | `printf` puis `Error_Handler()` | message `# ERREUR …` répété toutes les 2 s, LED LD2 qui clignote vite |

## Si vous régénérez le code depuis le `.ioc`

CubeMX ne conserve que le contenu des blocs `USER CODE`. Il recréerait l'exemple ST dans
`app_x-cube-tof1.c`, dont la boucle infinie empêcherait `app_loop()` de s'exécuter. Après une régénération,
recopiez la version de ce dépôt.
