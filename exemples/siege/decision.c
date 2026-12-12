/**
 * decision.c - Ce que fait la carte : version SIÈGE (libre ou occupé)
 *
 * Une fois par seconde (8 trames à 8 Hz), NanoEdge classe la scène : libre ou occupe, et la carte écrit
 * une ligne sur le terminal : la PROBABILITÉ DE « occupe » (0..100 %), une barre, et l'état du siège.
 * Au-dessus de SEAT_THRESHOLD pendant SEAT_CONFIRM signaux d'affilée, le siège devient OCCUPÉ : LED LD2
 * ALLUMÉE ; en dessous pendant SEAT_CONFIRM signaux, il redevient LIBRE : LED ÉTEINTE. Quelqu'un qui passe
 * devant le siège sans s'asseoir (moins de 2 s) ne change donc rien.
 * La carte compte aussi les occupations et leur durée : le taux d'occupation du siège.
 *
 * Pour l'application PC (exemples/siege/siege.py), chaque inférence donne aussi une ligne
 *   « @SIEGE,<proba occupe %>,<inférence libre|occupe>,<état confirmé libre|occupe>,<seuil %> »
 * par exemple « @SIEGE,97,occupe,occupe,50 ».
 *
 * Terminal (115200 bauds) :
 *   [v] une ligne par inférence (marche / arrêt)   [s] ou bouton bleu B1 : statistiques
 *   [r] remise à zéro   [+] / [-] seuil ± 5 %   [h] menu
 */
#include "decision.h"
#include "app_config.h"
#include "main.h"
#include "tof_ai.h"
#include "uart_io.h"

static int      occ_id = -1;             /* indice de la classe « occupe » */
static uint8_t  threshold = SEAT_THRESHOLD;
static int      occupied;                /* état confirmé : 1 = occupé */
static int      streak;                  /* signaux d'affilée qui contredisent l'état actuel */
static int      verbose = 1;             /* [v] : une ligne par inférence */
static uint32_t since;                   /* début de l'état actuel (ms) */
static uint32_t start;                   /* début des statistiques (ms) */
static uint32_t sessions;                /* nombre d'occupations */
static uint32_t busy_ms;                 /* durée des occupations terminées (ms) */

static void change_state(uint8_t pc);
static void send_line(uint8_t pc, int says_occupied);

static void put_duration(uint32_t ms)    /* « 2 min 05 s » */
{
    uint32_t s = ms / 1000u;
    if (s >= 60u) {
        uart_put_int((int32_t)(s / 60u));
        uart_puts(s % 60u < 10u ? " min 0" : " min ");
    }
    uart_put_int((int32_t)(s % 60u));
    uart_puts(" s");
}

static void put_time(void)               /* « [12:05] » : minutes et secondes depuis le démarrage */
{
    uint32_t s = HAL_GetTick() / 1000u;
    uart_puts("[");
    uart_put_int((int32_t)(s / 60u));
    uart_puts(s % 60u < 10u ? ":0" : ":");
    uart_put_int((int32_t)(s % 60u));
    uart_puts("] ");
}

static void print_menu(void)
{
    uart_puts("\r\n=====================================\r\n");
    uart_puts("  SIEGE - libre ou occupe ?\r\n");
    uart_puts("  (classification libre / occupe)\r\n");
    uart_puts("=====================================\r\n");
    uart_puts("  Une ligne par seconde : proba occupe, barre, etat du siege. LED LD2 allumee = occupe.\r\n");
    uart_puts("  [v] lignes marche/arret   [s] ou [B1] statistiques   [r] remise a zero\r\n");
    uart_puts("  [+] / [-] : seuil (actuel : ");
    uart_put_int(threshold);
    uart_puts("%)   [h] menu\r\n\r\n");
}

static void print_stats(void)
{
    uint32_t now = HAL_GetTick();
    uint32_t total = now - start;
    uint32_t busy = busy_ms + (occupied ? now - since : 0u);
    uart_puts("  Depuis ");
    put_duration(total);
    uart_puts(" : ");
    uart_put_int((int32_t)sessions);
    uart_puts(" occupation(s), occupe ");
    put_duration(busy);
    uart_puts(" (");
    uart_put_int((int32_t)(total ? (100u * (busy / 100u)) / (total / 100u + 1u) : 0u));
    uart_puts("% du temps). Maintenant : ");
    uart_puts(occupied ? "OCCUPE depuis " : "LIBRE depuis ");
    put_duration(now - since);
    uart_puts("\r\n");
}

