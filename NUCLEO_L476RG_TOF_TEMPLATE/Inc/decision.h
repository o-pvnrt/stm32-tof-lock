/**
 * decision.h - Ce que fait la carte d'un résultat NanoEdge                ** À ADAPTER **
 *
 * Par défaut : une ligne « RESULTAT classe 87%   (a 87% b 10% c 3%) » sur l'UART et un éclair de
 * la LED LD2. Exemples d'adaptation (voir ../README.md, « Adapter le gabarit ») :
 *   - Pierre-Feuille-Ciseaux : un jeu (compte à rebours, coup du STM32, score) ;
 *   - Sentinelle : une alarme qui ne se déclenche qu'après plusieurs signaux anormaux ;
 *   - Gestes : une ligne « @GESTE,… » par geste pour piloter le PC.
 * Appelé seulement en mode NANOEDGE (APP_MODE 1).
 */
#ifndef DECISION_H
#define DECISION_H

#include <stdint.h>
#include "tof_frame.h"

void decision_init(void);

/* Un résultat : best = indice de la classe la plus probable (-1 si erreur NanoEdge),
 * probs[k] = probabilité de la classe k (0..1), n = nombre de classes (noms : tof_ai_class_name). */
void decision_on_result(int best, const float *probs, int n);

/* Appelée à chaque nouvelle trame du capteur (15 fois par seconde), après signal_push() : pour suivre
 * la scène en continu (position d'une main envoyée au PC, LED…). Vide par défaut.             */
void decision_on_frame(const tof_frame_t *f);

/* Appelée à chaque tour de boucle (temporisations, animations) ; now = HAL_GetTick() en ms. */
void decision_loop(uint32_t now);

/* Une touche reçue du terminal série, ou un appui sur le bouton bleu B1 (c = 'B'). */
void decision_on_key(int c);

#endif /* DECISION_H */
