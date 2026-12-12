/**
 * app_config.h - Configuration du gabarit ToF, réglée pour les GESTES (parcours PARCOURS_GESTES.md)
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
#define APP_MODE           APP_MODE_NANOEDGE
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
#define TOF_MAX_MM         350                    /* [MAX_THRESHOLD] mm, 40 à 4000 : au-delà, c'est le fond */

/* Liaison série : USART2 (port COM virtuel du ST-LINK), 115200 bauds, comme main.c (projet ST). */
#define APP_UART_BAUD      115200

/* ------------------------------------------------------------------------- */
/* Signal envoyé à NanoEdge (src/signal.c)                                   */
/* ------------------------------------------------------------------------- */
/* Gestes : chaque trame est résumée en 4 grandeurs (centre x, y, distance, surface de la main) ;
 * un geste (de l'entrée à la sortie de la main) est rééchantillonné sur SIGNAL_FRAMES instants.
 * Signal = SIGNAL_FRAMES x SIGNAL_AXES valeurs 0..100, rangées x0, y0, d0, s0, x1, y1…          */
#define SIGNAL_FRAMES      32                     /* [SUCCESSIVE_MATRIX] 32 instants par geste (puissance de 2, 1 à 64) */
#define SIGNAL_AXES        4                      /* [AXES] x, y, distance, surface */
#define SIGNAL_LEN         (SIGNAL_FRAMES * SIGNAL_AXES)               /* [NEAI_BUFFER_SIZE] 128 valeurs */
#define SIGNAL_MIN_ZONES   3                      /* zones « main » pour dire qu'une main est là */

/* Découpage d'un geste (Src/signal.c, version gestes) ----------------------- */
#define GEST_DEPTH_WINDOW_MM 150                  /* zones gardées derrière la plus proche : la main */
#define GEST_END_ABSENT    3                      /* trames sans main qui terminent un geste (0,2 s) */
#define GEST_MIN_FRAMES    2                      /* geste plus court : ignoré (trop bref)            */
#define GEST_MAX_FRAMES    45                     /* ~3 s : au-delà, la main est posée : ignoré       */

/* ------------------------------------------------------------------------- */
/* Décision (src/decision.c)                                                 */
/* ------------------------------------------------------------------------- */
#define DECISION_MIN_CONFIDENCE 0.75f             /* en dessous : « pas reconnu »                */
#define DECISION_MIN_MARGIN     0.25f             /* écart mini entre 1re et 2e probabilité      */
#define DECISION_COOLDOWN_MS    700u              /* délai mini après un geste accepté (ms)      */

/* ------------------------------------------------------------------------- */
/* Servo SG90 (TIM3_CH1 sur PC6, connecteur ST Morpho CN10 broche 4)         */
/* ------------------------------------------------------------------------- */
#define SERVO_PERIOD_US         20000u            /* 50 Hz (période 20 ms)                       */
#define SERVO_CLOSED_US         1000u             /* position verrouillée (~0°, ajuster 500..2400) */
#define SERVO_OPEN_US           2000u             /* position ouverte (~90-180°, ajuster 500..2400) */
#define SERVO_AUTO_CLOSE_MS     4000u             /* refermeture automatique après ouverture (ms) */
#define SERVO_SETTLE_MS         700u              /* coupe la PWM après déplacement (0 = maintien) */

#endif /* APP_CONFIG_H */
