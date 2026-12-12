/* flux_sentinelle.h - Flux de trames simulées pour la Sentinelle, pour essayer les exemples (make exemples) : une pièce (mur, bureau, objets, zones sans cible ou trop loin), du bruit,
 * des passages devant le capteur, un objet retiré puis remis. À inclure après la définition de tof_frame_t.
 * Pour chaque trame, on appelle aussi pousser() avec une « similarité » tirée du flux, pour comparer
 * l'alarme et la carte des changements. */
#include <stdlib.h>

static unsigned sen_rng = 777u;
static int sen_rand(int n) { sen_rng = sen_rng * 1103515245u + 12345u; return (int)((sen_rng >> 16) % (unsigned)n); }

/* La scène : objet = 1 présent ; passage = colonne de la personne (-1 : personne). */
static void sen_scene(tof_frame_t *f, int objet, int passage)
{
    for (int y = 0; y < 8; y++) {
        for (int x = 0; x < 8; x++) {
            int i = y * 8 + x;
            int d = 1300 + 40 * x;                                       /* le mur, un peu en biais */
            if (y >= 5) d = 600 + 60 * (7 - y);                           /* le bureau, en bas */
            if (objet && y >= 3 && y <= 5 && x >= 5 && x <= 6) d = 450;   /* un objet sur le bureau */
            if (x == 0 && y < 3) d = 2500;                                /* trop loin : écrêté */
            if (passage >= 0 && (x == passage || x == passage + 1)) d = 300;
            f->distance_mm[i] = (int16_t)(d + sen_rand(41) - 20);
            int r = sen_rand(20);
            f->status[i] = (uint8_t)(r == 0 ? 255 : (r == 1 ? 4 : (r == 2 ? 6 : (r == 3 ? 9 : 5))));
            if (r == 4) f->distance_mm[i] = 0;                            /* mesure nulle */
        }
    }
}

static void flux_jouer(void (*pousser)(const tof_frame_t *))
{
    tof_frame_t f;
    for (int k = 0; k < 3000; k++) {
        int objet = !(k >= 1200 && k < 1700);                             /* l'objet est retiré un moment */
        int passage = -1;
        if ((k % 400) >= 300 && (k % 400) < 330) passage = ((k % 400) - 300) / 4;   /* quelqu'un passe */
        sen_scene(&f, objet, passage);
        pousser(&f);
    }
}
