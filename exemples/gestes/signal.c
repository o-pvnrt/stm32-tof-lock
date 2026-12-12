/**
 * signal.c - Construction du signal NanoEdge : version GESTES (voir signal.h et PARCOURS_GESTES.md)
 *
 * Trois étapes, à chaque trame :
 *   1. LA MAIN : la zone fiable la plus proche est le bout de la main ; on garde les zones à moins de
 *      GEST_DEPTH_WINDOW_MM derrière elle (la main, pas le bras ni le plafond).
 *   2. LES 4 GRANDEURS de la trame : centre x et y de ces zones (0..7), distance moyenne (mm), surface
 *      (nombre de zones). Une main est « présente » si elle occupe au moins SIGNAL_MIN_ZONES zones.
 *   3. LE DÉCOUPAGE : un geste commence quand la main apparaît et finit après GEST_END_ABSENT trames
 *      sans main. Trop court (< GEST_MIN_FRAMES) ou trop long (> GEST_MAX_FRAMES) : ignoré.
 * À la fin d'un geste, ses N trames sont RÉÉCHANTILLONNÉES sur SIGNAL_FRAMES instants (interpolation
 * linéaire) et ramenées à 0..100 : un geste lent et un geste rapide donnent presque le même signal.
 */
#include "signal.h"
#include <stdint.h>
#include <string.h>

typedef struct {
    float x, y;      /* centre de la main, numéros de colonne et de ligne 0..7 */
    float d;         /* distance moyenne, mm                                    */
    float area;      /* surface : nombre de zones de la main, 0..64            */
} feat_t;

enum { ATTENTE, DANS_LE_GESTE, MAIN_POSEE };

static feat_t buf[GEST_MAX_FRAMES];   /* les trames du geste en cours     */
static int    n_buf;                  /* combien                          */
static int    absent;                 /* trames sans main à la suite      */
static int    etat = ATTENTE;
static int    zones;                  /* zones « main » de la dernière trame */
static int    last_frames;            /* durée du dernier geste terminé   */
static float  sig_ready[SIGNAL_LEN];

/* Une zone qui peut appartenir à la main : mesure fiable, entre TOF_MIN_MM et TOF_MAX_MM (exclu). */
static int zone_main(const tof_frame_t *f, int i)
{
    uint8_t s = f->status[i];
    int16_t d = f->distance_mm[i];
    return (s == 5U || s == 6U || s == 9U) && d >= TOF_MIN_MM && d < TOF_MAX_MM;
}

int signal_zone_ok(const tof_frame_t *f, int i)
{
    return zone_main(f, i);
}

/* Étapes 1 et 2 : les 4 grandeurs d'une trame ; retourne le nombre de zones de la main. */
static int features(const tof_frame_t *f, feat_t *out)
{
    int16_t dmin = INT16_MAX;
    for (int i = 0; i < TOF_ZONES; i++) {
        if (zone_main(f, i) && f->distance_mm[i] < dmin) {
            dmin = f->distance_mm[i];
        }
    }
    memset(out, 0, sizeof(*out));
    if (dmin == INT16_MAX) {
        return 0;                                    /* rien dans la fenêtre */
    }
    int n = 0;
    float sx = 0.0f, sy = 0.0f, sd = 0.0f;
    for (int i = 0; i < TOF_ZONES; i++) {
        if (!zone_main(f, i) || f->distance_mm[i] > dmin + GEST_DEPTH_WINDOW_MM) {
            continue;                                /* pas la main : trop loin derrière */
        }
        sx += (float)(i % TOF_GRID);
        sy += (float)(i / TOF_GRID);
        sd += (float)f->distance_mm[i];
        n++;
    }
    out->x = sx / (float)n;
    out->y = sy / (float)n;
    out->d = sd / (float)n;
    out->area = (float)n;
    return n;
}

static float clamp100(float v)
{
    return (v < 0.0f) ? 0.0f : (v > 100.0f ? 100.0f : v);
}

/* Rééchantillonnage des n_buf trames du geste sur SIGNAL_FRAMES instants, valeurs 0..100. */
static void resample(void)
{
    int n = (n_buf > 0) ? n_buf : 1;
    for (int k = 0; k < SIGNAL_FRAMES; k++) {
        float t = (n == 1) ? 0.0f : (float)k * (float)(n - 1) / (float)(SIGNAL_FRAMES - 1);
        int i0 = (int)t;                             /* trame juste avant l'instant k */
        int i1 = (i0 + 1 < n) ? i0 + 1 : i0;         /* trame juste après              */
        float a = t - (float)i0;                     /* position entre les deux (0..1) */
        const feat_t *p = &buf[i0], *q = &buf[i1];
        float x = p->x + a * (q->x - p->x);
        float y = p->y + a * (q->y - p->y);
        float d = p->d + a * (q->d - p->d);
        float s = p->area + a * (q->area - p->area);
        sig_ready[k * SIGNAL_AXES + 0] = clamp100(x * 100.0f / (TOF_GRID - 1));
        sig_ready[k * SIGNAL_AXES + 1] = clamp100(y * 100.0f / (TOF_GRID - 1));
        sig_ready[k * SIGNAL_AXES + 2] = clamp100(d * 100.0f / TOF_MAX_MM);
        sig_ready[k * SIGNAL_AXES + 3] = clamp100(s * 100.0f / TOF_ZONES);
    }
}

void signal_init(void)
{
    n_buf = absent = zones = last_frames = 0;
    etat = ATTENTE;
    memset(sig_ready, 0, sizeof(sig_ready));
}

/* Étape 3 : le découpage, une trame à la fois. */
int signal_push(const tof_frame_t *f)
{
    feat_t ft;
    zones = features(f, &ft);
    int presente = (zones >= SIGNAL_MIN_ZONES);

    switch (etat) {
    case ATTENTE:                                    /* pas de geste en cours */
        if (presente) {
            n_buf = 0;
            absent = 0;
            buf[n_buf++] = ft;
            etat = DANS_LE_GESTE;
        }
        return 0;

    case DANS_LE_GESTE:
        if (presente) {
            absent = 0;
            if (n_buf >= GEST_MAX_FRAMES) {
                etat = MAIN_POSEE;                   /* trop long : on attend que la main parte */
                return -2;
            }
            buf[n_buf++] = ft;
            return 0;
        }
        if (++absent < GEST_END_ABSENT) {
            return 0;                                /* la main a peut-être juste « clignoté » */
        }
        etat = ATTENTE;                              /* la main est partie : fin du geste */
        if (n_buf < GEST_MIN_FRAMES) {
            return -1;                               /* trop bref */
        }
        last_frames = n_buf;
        resample();
        return 1;

    default:                                         /* MAIN_POSEE */
        if (presente) {
            absent = 0;
        } else if (++absent >= GEST_END_ABSENT) {
            etat = ATTENTE;
        }
        return 0;
    }
}

void signal_get(float out[SIGNAL_LEN])
{
    memcpy(out, sig_ready, sizeof(sig_ready));
}

int signal_busy(void)
{
    return etat == DANS_LE_GESTE;
}

int signal_zones(void)
{
    return zones;
}

int signal_last_frames(void)
{
    return last_frames;
}

int signal_hand(const tof_frame_t *f, float *x, float *y, float *d_mm)
{
    feat_t ft;
    int n = features(f, &ft);
    *x = ft.x * 100.0f / (TOF_GRID - 1);
    *y = ft.y * 100.0f / (TOF_GRID - 1);
    *d_mm = ft.d;
    return n;
}
