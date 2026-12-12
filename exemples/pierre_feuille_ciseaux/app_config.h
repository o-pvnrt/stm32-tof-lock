/**
 * app_config.h - Configuration du gabarit ToF, réglée pour PIERRE-FEUILLE-CISEAUX (PARCOURS_PFC.md)
 *
 * Cible : NUCLEO-L476RG + X-NUCLEO-53L5A1 (capteur central)
 *
 * C'est le SEUL endroit où régler le capteur et la taille du signal :
 * X-CUBE-TOF1/App/app_x-cube-tof1.c (le code de l'exemple ST) reprend ces valeurs sous les
 * noms de ST, indiqués entre crochets [ ], et vérifie leurs limites (un #error dit laquelle).
 */
#ifndef APP_CONFIG_H
#define APP_CONFIG_H

/* ------------------------------------------------------------------------- */
/* Mode de fonctionnement                                                    */
/* ------------------------------------------------------------------------- */
#define APP_MODE_DATALOG   0   /* Collecte : un signal = une ligne CSV, pour NanoEdge AI Studio      */
#define APP_MODE_NANOEDGE  1   /* Reconnaissance par la librairie NanoEdge générée                    */

#ifndef APP_MODE
#define APP_MODE           APP_MODE_DATALOG
#endif
#if (APP_MODE != APP_MODE_DATALOG) && (APP_MODE != APP_MODE_NANOEDGE)
#error APP_MODE doit valoir 0 (collecte) ou 1 (NanoEdge)
#endif

/* ------------------------------------------------------------------------- */
/* Capteur                                                                   */
/* ------------------------------------------------------------------------- */
#define TOF_GRID           8                      /* 8x8 zones                                  */
#define TOF_ZONES          (TOF_GRID * TOF_GRID)  /* [MATRIX_RESOLUTION] 64 = 8x8 (16 = 4x4) */
#define TOF_FREQ_HZ        15                     /* [Profile.Frequency] Hz : 15 au plus en 8x8 (60 en 4x4) */
#define TOF_TARGET_CLOSEST 1                      /* 1 = la cible la plus proche (une main) ;
                                                     0 = la plus forte (défaut du capteur, comme ST) */
#define TOF_MIN_MM         40                     /* [MIN_THRESHOLD] mm, 40 à 4000 : en dessous, ignoré */
#define TOF_MAX_MM         200                    /* [MAX_THRESHOLD] mm, 40 à 4000 : au-delà, c'est le fond */

/* Liaison série : USART2 (port COM virtuel du ST-LINK), 115200 bauds, comme main.c (projet ST). */
#define APP_UART_BAUD      115200

/* ------------------------------------------------------------------------- */
/* Signal envoyé à NanoEdge (src/signal.c)                                   */
/* ------------------------------------------------------------------------- */
/* Pierre-Feuille-Ciseaux : SIGNAL_FRAMES trames 8x8 de la MAIN SEULE, recentrée dans la grille.
 * Une zone de la main vaut 20 (PFC_DEPTH_WINDOW_MM derrière le point le plus proche) à 100 (le point le
 * plus proche) ; une zone hors de la main vaut 0. Fenêtre glissante, tant que la main reste là : un
 * signal par trame en reconnaissance, un toutes les PFC_EVERY trames en collecte.                 */
#define SIGNAL_FRAMES      8                      /* [SUCCESSIVE_MATRIX] puissance de 2, de 1 à 64 */
#define SIGNAL_AXES        1                      /* [AXES] 1 = distances */
#define SIGNAL_LEN         (SIGNAL_FRAMES * TOF_ZONES * SIGNAL_AXES)   /* [NEAI_BUFFER_SIZE] 512 valeurs */
#define SIGNAL_MIN_ZONES   5                      /* zones « main » pour dire qu'une main est là */

/* La main (Src/signal.c, version PFC) ---------------------------------------- */
#define PFC_DEPTH_WINDOW_MM 120                   /* profondeur gardée derrière le point le plus proche */
#define PFC_RECENTER       1                      /* 1 = recentre la main dans la grille            */
#define PFC_MAX_SHIFT      2                      /* décalage maxi du recentrage (zones)            */
#define PFC_EVERY          3                      /* collecte : un signal toutes les 3 trames       */

/* ------------------------------------------------------------------------- */
/* Jeu (Src/decision.c, version PFC)                                         */
/* ------------------------------------------------------------------------- */
#define GAME_COUNTDOWN_STEP_MS 700                /* "Pierre..." "Feuille..." "Ciseaux..." "CHIFOUMI !"  */
#define GAME_CAPTURE_MS    2500                   /* fenêtre pour montrer son geste                   */
#define GAME_VOTES_NEEDED  5                      /* classifications concordantes à cumuler           */
#define GAME_EXPLORATION_PCT 20                   /* adversaire adaptatif : % de coups au hasard       */

/* ------------------------------------------------------------------------- */
/* Décision (src/decision.c)                                                 */
/* ------------------------------------------------------------------------- */
#define DECISION_MIN_CONFIDENCE 0.60f             /* probabilité mini pour qu'un vote compte     */

#endif /* APP_CONFIG_H */
