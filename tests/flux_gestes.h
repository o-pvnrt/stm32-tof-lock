/* flux_gestes.h - Flux de trames simulées, pour essayer les exemples (make exemples) :
 * des gestes de durées variées (dont trop brefs et trop longs), des trous dans la main, du bruit, le plafond. */
#include <stdlib.h>
#include <math.h>
#include "tof_frame.h"

static unsigned flux_rng = 12345u;
static int flux_rand(int n) { flux_rng = flux_rng * 1103515245u + 12345u; return (int)((flux_rng >> 16) % (unsigned)n); }

static void flux_fond(tof_frame_t *f)
{
    for (int i = 0; i < 64; i++) {
        f->distance_mm[i] = (int16_t)(900 + flux_rand(40));      /* plafond, hors de la fenêtre */
        f->status[i] = (uint8_t)(flux_rand(10) ? 5 : 255);
    }
}

/* Trame k d'un passage de n trames, de type g (0..4) ; trou = 1 : la main n'est pas vue. */
static void flux_main(tof_frame_t *f, int g, int k, int n, int trou)
{
    flux_fond(f);
    if (trou) return;
    float t = (n > 1) ? (float)k / (float)(n - 1) : 0.0f;
    float cx = 3.5f, cy = 3.5f, d = 150.0f + 10.0f * (float)flux_rand(8);
    if (g == 0) cx = -1.0f + 9.0f * t;
    if (g == 1) cx = 8.0f - 9.0f * t;
    if (g == 2) cy = -1.0f + 9.0f * t;
    if (g == 3) cy = 8.0f - 9.0f * t;
    if (g == 4) d = 320.0f - 200.0f * sinf(3.14159f * t);
    for (int y = 0; y < 8; y++) {
        for (int x = 0; x < 8; x++) {
            if (fabsf((float)x - cx) <= 1.6f && fabsf((float)y - cy) <= 1.6f) {
                int i = y * 8 + x;
                f->distance_mm[i] = (int16_t)(d + (float)flux_rand(30));
                f->status[i] = (uint8_t)(flux_rand(12) ? 5 : (flux_rand(2) ? 6 : 4));
            }
        }
    }
    if (flux_rand(6) == 0) {                                     /* le bras, plus loin derrière */
        int i = 7 * 8 + flux_rand(8);
        f->distance_mm[i] = (int16_t)(d + 200.0f);
        f->status[i] = 5;
    }
}

/* Appelle pousser(trame) pour tout le flux : 300 passages, avec des silences entre eux. */
static void flux_jouer(void (*pousser)(const tof_frame_t *))
{
    tof_frame_t f;
    for (int p = 0; p < 300; p++) {
        int n = (p % 17 == 0) ? 1 : (p % 23 == 0) ? 60 : 2 + flux_rand(25);   /* trop bref, trop long, normal */
        int g = flux_rand(5);
        for (int k = 0; k < n; k++) {
            flux_main(&f, g, k, n, flux_rand(9) == 0);                     /* parfois un trou */
            pousser(&f);
        }
        for (int k = 0, s = 1 + flux_rand(6); k < s; k++) {
            flux_fond(&f);
            pousser(&f);
        }
    }
}
