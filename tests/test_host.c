/**
 * test_host.c - Tests sur PC du code portable du gabarit ToF (Src/signal.c)
 *
 *   make test
 * Si vous modifiez Src/signal.c, adaptez ces tests : ils décrivent le comportement attendu.
 */
#include <stdio.h>
#include <string.h>
#include "signal.h"

static int failures, checks;
#define CHECK(cond, msg) do { checks++; if (cond) printf("  ok    : %s\n", msg); \
                              else { failures++; printf("  ECHEC : %s\n", msg); } } while (0)

/* Trame vide : aucune cible (comme tof_sensor.c : distance 0, statut 255). */
static void empty(tof_frame_t *f)
{
    for (int i = 0; i < TOF_ZONES; i++) {
        f->distance_mm[i] = 0;
        f->status[i] = 255;
    }
}

/* Objet carré de côté w zones, à la distance d (mm), coin en (x0, y0). */
static void object(tof_frame_t *f, int x0, int y0, int w, int d)
{
    empty(f);
    for (int y = y0; y < y0 + w && y < TOF_GRID; y++) {
        for (int x = x0; x < x0 + w && x < TOF_GRID; x++) {
            f->distance_mm[y * TOF_GRID + x] = (int16_t)d;
            f->status[y * TOF_GRID + x] = 5;
        }
    }
}

int main(void)
{
    tof_frame_t f;
    float sig[SIGNAL_LEN];

    printf("[declenchement]\n");
    signal_init();
    empty(&f);
    int ready = 0;
    for (int k = 0; k < 20; k++) ready |= signal_push(&f);
    CHECK(!ready && !signal_busy() && signal_zones() == 0, "rien devant le capteur : pas de signal");
    object(&f, 0, 0, 1, 200);                          /* 1 zone < SIGNAL_MIN_ZONES */
    for (int k = 0; k < 20; k++) ready |= signal_push(&f);
    CHECK(!ready && signal_zones() == 1, "moins de SIGNAL_MIN_ZONES zones : pas de signal");
    object(&f, 2, 2, 2, TOF_MAX_MM + 100);             /* objet au-delà de la fenêtre */
    for (int k = 0; k < 20; k++) ready |= signal_push(&f);
    CHECK(!ready, "objet au-delà de TOF_MAX_MM : ignoré (fond)");

    printf("[signal]\n");
    signal_init();
    int pushes = 0;
    object(&f, 2, 3, 3, 200);
    do { ready = signal_push(&f); pushes++; } while (!ready && pushes < 100);
    CHECK(ready && pushes == SIGNAL_FRAMES, "cible vue : signal prêt après SIGNAL_FRAMES trames");
    signal_get(sig);
    int i_obj = 3 * TOF_GRID + 2;
    CHECK(sig[i_obj] == 100.0f * 200 / TOF_MAX_MM && sig[0] == 100.0f,
          "zone de l'objet : distance x 100 / TOF_MAX_MM ; zone vide : 100 (fond)");
    CHECK(sig[(SIGNAL_FRAMES - 1) * TOF_ZONES + i_obj] == sig[i_obj], "trames rangées l'une après l'autre");
    int in_range = 1;
    for (int i = 0; i < SIGNAL_LEN; i++) in_range &= (sig[i] >= 0.0f && sig[i] <= 100.0f);
    CHECK(in_range, "toutes les valeurs entre 0 et 100");

    /* L'objet disparaît en cours de signal : les trames suivantes sont gardées (comme l'exemple ST). */
    signal_init();
    object(&f, 2, 3, 3, 200);
    signal_push(&f);
    CHECK(signal_busy(), "signal commencé : signal_busy() = 1 (LED allumée)");
    empty(&f);
    pushes = 1;
    do { ready = signal_push(&f); pushes++; } while (!ready && pushes < 100);
    signal_get(sig);
    CHECK(ready && pushes == SIGNAL_FRAMES && sig[TOF_ZONES + i_obj] == 100.0f,
          "une fois déclenché, le signal se complète même si l'objet disparaît");

    printf("[validite des zones]\n");
    object(&f, 0, 0, 2, 200);
    f.status[0] = 4;                                   /* statut non valide */
    f.distance_mm[1] = TOF_MIN_MM - 1;                 /* trop près */
    CHECK(!signal_zone_ok(&f, 0) && !signal_zone_ok(&f, 1) && signal_zone_ok(&f, TOF_GRID),
          "signal_zone_ok : statut 5/6/9 et distance entre TOF_MIN_MM et TOF_MAX_MM");

    printf("\n%s (%d verification(s), %d echec(s))\n",
           failures ? "DES TESTS ECHOUENT" : "TOUS LES TESTS PASSENT", checks, failures);
    return failures ? 1 : 0;
}
