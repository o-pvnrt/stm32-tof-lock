/* ex_sentinelle.c - Le signal.c et le scene.c du parcours Sentinelle (exemples/sentinelle/) sur le flux. */
#include <stdio.h>
#include "signal.h"
#include "scene.h"
#include "flux_sentinelle.h"

static scene_ref_t ref;
static alarm_t alarm;
static int nf;
static void pousser(const tof_frame_t *f)
{
    float s[SIGNAL_LEN];
    char map[TOF_ZONES];
    if (nf++ < SENT_REF_FRAMES) scene_ref_add(&ref, f);
    if (signal_push(f) > 0) {
        signal_get(s);
        printf("signal :");
        for (int i = 0; i < SIGNAL_LEN; i++) printf(" %.3f", s[i]);
        int n = scene_ref_diff(&ref, f, map);
        uint8_t sim = (uint8_t)(n > 20 ? 5 : 100 - 4 * n);
        printf("\ncarte %d %.64s alarme %d\n", n, map, (int)alarm_update(&alarm, sim));
    }
}
int main(void) { signal_init(); scene_ref_reset(&ref); alarm_init(&alarm, SENT_THRESHOLD, SENT_CONFIRM); flux_jouer(pousser); return 0; }
