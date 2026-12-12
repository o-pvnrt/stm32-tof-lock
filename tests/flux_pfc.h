/* flux_pfc.h - Flux de trames simulées pour Pierre-Feuille-Ciseaux, pour essayer les exemples (make exemples) : des mains pierre / feuille / ciseaux immobiles, à des positions et des hauteurs
 * variées, pendant des durées variées, avec des trous, du bruit, l'avant-bras et le plafond.
 * À inclure après la définition de tof_frame_t. */
#include <stdlib.h>

static unsigned pfc_rng = 4242u;
static int pfc_rand(int n) { pfc_rng = pfc_rng * 1103515245u + 12345u; return (int)((pfc_rng >> 16) % (unsigned)n); }

static void pfc_fond(tof_frame_t *f)
{
    for (int i = 0; i < 64; i++) {
        f->distance_mm[i] = (int16_t)(600 + pfc_rand(40));       /* plafond, hors de la fenêtre */
        f->status[i] = (uint8_t)(pfc_rand(10) ? 5 : 255);
    }
}

/* Une main de forme g (0 pierre, 1 feuille, 2 ciseaux), décalée de (ox, oy) zones, à d mm. */
static void pfc_main(tof_frame_t *f, int g, int ox, int oy, int d, int trou)
{
    static const char *const FORME[3][8] = {
        { "........", "........", "..XXX...", ".XXXXX..", ".XXXXX..", "..XXX...", "........", "........" },
        { ".X.X.X..", ".X.X.X..", ".XXXXX..", ".XXXXX.X", ".XXXXXX.", "..XXXX..", "........", "........" },
        { ".X..X...", ".X..X...", "..XX....", "..XXX...", ".XXXX...", "..XXX...", "........", "........" },
    };
    pfc_fond(f);
    if (trou) return;
    for (int y = 0; y < 8; y++) {
        for (int x = 0; x < 8; x++) {
            int sx = x - ox, sy = y - oy;
            if (sx < 0 || sx > 7 || sy < 0 || sy > 7 || FORME[g][sy][sx] != 'X') continue;
            int i = y * 8 + x;
            f->distance_mm[i] = (int16_t)(d + 4 * sy + pfc_rand(25));   /* les doigts un peu plus loin */
            f->status[i] = (uint8_t)(pfc_rand(14) ? 5 : (pfc_rand(2) ? 9 : 4));
        }
    }
    for (int x = 1; x < 6; x++) {                                    /* l'avant-bras, en bas, plus loin */
        if (pfc_rand(3) == 0) {
            int i = 7 * 8 + x;
            f->distance_mm[i] = (int16_t)(d + 60 + pfc_rand(120));
            f->status[i] = 5;
        }
    }
}

/* Appelle pousser(trame) pour tout le flux : 240 mains montrées, avec des silences entre elles. */
static void flux_jouer(void (*pousser)(const tof_frame_t *))
{
    tof_frame_t f;
    for (int p = 0; p < 240; p++) {
        int g = pfc_rand(3), n = 3 + pfc_rand(40);
        int ox = pfc_rand(5) - 2, oy = pfc_rand(5) - 2, d = 60 + pfc_rand(120);
        for (int k = 0; k < n; k++) {
            if (pfc_rand(9) == 0) ox += pfc_rand(3) - 1;             /* la main bouge un peu */
            pfc_main(&f, g, ox, oy, d + pfc_rand(10), pfc_rand(15) == 0);
            pousser(&f);
        }
        for (int k = pfc_rand(6); k > 0; k--) {
            pfc_fond(&f);
            pousser(&f);
        }
    }
}