/* « [0:42] proba occupe  97% [###################-]  OCCUPE » : une barre de 20 cases, '|' marque le seuil.
 * L'état affiché est l'état confirmé (hystérésis), celui de la LED. */
static void print_bar(uint8_t pc)
{
    char bar[23];
    bar[0] = '[';
    for (int i = 0; i < 20; i++) {
        bar[1 + i] = (i < pc / 5) ? '#' : (i == threshold / 5 ? '|' : '-');
    }
    bar[21] = ']';
    bar[22] = '\0';
    put_time();
    uart_puts("proba occupe ");
    if (pc < 100) uart_puts(" ");
    if (pc < 10) uart_puts(" ");
    uart_put_int(pc);
    uart_puts("% ");
    uart_puts(bar);
    uart_puts(occupied ? "  OCCUPE\r\n" : "  libre\r\n");
}

static void reset_stats(void)
{
    start = since = HAL_GetTick();
    sessions = (uint32_t)occupied;
    busy_ms = 0;
}

void decision_init(void)
{
    occ_id = tof_ai_class_index("occupe");
    occupied = streak = 0;
    reset_stats();
    print_menu();
    if (occ_id < 0) {
        uart_puts("# ERREUR : pas de classe \"occupe\" dans la librairie (garder les noms libre et occupe)\r\n");
        return;
    }
    put_time();
    uart_puts("Surveillance du siege : LIBRE au depart.\r\n");
}

void decision_on_result(int best, const float *probs, int n)
{
    (void)best;
    (void)n;
    if (occ_id < 0) {
        return;
    }
    float p = probs[occ_id] * 100.0f + 0.5f;     /* la probabilité de « occupe », en % arrondi */
    uint8_t pc = (uint8_t)((p > 100.0f) ? 100.0f : (p < 0.0f ? 0.0f : p));

    int says_occupied = (pc >= threshold);
    if (says_occupied == occupied) {
        streak = 0;                              /* ce signal confirme l'état : on repart de zéro */
    } else if (++streak >= SEAT_CONFIRM) {       /* hystérésis : assez de signaux d'affilée, on change */
        change_state(pc);
    }
    send_line(pc, says_occupied);
    if (verbose) {
        print_bar(pc);
    }
}

/* « @SIEGE,97,occupe,occupe,50 » : la ligne lue par l'application PC (siege.py). */
static void send_line(uint8_t pc, int says_occupied)
{
    uart_puts("@SIEGE,");
    uart_put_int(pc);
    uart_puts(says_occupied ? ",occupe," : ",libre,");
    uart_puts(occupied ? "occupe," : "libre,");
    uart_put_int(threshold);
    uart_puts("\r\n");
}

/* Le siège change d'état : message, statistiques (la LED suit dans decision_loop). */
static void change_state(uint8_t pc)
{
    uint32_t now = HAL_GetTick();
    uint32_t lasted = now - since;
    occupied = !occupied;
    streak = 0;
    since = now;
    put_time();
    if (occupied) {
        sessions++;
        uart_puts(">>> SIEGE OCCUPE   (proba occupe ");
        uart_put_int(pc);
        uart_puts("%, il etait libre depuis ");
    } else {
        busy_ms += lasted;
        uart_puts("<<< SIEGE LIBRE    (proba occupe ");
        uart_put_int(pc);
        uart_puts("%, il a ete occupe ");
    }
    put_duration(lasted);
    uart_puts(")\r\n");
}

void decision_on_frame(const tof_frame_t *f)
{
    (void)f;                                     /* rien à suivre trame par trame */
}

void decision_loop(uint32_t now)
{
    (void)now;
    /* LED allumée : siège occupé ; éteinte : siège libre. */
    HAL_GPIO_WritePin(LD2_GPIO_Port, LD2_Pin, occupied ? GPIO_PIN_SET : GPIO_PIN_RESET);
}

void decision_on_key(int c)
{
    if (c == 'v' || c == 'V') {
        verbose = !verbose;
    } else if (c == 's' || c == 'S' || c == 'B') {
        print_stats();
    } else if (c == 'r' || c == 'R') {
        reset_stats();
        uart_puts("  Statistiques remises a zero.\r\n");
    } else if (c == 'h' || c == 'H' || c == '?') {
        print_menu();
    } else if (c == '+' || c == '-') {
        if (c == '+') {
            threshold = (uint8_t)((threshold <= 94) ? threshold + 5 : 99);
        } else {
            threshold = (uint8_t)((threshold >= 10) ? threshold - 5 : 5);
        }
        uart_puts("  seuil = ");
        uart_put_int(threshold);
        uart_puts("%\r\n");
    }
}
