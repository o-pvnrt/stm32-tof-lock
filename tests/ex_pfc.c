/* ex_pfc.c - Le signal.c du parcours Pierre-Feuille-Ciseaux (exemples/pierre_feuille_ciseaux/) sur le flux. */
#include <stdio.h>
#include "signal.h"
#include "flux_pfc.h"

static void pousser(const tof_frame_t *f)
{
    float s[SIGNAL_LEN];
    if (signal_push(f) > 0) {
        signal_get(s);
        printf("signal %d :", signal_zones());
        for (int i = 0; i < SIGNAL_LEN; i++) printf(" %.3f", s[i]);
        printf("\n");
    }
}
int main(void) { signal_init(); flux_jouer(pousser); return 0; }
