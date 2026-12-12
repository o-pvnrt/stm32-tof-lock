/**
 * signal_v1.c - Étape intermédiaire du parcours Gestes (PARCOURS_GESTES.md, étape 3) :
 * les 4 grandeurs de chaque trame, sur SIGNAL_FRAMES trames FIXES après l'arrivée de la main.
 * Pas encore de découpage ni de rééchantillonnage : un geste lent est coupé, un geste rapide est
 * entouré de trames vides. C'est le défaut que corrige la version finale (signal.c).
 * À copier sous le nom Src/signal.c ; même signal.h que la version finale.
 */
#include "signal.h"
#include <string.h>

static float sig_buf[SIGNAL_LEN];
static float sig_ready[SIGNAL_LEN];
static int   frames;                 /* instants déjà rangés */
static int   zones;

int signal_zone_ok(const tof_frame_t *f, int i)
{
    uint8_t s = f->status[i];
    int16_t d = f->distance_mm[i];
    return (s == 5U || s == 6U || s == 9U) && d >= TOF_MIN_MM && d < TOF_MAX_MM;
}

int signal_hand(const tof_frame_t *f, float *x, float *y, float *d_mm)
{
    int n = 0;
    float sx = 0.0f, sy = 0.0f, sd = 0.0f;
    for (int i = 0; i < TOF_ZONES; i++) {
        if (signal_zone_ok(f, i)) {
            n++;
            sx += (float)(i % TOF_GRID);
            sy += (float)(i / TOF_GRID);
            sd += (float)f->distance_mm[i];
        }
    }
    *x = n ? sx / (float)n * 100.0f / (TOF_GRID - 1) : 50.0f;
    *y = n ? sy / (float)n * 100.0f / (TOF_GRID - 1) : 50.0f;
    *d_mm = n ? sd / (float)n : (float)TOF_MAX_MM;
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
    float x, y, d;
    zones = signal_hand(f, &x, &y, &d);
    if (frames == 0 && zones < SIGNAL_MIN_ZONES) {
        return 0;                                    /* on attend la main */
    }
    float *dst = &sig_buf[frames * SIGNAL_AXES];     /* 4 valeurs par instant, 0..100 */
    dst[0] = x;
    dst[1] = y;
    dst[2] = d * 100.0f / (float)TOF_MAX_MM;
    dst[3] = (float)zones * 100.0f / (float)TOF_ZONES;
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

int signal_last_frames(void)
{
    return SIGNAL_FRAMES;
}
