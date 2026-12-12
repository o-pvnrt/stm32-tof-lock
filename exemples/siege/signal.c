/**
 * signal.c - Construction du signal NanoEdge : version SIÈGE (libre ou occupé)
 *
 * Comme la Sentinelle : on regarde TOUTE LA SCÈNE (le siège et ce qu'il y a autour), en continu, sans
 * déclenchement, puisqu'un siège libre est justement une scène où rien n'arrive.
 *   - chaque zone vaut 100 x distance / TOF_MAX_MM (1 unité = 20 mm avec 2000 mm) ; une zone sans mesure
 *     fiable vaut 100 (« loin ») : c'est stable d'une trame à l'autre, une valeur au hasard ne le serait pas ;
 *   - SIGNAL_FRAMES trames consécutives forment un signal, puis on repart à zéro (fenêtres disjointes) :
 *     un signal toutes les 8 trames, soit 1 par seconde (TOF_FREQ_HZ 8), que le siège soit libre ou occupé.
 */
#include "signal.h"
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

/* Distance « propre » d'une zone, 0..TOF_MAX_MM : mesure non fiable ou trop loin = TOF_MAX_MM (« loin »). */
static int16_t zone_mm(const tof_frame_t *f, int i)
{
    if (!signal_zone_ok(f, i)) {
        return TOF_MAX_MM;
    }
    return (f->distance_mm[i] > TOF_MAX_MM) ? (int16_t)TOF_MAX_MM : f->distance_mm[i];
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
        dst[i] = 100.0f * (float)zone_mm(f, i) / (float)TOF_MAX_MM;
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
