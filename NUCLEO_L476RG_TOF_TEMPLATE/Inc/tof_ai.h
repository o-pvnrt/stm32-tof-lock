/**
 * tof_ai.h - Adaptateur vers la librairie NanoEdge AI (classification N classes)
 *
 * Fichiers à remplacer par ceux du .zip du Studio : Inc/NanoEdgeAI.h et Src/libneai.a.
 * Gère les deux générations d'API NanoEdge (récente : neai_get_class_name ; ancienne :
 * knowledge.h, id2class). Rien à modifier ici : les classes sont repérées par leur NOM.
 */
#ifndef TOF_AI_H
#define TOF_AI_H

int         tof_ai_init(void);                      /* nombre de classes (>= 2), ou < 0 si erreur */
int         tof_ai_classify(const float *signal);   /* indice 0..N-1 de la classe la plus probable, -1 si erreur */
int         tof_ai_class_count(void);
const char *tof_ai_class_name(int k);               /* nom de la classe k = nom du fichier CSV importé */
float       tof_ai_class_prob(int k);               /* probabilité de la classe k au dernier appel (0..1) */
const float *tof_ai_probs(void);                    /* les N probabilités du dernier appel */
int         tof_ai_class_index(const char *name);   /* indice d'une classe par son nom (sans casse), -1 si absente */

#endif /* TOF_AI_H */
