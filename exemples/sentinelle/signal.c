/**
 * signal.c - Construction du signal NanoEdge : version SENTINELLE (PARCOURS_SENTINELLE.md, étape 4)
 *
 * On surveille TOUTE LA SCÈNE, en continu : pas de déclenchement, pas de main à isoler.
 *   - chaque zone vaut 100 x distance / TOF_MAX_MM (1 unité = 20 mm avec 2000 mm) ; une zone sans mesure
 *     fiable vaut 100 (« loin »), voir scene_zone_mm() dans scene.c ;
 *   - SIGNAL_FRAMES trames consécutives forment un signal, puis on repart à zéro (fenêtres disjointes) :
 *     un signal toutes les 8 trames, soit environ 2 par seconde, même quand rien ne bouge.
 */
#include "signal.h"
#include "scene.h"
#include <string.h>

static float sig_buf[SIGNAL_LEN];     /* signal en cours de construction */
static float sig_ready[SIGNAL_LEN];   /* dernier signal complet          */
static int   frames;                  /* trames déjà rangées             */
static int   zones;                   /* zones mesurées (dernière trame) */

int signal_zone_ok(const tof_frame_t *f, int i)
{
    uint8_t s = f->status[i];
    return (s == 5U || s == 6U || s == 9U) && f->distance_mm[i] > 0;
}

void signal_init(void)
{
    memset(sig_buf, 0, sizeof(sig_buf));
    memset(sig_ready, 0, sizeof(sig_ready));
    frames = zones = 0;
}

int signal_push(const tof_frame_t *f)
{
    float *dst = &sig_buf[frames * TOF_ZONES];
    zones = 0;
    for (int i = 0; i < TOF_ZONES; i++) {
        dst[i] = 100.0f * (float)scene_zone_mm(f->distance_mm[i], f->status[i]) / (float)TOF_MAX_MM;
        zones += signal_zone_ok(f, i);
    }
    if (++frames < SIGNAL_FRAMES) {
        return 0;
    }
    memcpy(sig_ready, sig_buf, sizeof(sig_ready));
    frames = 0;
    return 1;
}

void signal_get(float out[SIGNAL_LEN])
{
    memcpy(out, sig_ready, sizeof(sig_ready));
}

int signal_busy(void)
{
    return frames >= SIGNAL_FRAMES / 2;   /* en collecte, la LED clignote au rythme des signaux */
}

int signal_zones(void)
{
    return zones;
}
