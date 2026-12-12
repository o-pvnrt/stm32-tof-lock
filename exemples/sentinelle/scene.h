/**
 * scene.h - Sentinelle : les outils de la scène, sans IA (PARCOURS_SENTINELLE.md, étapes 4 et 7)
 *
 *  - scene_zone_mm() : la distance « propre » d'une zone (une zone sans mesure fiable = « loin ») ;
 *  - la RÉFÉRENCE : moyenne et écart-type de chaque zone, appris sur la scène normale au démarrage,
 *    puis la CARTE DES CHANGEMENTS qui montre où la scène diffère de la référence ('+' apparu, '-' disparu) ;
 *  - l'ALARME AVEC HYSTÉRÉSIS : il faut `confirm` signaux anormaux d'affilée pour la lever, et autant de
 *    signaux normaux pour la retirer.
 */
#ifndef SCENE_H
#define SCENE_H

#include <stdint.h>
#include "app_config.h"
#include "tof_frame.h"

/* Distance d'une zone, 0..TOF_MAX_MM ; statut non fiable ou pas de cible = TOF_MAX_MM (« loin »). */
int16_t scene_zone_mm(int16_t distance_mm, uint8_t status);

/* --- référence de la scène, zone par zone (moyenne et écart-type, méthode de Welford) --- */
typedef struct {
    uint32_t n;                  /* trames apprises */
    float    mean[TOF_ZONES];    /* moyenne de chaque zone, mm */
    float    m2[TOF_ZONES];      /* somme des carrés des écarts : écart-type = sqrt(m2 / (n - 1)) */
} scene_ref_t;

void scene_ref_reset(scene_ref_t *r);
void scene_ref_add(scene_ref_t *r, const tof_frame_t *f);
/* Remplit map[64] avec '.', '+' ou '-' ; retourne le nombre de zones changées. */
int  scene_ref_diff(const scene_ref_t *r, const tof_frame_t *f, char map[TOF_ZONES]);

/* --- alarme avec hystérésis --- */
typedef enum { ALARM_NONE = 0, ALARM_RAISED, ALARM_CLEARED } alarm_event_t;

typedef struct {
    uint8_t threshold;   /* similarité < threshold => signal anormal */
    uint8_t confirm;     /* signaux d'affilée pour changer d'état    */
    uint8_t streak;      /* signaux d'affilée qui contredisent l'état actuel */
    uint8_t active;      /* 1 = alarme levée */
} alarm_t;

void          alarm_init(alarm_t *a, uint8_t threshold, uint8_t confirm);
alarm_event_t alarm_update(alarm_t *a, uint8_t similarity);

#endif /* SCENE_H */
