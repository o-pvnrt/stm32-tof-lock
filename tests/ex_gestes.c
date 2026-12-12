/* ex_gestes.c - Le signal.c du parcours (exemples/gestes/) sur le même flux. */
#include <stdio.h>
#include "signal.h"
#include "flux_gestes.h"

static void pousser(const tof_frame_t *f)
{
    int r = signal_push(f);
    if (r == -1) printf("trop bref\n");
    if (r == -2) printf("trop long\n");
    if (r == 1) {
        float s[SIGNAL_LEN];
        signal_get(s);
        printf("geste %d :", signal_last_frames());
        for (int i = 0; i < SIGNAL_LEN; i++) printf(" %.3f", s[i]);
        printf("\n");
    }
}
int main(void) { signal_init(); flux_jouer(pousser); return 0; }
