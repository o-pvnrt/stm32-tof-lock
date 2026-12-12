/**
 * signal.h - Construction du signal NanoEdge : version GESTES (parcours PARCOURS_GESTES.md)
 *
 * Un geste = un passage de la main au-dessus du capteur, de son entrée dans le champ à sa sortie.
 * Chaque trame est résumée en 4 grandeurs (centre x, y, distance, surface de la main) ; à la sortie
 * de la main, le geste est rééchantillonné sur SIGNAL_FRAMES instants : 32 x 4 = 128 valeurs.
 *
 * Code portable (aucune dépendance au matériel) : testé sur PC (tests/, make exemples).
 */
#ifndef SIGNAL_H
#define SIGNAL_H

#include "tof_frame.h"

void signal_init(void);

/* Ajoute une trame. Retourne 1 quand un geste est terminé (signal prêt), 0 sinon,
 * -1 si le passage était trop bref, -2 s'il était trop long (main posée). */
int signal_push(const tof_frame_t *f);

/* Copie le signal du dernier geste : SIGNAL_LEN valeurs entre 0 et 100. */
void signal_get(float out[SIGNAL_LEN]);

/* 1 pendant un geste (allume la LED LD2 en collecte). */
int signal_busy(void);

/* Nombre de zones « main » à la dernière trame (messages d'attente). */
int signal_zones(void);

/* Nombre de trames du dernier geste terminé (sa durée : 15 trames = 1 s). */
int signal_last_frames(void);

/* La main dans une trame : centre x, y (0..100), distance (mm). Retourne le nombre de zones « main »
 * (0 = pas de main). Sert à envoyer la position de la main au PC (decision_on_frame). */
int signal_hand(const tof_frame_t *f, float *x, float *y, float *d_mm);

/* Outil : la zone i a-t-elle une mesure fiable (statut 5, 6, 9) entre TOF_MIN_MM et TOF_MAX_MM ? */
int signal_zone_ok(const tof_frame_t *f, int i);

#endif /* SIGNAL_H */
