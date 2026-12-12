/**
 * decision.c - Ce que fait la carte : version SENTINELLE (PARCOURS_SENTINELLE.md, étape 7)
 *
 * Toutes les 8 trames (~0,5 s), NanoEdge classe la scène : normal ou anomalie. La carte garde la
 * PROBABILITÉ DE « normal » (0..100 %). En dessous de SENT_THRESHOLD pendant SENT_CONFIRM signaux d'affilée,
 * l'ALARME se lève (LED qui clignote vite, message, carte des changements) ; au-dessus pendant SENT_CONFIRM
 * signaux, elle retombe. La carte des changements (scene.c) compare la scène à une image de référence prise
 * pendant la première seconde : elle dit OÙ la scène a changé, sans IA.
 *
 * Terminal (115200 bauds, facultatif) : [+] / [-] seuil ± 5 %   [v] proba en continu   [c] carte   [h] menu
 * Bouton RESET (noir) : redémarrer, nouvelle image de référence.
 */
#include "decision.h"
#include "app_config.h"
#include "main.h"
#include "scene.h"
#include "tof_ai.h"
#include "uart_io.h"

static scene_ref_t ref;                  /* la scène normale, zone par zone */
static uint32_t    ref_left;             /* trames restantes pour la référence */
static tof_frame_t last;                 /* dernière trame, pour la carte */
static alarm_t     alarm;
static uint8_t     threshold = SENT_THRESHOLD;
static int         normal_id = -1;       /* indice de la classe « normal » */
static int         verbose;              /* [v] */
static uint32_t    events, alarm_since;
static uint8_t     alarm_min;

static void put_time(void)
{
    uint32_t s = HAL_GetTick() / 1000u;
    uart_puts("[");
    uart_put_int((int32_t)(s / 60u));
    uart_puts(s % 60u < 10u ? ":0" : ":");
    uart_put_int((int32_t)(s % 60u));
    uart_puts("] ");
}

static void print_menu(void)
{
    uart_puts("\r\n=====================================\r\n");
    uart_puts("  SENTINELLE - modele appris dans le Studio\r\n");
    uart_puts("  (classification normal / anomalie)\r\n");
    uart_puts("=====================================\r\n");
    uart_puts("  [+] / [-] : seuil d'alarme (actuel : ");
    uart_put_int(threshold);
    uart_puts("%)\r\n");
    uart_puts("  [v] proba normal en continu   [c] carte des changements   [h] menu\r\n\r\n");
}

static void print_map(void)
{
    char map[TOF_ZONES];
    int n = scene_ref_diff(&ref, &last, map);
    uart_puts("    Carte des changements (+ apparu/rapproche, - disparu/eloigne) : ");
    uart_put_int(n);
    uart_puts(" zone(s)\r\n");
    for (int y = 0; y < TOF_GRID; y++) {
        uart_puts("      ");
        for (int x = 0; x < TOF_GRID; x++) {
            char cell[3] = { map[y * TOF_GRID + x], ' ', '\0' };
            uart_puts(cell);
        }
        uart_puts("\r\n");
    }
}

/* « proba normal  97% [###################-] » : une barre de 20 cases, '|' marque le seuil. */
static void print_bar(uint8_t sim)
{
    char bar[23];
    bar[0] = '[';
    for (int i = 0; i < 20; i++) {
        bar[1 + i] = (i < sim / 5) ? '#' : (i == threshold / 5 ? '|' : '-');
    }
    bar[21] = ']';
    bar[22] = '\0';
    uart_puts("  proba normal ");
    if (sim < 100) uart_puts(" ");
    if (sim < 10) uart_puts(" ");
    uart_put_int(sim);
    uart_puts("% ");
    uart_puts(bar);
    uart_puts(alarm.active ? "  ALARME\r\n" : "\r\n");
}

void decision_init(void)
{
    normal_id = tof_ai_class_index("normal");
    alarm_init(&alarm, threshold, SENT_CONFIRM);
    scene_ref_reset(&ref);
    ref_left = SENT_REF_FRAMES;          /* la référence : la première seconde */
    print_menu();
    if (normal_id < 0) {
        uart_puts("# ERREUR : pas de classe \"normal\" dans la librairie (garder les noms normal et anomalie)\r\n");
        return;
    }
    put_time();
    uart_puts("SURVEILLANCE ACTIVE (modele NanoEdge appris dans le Studio, rien a apprendre).\r\n");
}

void decision_on_result(int best, const float *probs, int n)
{
    (void)best;
    (void)n;
    if (normal_id < 0) {
        return;
    }
    float p = probs[normal_id] * 100.0f + 0.5f;  /* la probabilité de « normal », en % arrondi */
    uint8_t sim = (uint8_t)((p > 100.0f) ? 100.0f : (p < 0.0f ? 0.0f : p));

    if (verbose) {
        print_bar(sim);
    }
    if (alarm.active && sim < alarm_min) {
        alarm_min = sim;
    }
    switch (alarm_update(&alarm, sim)) {
    case ALARM_RAISED:
        events++;
        alarm_since = HAL_GetTick();
        alarm_min = sim;
        uart_puts("\r\n");
        put_time();
        uart_puts("!!! ALARME #");
        uart_put_int((int32_t)events);
        uart_puts(" : la scene a change (proba normal ");
        uart_put_int(sim);
        uart_puts("%)\r\n");
        print_map();
        uart_puts("    Si c'est normal desormais : recollecter et regenerer la librairie.\r\n");
        break;
    case ALARM_CLEARED:
        put_time();
        uart_puts("Retour a la normale apres ");
        uart_put_int((int32_t)((HAL_GetTick() - alarm_since) / 1000u));
        uart_puts(" s (proba normal mini ");
        uart_put_int(alarm_min);
        uart_puts("%)\r\n");
        break;
    default:
        break;
    }
}

void decision_on_frame(const tof_frame_t *f)
{
    last = *f;
    if (ref_left) {                      /* la première seconde : la scène normale, personne devant */
        scene_ref_add(&ref, f);
        ref_left--;
    }
}

void decision_loop(uint32_t now)
{
    /* LED éteinte : surveillance ; clignote vite : ALARME. */
    HAL_GPIO_WritePin(LD2_GPIO_Port, LD2_Pin, (alarm.active && ((now / 100u) & 1u)) ? GPIO_PIN_SET : GPIO_PIN_RESET);
}

void decision_on_key(int c)
{
    if (c == '+') {
        threshold = (uint8_t)((threshold <= 94) ? threshold + 5 : 99);
    } else if (c == '-') {
        threshold = (uint8_t)((threshold >= 10) ? threshold - 5 : 5);
    } else if (c == 'v' || c == 'V') {
        verbose = !verbose;
        return;
    } else if (c == 'c' || c == 'C') {
        print_map();
        return;
    } else if (c == 'h' || c == 'H' || c == '?') {
        print_menu();
        return;
    } else {
        return;
    }
    alarm.threshold = threshold;
    uart_puts("  seuil = ");
    uart_put_int(threshold);
    uart_puts("%\r\n");
}
