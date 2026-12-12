/**
 * scene.c - Sentinelle : les outils de la scène, sans IA (voir scene.h)
 */
#include "scene.h"
#include <math.h>
#include <string.h>

int16_t scene_zone_mm(int16_t d, uint8_t status)
{
    /* 5 = valide ; 6, 9 = valides avec avertissement. Le reste (dont 255 = pas de cible) est pris pour
     * « loin » : c'est stable d'une trame à l'autre, alors qu'une valeur au hasard ne le serait pas. */
    if (!(status == 5U || status == 6U || status == 9U) || d <= 0) {
        return TOF_MAX_MM;
    }
    return (d > TOF_MAX_MM) ? (int16_t)TOF_MAX_MM : d;
}

void scene_ref_reset(scene_ref_t *r)
{
    memset(r, 0, sizeof(*r));
}

void scene_ref_add(scene_ref_t *r, const tof_frame_t *f)
{
    r->n++;
    for (int i = 0; i < TOF_ZONES; i++) {
        float x = (float)scene_zone_mm(f->distance_mm[i], f->status[i]);
        float delta = x - r->mean[i];
        r->mean[i] += delta / (float)r->n;            /* moyenne mise à jour trame après trame */
        r->m2[i] += delta * (x - r->mean[i]);
    }
}

int scene_ref_diff(const scene_ref_t *r, const tof_frame_t *f, char map[TOF_ZONES])
{
    int changed = 0;
    for (int i = 0; i < TOF_ZONES; i++) {
        map[i] = '.';
        if (r->n < 2) {
            continue;
        }
        float sd = sqrtf(r->m2[i] / (float)(r->n - 1));   /* écart-type : le bruit de cette zone */
        float tol = SENT_MAP_SIGMAS * sd;
        if (tol < (float)SENT_MAP_MIN_MM) {
            tol = (float)SENT_MAP_MIN_MM;
        }
        float diff = (float)scene_zone_mm(f->distance_mm[i], f->status[i]) - r->mean[i];
        if (diff < -tol) {
            map[i] = '+';                                 /* plus proche : quelque chose est apparu */
            changed++;
        } else if (diff > tol) {
            map[i] = '-';                                 /* plus loin : quelque chose a disparu */
            changed++;
        }
    }
    return changed;
}

void alarm_init(alarm_t *a, uint8_t threshold, uint8_t confirm)
{
    a->threshold = threshold;
    a->confirm = confirm ? confirm : 1U;
    a->streak = 0;
    a->active = 0;
}

alarm_event_t alarm_update(alarm_t *a, uint8_t similarity)
{
    int abnormal = similarity < a->threshold;
    if (abnormal != (int)a->active) {                     /* ce signal contredit l'état actuel */
        if (++a->streak >= a->confirm) {
            a->active = (uint8_t)abnormal;
            a->streak = 0;
            return abnormal ? ALARM_RAISED : ALARM_CLEARED;
        }
    } else {
        a->streak = 0;                                    /* il le confirme : on repart de zéro */
    }
    return ALARM_NONE;
}
