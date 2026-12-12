/**
 * app.c - Gabarit ToF : boucle principale commune (VL53L5CX 8x8 + NanoEdge AI)   NE PAS MODIFIER
 *
 * Ce fichier relie les briques ; ce qui est propre à votre projet se met dans :
 *   - Src/signal.c   : ce que voit l'IA (construction du signal à partir des trames) ;
 *   - Src/decision.c : ce que fait la carte d'un résultat (affichage, jeu, alarme…) ;
 *   - Inc/app_config.h : réglages.
 *
 * APP_MODE_DATALOG  : chaque signal prêt part en ligne CSV (collecte pour NanoEdge AI Studio).
 * APP_MODE_NANOEDGE : chaque signal prêt est classé par la librairie, puis decision_on_result().
 * Terminal série : port COM virtuel du ST-LINK (USART2), 115200 bauds, 8N1. Les lignes qui
 * commencent par '#' sont des messages pour l'humain.
 * LED LD2 : en collecte, allumée pendant la construction d'un signal ; en NanoEdge, gérée par
 * decision.c. Bouton bleu B1 et touches du terminal : transmis à decision_on_key().
 * En NanoEdge, chaque trame est aussi transmise à decision_on_frame() (suivi en continu).
 * Si signal_push() renvoie une valeur négative, le passage est annoncé comme ignoré.
 */
#include "app.h"
#include "main.h"
#include "app_config.h"
#include "tof_sensor.h"
#include "signal.h"
#include "decision.h"
#include "tof_ai.h"
#include "uart_io.h"

static tof_frame_t frame;
static float       sig[SIGNAL_LEN];
static int         tof_ok;

/* Erreur bloquante : LED qui clignote vite et message RÉPÉTÉ toutes les 2 s,
 * pour qu'il soit visible même si le terminal est ouvert après le démarrage. */
static void fatal(const char *msg, int code)
{
    for (int n = 0;; n++) {
        if (n % 20 == 0) {
            uart_puts("# ERREUR : ");
            uart_puts(msg);
            uart_puts(" (code ");
            uart_put_int(code);
            uart_puts(") - appuyer sur RESET (bouton noir) apres correction\r\n");
        }
        HAL_GPIO_TogglePin(LD2_GPIO_Port, LD2_Pin);
        HAL_Delay(100);
    }
}

void app_init(void)
{
    uart_io_init();
#if APP_MODE == APP_MODE_DATALOG
    uart_puts("\r\n# Gabarit ToF : mode COLLECTE (une ligne CSV par signal)\r\n");
#else
    uart_puts("\r\n# Gabarit ToF : mode NANOEDGE\r\n");
#endif
    int err = tof_sensor_init();
    if (err) {
#if APP_MODE == APP_MODE_NANOEDGE
        tof_ok = 0;
        uart_puts("# ATTENTION : capteur VL53L5CX absent (code ");
        uart_put_int(err);
        uart_puts(") - mode servo/UART seul\r\n");
#else
        fatal("init VL53L5CX", err);
#endif
    } else {
        tof_ok = 1;
    }
#if APP_MODE == APP_MODE_NANOEDGE
    int n = tof_ai_init();
    if (n < 0) {
        fatal("init NanoEdge (librairie generee ? au moins 2 classes ?)", n);
    }
#endif
    signal_init();
#if APP_MODE == APP_MODE_NANOEDGE
    decision_init();
#endif
    uart_puts("# Pret. Un signal = ");
    uart_put_int(SIGNAL_LEN);
    uart_puts(" valeurs, des qu'une cible est entre ");
    uart_put_int(TOF_MIN_MM);
    uart_puts(" et ");
    uart_put_int(TOF_MAX_MM);
    uart_puts(" mm (115200 bauds)\r\n");
}

void app_loop(void)
{
    static uint32_t t_status, frames, signals;
    uint32_t now = HAL_GetTick();

    if (tof_ok && tof_sensor_poll(&frame)) {
        frames++;
        int r = signal_push(&frame);
        if (r < 0) {
            uart_puts(r == -2 ? "# Passage ignore : trop long\r\n" : "# Passage ignore : trop bref\r\n");
        } else if (r > 0) {
            signal_get(sig);
            signals++;
#if APP_MODE == APP_MODE_DATALOG
            uart_put_csv(sig, SIGNAL_LEN);
#else
            int best = tof_ai_classify(sig);
            decision_on_result(best, tof_ai_probs(), tof_ai_class_count());
#endif
        }
#if APP_MODE == APP_MODE_NANOEDGE
        decision_on_frame(&frame);
#endif
#if APP_MODE == APP_MODE_DATALOG
        HAL_GPIO_WritePin(LD2_GPIO_Port, LD2_Pin, signal_busy() ? GPIO_PIN_SET : GPIO_PIN_RESET);
#endif
    }

#if APP_MODE == APP_MODE_NANOEDGE
    decision_loop(now);
    int c = uart_getc_nonblock();
    if (c >= 0) {
        decision_on_key(c);
    }
    static int b1_prev = 1;
    int b1 = (HAL_GPIO_ReadPin(B1_GPIO_Port, B1_Pin) == GPIO_PIN_SET) ? 1 : 0;   /* B1 actif bas */
    if (b1_prev && !b1) {
        decision_on_key('B');
    }
    b1_prev = b1;
#endif

    /* Rien n'est envoyé sans cible : on donne des nouvelles chaque seconde. */
    if (now - t_status >= 1000u) {
        t_status = now;
        if (signals == 0u) {
            if (tof_ok && frames == 0u) {
                uart_puts("# Aucune trame recue du capteur depuis 1 s !\r\n");
            }
#if APP_MODE == APP_MODE_DATALOG                /* en reconnaissance, le terminal est à decision.c */
            else {
                uart_puts("# En attente d'une cible (");
                uart_put_int((int32_t)frames);
                uart_puts(" trames/s, ");
                uart_put_int(signal_zones());
                uart_puts(" zones dans la fenetre, il en faut ");
                uart_put_int(SIGNAL_MIN_ZONES);
                uart_puts(")\r\n");
            }
#endif
        }
        frames = 0u;
        signals = 0u;
    }
}
