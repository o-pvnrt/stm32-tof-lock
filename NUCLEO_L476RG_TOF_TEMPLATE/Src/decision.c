/**
 * decision.c - Ce que fait la carte : version GESTES (voir decision.h et PARCOURS_GESTES.md)
 *
 * Pour chaque geste reconnu, deux lignes :
 *   @GESTE,droite,93,nanoedge,trames=9      pour les programmes (telecommande.py, simu_vol.py)
 *     >>> DROITE (93%)                       pour l'humain
 * « ? » si NanoEdge hésite (probabilité < DECISION_MIN_CONFIDENCE).
 * À chaque trame, la position de la main (pour la grille de telecommande.py et le simulateur) :
 *   @MAIN,62,48,175,9                        x, y (0..100), distance (mm), nombre de zones
 *   @MAIN,-                                  la main vient de quitter le champ
 * LED LD2 : allumée tant que la main est vue. Bouton B1 ou touche h : compteurs de gestes.
 */
#include "decision.h"
#include "app_config.h"
#include "main.h"
#include "signal.h"
#include "tof_ai.h"
#include "uart_io.h"

#define MAX_CLASSES 16

static uint32_t compteurs[MAX_CLASSES + 1];   /* un par classe, + les « ? » */

void decision_init(void)
{
    uart_puts("# Gestes reconnus :");
    for (int k = 0; k < tof_ai_class_count(); k++) {
        uart_puts(" ");
        uart_puts(tof_ai_class_name(k));
    }
    uart_puts("\r\n");
}

void decision_on_result(int best, const float *probs, int n)
{
    (void)n;
    int sur = (best >= 0) && (probs[best] >= DECISION_MIN_CONFIDENCE);
    const char *nom = sur ? tof_ai_class_name(best) : "?";
    int pct = (best >= 0) ? (int)(probs[best] * 100.0f + 0.5f) : 0;

    compteurs[(sur && best < MAX_CLASSES) ? best : MAX_CLASSES]++;
    uart_puts("@GESTE,");                   /* ligne pour les programmes */
    uart_puts(nom);
    uart_puts(",");
    uart_put_int(pct);
    uart_puts(",nanoedge,trames=");
    uart_put_int(signal_last_frames());
    uart_puts("\r\n");
    uart_puts("  >>> ");                    /* ligne pour l'humain */
    if (sur) {
        for (const char *c = nom; *c; c++) {
            char m[2] = {(*c >= 'a' && *c <= 'z') ? (char)(*c - 32) : *c, '\0'};
            uart_puts(m);
        }
    } else {
        uart_puts("? (pas sur)");
    }
    uart_puts(" (");
    uart_put_int(pct);
    uart_puts("%)\r\n");
}

void decision_on_frame(const tof_frame_t *f)
{
    static int etait_la;
    float x, y, d;
    int zones = signal_hand(f, &x, &y, &d);
    int la = (zones >= SIGNAL_MIN_ZONES);
    if (la) {
        uart_puts("@MAIN,");
        uart_put_int((int32_t)(x + 0.5f));
        uart_puts(",");
        uart_put_int((int32_t)(y + 0.5f));
        uart_puts(",");
        uart_put_int((int32_t)(d + 0.5f));
        uart_puts(",");
        uart_put_int(zones);
        uart_puts("\r\n");
    } else if (etait_la) {
        uart_puts("@MAIN,-\r\n");
    }
    etait_la = la;
    HAL_GPIO_WritePin(LD2_GPIO_Port, LD2_Pin, la ? GPIO_PIN_SET : GPIO_PIN_RESET);
}

void decision_loop(uint32_t now)
{
    (void)now;
}

void decision_on_key(int c)
{
    if (c != 'h' && c != 'B') {
        return;
    }
    uart_puts("# Compteurs :");
    for (int k = 0; k < tof_ai_class_count() && k < MAX_CLASSES; k++) {
        uart_puts(" ");
        uart_puts(tof_ai_class_name(k));
        uart_puts("=");
        uart_put_int((int32_t)compteurs[k]);
    }
    uart_puts(" ?=");
    uart_put_int((int32_t)compteurs[MAX_CLASSES]);
    uart_puts("\r\n");
}
