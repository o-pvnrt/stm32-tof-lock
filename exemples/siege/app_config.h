/**
 * app_config.h - Configuration du gabarit ToF, réglée pour le SIÈGE (libre ou occupé)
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
#define TOF_FREQ_HZ        8                      /* [Profile.Frequency] Hz : 15 au plus en 8x8 (60 en 4x4) ;
                                                     Siège : 8 trames/s, donc 1 signal (8 trames) par seconde */
#define TOF_TARGET_CLOSEST 0                      /* 1 = la cible la plus proche (une main) ;
                                                     0 = la plus forte (défaut du capteur, comme ST) */
#define TOF_MIN_MM         40                     /* [MIN_THRESHOLD] mm, 40 à 4000 : en dessous, ignoré */
#define TOF_MAX_MM         2000                   /* [MAX_THRESHOLD] mm, 40 à 4000 : au-delà, c'est le fond */

/* Liaison série : USART2 (port COM virtuel du ST-LINK), 115200 bauds, comme main.c (projet ST). */
#define APP_UART_BAUD      115200

/* ------------------------------------------------------------------------- */
/* Signal envoyé à NanoEdge (src/signal.c)                                   */
/* ------------------------------------------------------------------------- */
/* Siège (comme la Sentinelle) : SIGNAL_FRAMES trames 8x8 de TOUTE LA SCÈNE, en continu, sans déclenchement : un signal
 * toutes les SIGNAL_FRAMES trames (fenêtres disjointes, 1 par seconde à 8 Hz), même quand rien ne bouge. Une zone vaut
 * 100 x distance / TOF_MAX_MM ; une zone sans mesure fiable vaut 100 (« loin »).                  */
#define SIGNAL_FRAMES      8                      /* [SUCCESSIVE_MATRIX] puissance de 2, de 1 à 64 */
#define SIGNAL_AXES        1                      /* [AXES] 1 = distances */
#define SIGNAL_LEN         (SIGNAL_FRAMES * TOF_ZONES * SIGNAL_AXES)   /* [NEAI_BUFFER_SIZE] 512 valeurs */
#define SIGNAL_MIN_ZONES   3                      /* signal_v1 (gabarit) seulement : déclenchement */

/* ------------------------------------------------------------------------- */
/* Siège : libre ou occupé (Src/decision.c, version Siège)                   */
/* ------------------------------------------------------------------------- */
#define SEAT_THRESHOLD     50                     /* proba « occupe » (%) à partir de laquelle un signal dit « occupé » */
#define SEAT_CONFIRM       2                      /* signaux d'affilée (1 s chacun) pour changer d'état   */

#endif /* APP_CONFIG_H */
