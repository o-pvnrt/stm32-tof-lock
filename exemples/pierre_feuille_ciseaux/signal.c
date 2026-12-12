/**
 * signal.c - Construction du signal NanoEdge : version PIERRE-FEUILLE-CISEAUX (PARCOURS_PFC.md, étape 4)
 *
 * À chaque trame :
 *   1. LA MAIN SEULE : la zone fiable la plus proche est le sommet de la main ; on garde les zones à moins
 *      de PFC_DEPTH_WINDOW_MM derrière elle, codées de 20 (le plus loin) à 100 (le plus proche) ; les autres
 *      valent 0 (le fond, l'avant-bras).
 *   2. LE RECENTRAGE : la main est déplacée (de PFC_MAX_SHIFT zones au plus) pour que son centre tombe au
 *      milieu de la grille : la même main, un peu à gauche ou à droite, donne le même signal.
 *   3. LA FENÊTRE GLISSANTE : les SIGNAL_FRAMES dernières trames forment le signal (8 x 64 = 512 valeurs).
 *      Tant que la main reste là, un nouveau signal est prêt à chaque trame en reconnaissance (15 par
 *      seconde, autant de votes), et toutes les PFC_EVERY trames en collecte (l'envoi de 512 valeurs à
 *      115200 bauds prend 2 à 3 trames). Si la main disparaît, on recommence à zéro.
 */
#include "signal.h"
#include <stdint.h>
#include <string.h>

#if APP_MODE == APP_MODE_NANOEDGE
#define EVERY 1                                  /* reconnaissance : un signal par trame */
#else
#define EVERY PFC_EVERY                          /* collecte : un signal toutes les PFC_EVERY trames */
#endif

static float frames[SIGNAL_FRAMES][TOF_ZONES];   /* les dernières trames (tampon circulaire) */
static int   head;                               /* prochaine case à écrire                  */
static int   count;                              /* trames de la main empilées               */
static int   since = EVERY;                      /* trames depuis le dernier signal          */
static int   zones;                              /* zones de la main, dernière trame         */
static float sig_ready[SIGNAL_LEN];

int signal_zone_ok(const tof_frame_t *f, int i)
{
    uint8_t s = f->status[i];
    int16_t d = f->distance_mm[i];
    return (s == 5U || s == 6U || s == 9U) && d >= TOF_MIN_MM && d < TOF_MAX_MM;
}

/* Étape 2 : déplace l'image pour amener le centre de la main au milieu de la grille. */
static void recenter(float img[TOF_ZONES])
{
    float sum = 0.0f, sx = 0.0f, sy = 0.0f;
    for (int y = 0; y < TOF_GRID; y++) {
        for (int x = 0; x < TOF_GRID; x++) {
            float v = img[y * TOF_GRID + x];             /* centre « pondéré » : le plus proche compte plus */
            sum += v;
            sx += v * (float)x;
            sy += v * (float)y;
        }
    }
    if (sum <= 0.0f) {
        return;
    }
    const float c = (TOF_GRID - 1) * 0.5f;              /* milieu de la grille : 3,5 */
    float fx = c - sx / sum, fy = c - sy / sum;         /* décalage à appliquer      */
    int dx = (int)(fx >= 0.0f ? fx + 0.5f : fx - 0.5f); /* arrondi au plus proche    */
    int dy = (int)(fy >= 0.0f ? fy + 0.5f : fy - 0.5f);
    if (dx > PFC_MAX_SHIFT) dx = PFC_MAX_SHIFT;
    if (dx < -PFC_MAX_SHIFT) dx = -PFC_MAX_SHIFT;
    if (dy > PFC_MAX_SHIFT) dy = PFC_MAX_SHIFT;
    if (dy < -PFC_MAX_SHIFT) dy = -PFC_MAX_SHIFT;
    if (dx == 0 && dy == 0) {
        return;
    }
    float tmp[TOF_ZONES];
    memset(tmp, 0, sizeof(tmp));
    for (int y = 0; y < TOF_GRID; y++) {
        int ny = y + dy;
        if (ny < 0 || ny >= TOF_GRID) continue;
        for (int x = 0; x < TOF_GRID; x++) {
            int nx = x + dx;
            if (nx < 0 || nx >= TOF_GRID) continue;
            tmp[ny * TOF_GRID + nx] = img[y * TOF_GRID + x];
        }
    }
    memcpy(img, tmp, sizeof(tmp));
}

/* Étape 1 (+ 2) : la main d'une trame, 64 valeurs ; retourne le nombre de zones de la main. */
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
        int rel = f->distance_mm[i] - dmin;
        if (rel > PFC_DEPTH_WINDOW_MM) {
            continue;
        }
        out[i] = 20.0f + 80.0f * (1.0f - (float)rel / (float)PFC_DEPTH_WINDOW_MM);
        n++;
    }
#if PFC_RECENTER
    if (n >= SIGNAL_MIN_ZONES) {
        recenter(out);
    }
#endif
    return n;
}

void signal_init(void)
{
    memset(frames, 0, sizeof(frames));
    memset(sig_ready, 0, sizeof(sig_ready));
    head = count = zones = 0;
    since = EVERY;
}

/* Étape 3 : la fenêtre glissante. */
int signal_push(const tof_frame_t *f)
{
    float img[TOF_ZONES];
    zones = hand_image(f, img);
    if (since < EVERY) {
        since++;
    }
    if (zones < SIGNAL_MIN_ZONES) {
        count = head = 0;                                /* plus de main : on recommence */
        return 0;
    }
    memcpy(frames[head], img, sizeof(img));
    head = (head + 1) % SIGNAL_FRAMES;
    if (count < SIGNAL_FRAMES) {
        count++;
    }
    if (count < SIGNAL_FRAMES || since < EVERY) {
        return 0;
    }
    for (int k = 0; k < SIGNAL_FRAMES; k++) {           /* de la plus ancienne à la plus récente */
        memcpy(&sig_ready[k * TOF_ZONES], frames[(head + k) % SIGNAL_FRAMES], sizeof(frames[0]));
    }
    since = 0;
    return 1;
}

void signal_get(float out[SIGNAL_LEN])
{
    memcpy(out, sig_ready, sizeof(sig_ready));
}

int signal_busy(void)
{
    return zones >= SIGNAL_MIN_ZONES;                    /* LED allumée tant que la main est vue */
}

int signal_zones(void)
{
    return zones;
}
