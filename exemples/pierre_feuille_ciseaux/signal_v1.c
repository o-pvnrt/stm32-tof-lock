/**
 * signal_v1.c - Étape intermédiaire du parcours Pierre-Feuille-Ciseaux (PARCOURS_PFC.md, étape 3) :
 * la MAIN SEULE, sur SIGNAL_FRAMES trames après son arrivée.
 * Chaque zone de la main vaut de 20 (PFC_DEPTH_WINDOW_MM derrière le point le plus proche) à 100 (le
 * point le plus proche) ; une zone qui n'est pas la main vaut 0. Pas encore de recentrage : la même main,
 * un peu plus à gauche, donne un signal différent. C'est ce que corrige la version finale (signal.c).
 * À copier sous le nom Src/signal.c.
 */
#include "signal.h"
#include <stdint.h>
#include <string.h>

static float sig_buf[SIGNAL_LEN];
static float sig_ready[SIGNAL_LEN];
static int   frames;
static int   zones;

int signal_zone_ok(const tof_frame_t *f, int i)
{
    uint8_t s = f->status[i];
    int16_t d = f->distance_mm[i];
    return (s == 5U || s == 6U || s == 9U) && d >= TOF_MIN_MM && d < TOF_MAX_MM;
}

/* La main d'une trame : 64 valeurs 0 (pas la main) ou 20..100 (100 = le plus proche). */
static int hand_image(const tof_frame_t *f, float out[TOF_ZONES])
{
    int16_t dmin = INT16_MAX;
    for (int i = 0; i < TOF_ZONES; i++) {
        if (signal_zone_ok(f, i) && f->distance_mm[i] < dmin) {
            dmin = f->distance_mm[i];
        }
    }
    int n = 0;
    for (int i = 0; i < TOF_ZONES; i++) {
        out[i] = 0.0f;
        if (dmin == INT16_MAX || !signal_zone_ok(f, i)) {
            continue;
        }
        int rel = f->distance_mm[i] - dmin;              /* mm derrière le point le plus proche */
        if (rel > PFC_DEPTH_WINDOW_MM) {
            continue;                                    /* trop loin derrière : le bras, le fond */
        }
        out[i] = 20.0f + 80.0f * (1.0f - (float)rel / (float)PFC_DEPTH_WINDOW_MM);
        n++;
    }
    return n;
}

void signal_init(void)
{
    memset(sig_buf, 0, sizeof(sig_buf));
    memset(sig_ready, 0, sizeof(sig_ready));
    frames = zones = 0;
}

int signal_push(const tof_frame_t *f)
{
    float img[TOF_ZONES];
    zones = hand_image(f, img);
    if (frames == 0 && zones < SIGNAL_MIN_ZONES) {
        return 0;                                        /* on attend la main */
    }
    memcpy(&sig_buf[frames * TOF_ZONES], img, sizeof(img));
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
    return frames > 0;
}

int signal_zones(void)
{
    return zones;
}
