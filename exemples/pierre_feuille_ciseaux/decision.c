/**
 * decision.c - Ce que fait la carte : version PIERRE-FEUILLE-CISEAUX (PARCOURS_PFC.md, étape 7)
 *
 * Le jeu, piloté par le bouton bleu B1 ou le terminal série (115200 bauds) :
 *   [B1] ou [espace] : une manche    [m] stratégie    [r] score à zéro    [d] direct    [h] menu
 * Une manche : le STM32 choisit son coup et publie son EMPREINTE (preuve qu'il ne triche pas), compte à
 * rebours « Pierre… Feuille… Ciseaux… CHIFOUMI ! », puis pendant GAME_CAPTURE_MS il classe votre main :
 * GAME_VOTES_NEEDED résultats identiques et sûrs (>= DECISION_MIN_CONFIDENCE) désignent votre coup. Il révèle
 * alors son coup et son secret, compte les points, et apprend vos habitudes (adversaire adaptatif).
 * La logique de jeu (arbitrage, adversaire, vote, empreinte) est dans rps_game.c, testée sur PC.
 */
#include "decision.h"
#include "app_config.h"
#include "main.h"
#include "rps_game.h"
#include "signal.h"
#include "tof_ai.h"
#include "uart_io.h"

typedef enum { ST_IDLE, ST_COUNTDOWN, ST_CAPTURE } state_t;

static rps_game_t game;
static rps_vote_t vote;
static state_t    state = ST_IDLE;
static uint32_t   now_ms, t0;
static int        step;
static rps_move_t stm32_move;
static uint32_t   nonce;
static int        live;                  /* affichage en direct ([d]) */
static uint32_t   last_live;
static rps_move_t move_of[16];           /* classe NanoEdge k -> coup */

static const char *const ART[4][4] = {
    { "        ", "   ??   ", "        ", "        " },
    { "  ____  ", " (____) ", " (____) ", " (____) " },   /* pierre  */
    { "  _____ ", " |     |", " |     |", " |_____|" },   /* feuille */
    { " \\   /  ", "  \\ /   ", "   X    ", "  O O   " },   /* ciseaux */
};

static void print_menu(void)
{
    uart_puts("\r\n=====================================\r\n");
    uart_puts("  PIERRE - FEUILLE - CISEAUX vs STM32\r\n");
    uart_puts("=====================================\r\n");
    uart_puts("  [B1] ou [espace] : jouer une manche\r\n");
    uart_puts("  [m] strategie    : ");
    uart_puts(game.strategy == RPS_STRAT_ADAPTIVE ? "ADAPTATIVE (j'apprends tes habitudes)\r\n" : "ALEATOIRE\r\n");
    uart_puts("  [r] remise a zero du score\r\n");
    uart_puts("  [d] affichage en direct de la reconnaissance\r\n");
    uart_puts("  Tiens ta main a 10-");
    uart_put_int(TOF_MAX_MM / 10);
    uart_puts(" cm au-dessus du capteur.\r\n\r\n");
}

static void print_score(void)
{
    uart_puts("  Score >> Toi ");
    uart_put_int(game.score_player);
    uart_puts(" - ");
    uart_put_int(game.score_stm32);
    uart_puts(" STM32   (egalites : ");
    uart_put_int(game.draws);
    uart_puts(")\r\n\r\n");
}

static void print_duel(rps_move_t player, rps_move_t stm32)
{
    uart_puts("\r\n     TOI            STM32\r\n");
    for (int l = 0; l < 4; l++) {
        uart_puts("   ");
        uart_puts(ART[player][l]);
        uart_puts("   vs   ");
        uart_puts(ART[stm32][l]);
        uart_puts("\r\n");
    }
    uart_puts("   ");
    uart_puts(rps_move_name(player));
    uart_puts("          ");
    uart_puts(rps_move_name(stm32));
    uart_puts("\r\n\r\n");
}

static void start_round(void)
{
    stm32_move = rps_stm32_choose(&game);        /* le STM32 choisit AVANT de voir votre main */
    nonce = rps_rand(&game);
    uart_puts("\r\n-- Nouvelle manche --\r\n");
    uart_puts("  J'ai choisi mon coup. Empreinte : ");
    uart_put_hex32(rps_commit(stm32_move, nonce));
    uart_puts("  (preuve que je ne triche pas)\r\n  ");
    state = ST_COUNTDOWN;
    step = 0;
    t0 = now_ms - GAME_COUNTDOWN_STEP_MS;        /* affiche le 1er mot tout de suite */
}

static void finish_round(rps_move_t player)
{
    rps_move_t predicted = game.last_prediction;
    rps_result_t r = rps_play_round(&game, player, stm32_move);   /* score + apprentissage */

    print_duel(player, stm32_move);
    if (r == RPS_DRAW) {
        uart_puts("  >>> EGALITE !\r\n");
    } else if (r == RPS_PLAYER_WINS) {
        uart_puts("  >>> TU GAGNES ! ");
        uart_puts(rps_move_name(player));
        uart_puts(" bat ");
        uart_puts(rps_move_name(stm32_move));
        uart_puts("\r\n");
    } else {
        uart_puts("  >>> LE STM32 GAGNE ! ");
        uart_puts(rps_move_name(stm32_move));
        uart_puts(" bat ");
        uart_puts(rps_move_name(player));
        uart_puts("\r\n");
    }
    if (predicted != RPS_NONE) {
        uart_puts("  (je pensais que tu jouerais ");
        uart_puts(rps_move_name(predicted));
        uart_puts(predicted == player ? " ... bien vu !)\r\n" : " ... rate.)\r\n");
    }
    uart_puts("  Verification : coup=");
    uart_puts(rps_move_name(stm32_move));
    uart_puts(" secret=");
    uart_put_hex32(nonce);
    uart_puts(" -> empreinte ");
    uart_put_hex32(rps_commit(stm32_move, nonce));
    uart_puts("\r\n");
    print_score();
    HAL_GPIO_WritePin(LD2_GPIO_Port, LD2_Pin, (r == RPS_STM32_WINS) ? GPIO_PIN_SET : GPIO_PIN_RESET);
    state = ST_IDLE;
}

void decision_init(void)
{
    int found = 0;
    for (int k = 0; k < tof_ai_class_count() && k < 16; k++) {      /* les classes, par leur nom */
        move_of[k] = RPS_NONE;
        if (k == tof_ai_class_index("pierre"))  move_of[k] = RPS_PIERRE;
        if (k == tof_ai_class_index("feuille")) move_of[k] = RPS_FEUILLE;
        if (k == tof_ai_class_index("ciseaux")) move_of[k] = RPS_CISEAUX;
        found += (move_of[k] != RPS_NONE);
    }
    if (found < 3) {
        uart_puts("# ERREUR : la librairie doit avoir les classes pierre, feuille et ciseaux\r\n");
    }
    rps_game_init(&game, HAL_GetTick() ^ 0xC0FFEEu, RPS_STRAT_ADAPTIVE, GAME_EXPLORATION_PCT);
    print_menu();
}

void decision_on_result(int best, const float *probs, int n)
{
    rps_move_t m = (best >= 0 && best < 16) ? move_of[best] : RPS_NONE;
    float conf = (best >= 0) ? probs[best] : 0.0f;

    if (state == ST_IDLE && live && now_ms - last_live > 300u) {   /* [d] : ce que voit l'IA */
        last_live = now_ms;
        uart_puts("  [direct] ");
        uart_puts(rps_move_name(m));
        uart_puts(" ");
        uart_put_pct(conf);
        uart_puts("  (");
        for (int k = 0; k < n; k++) {
            uart_puts(k ? " " : "");
            uart_puts(tof_ai_class_name(k));
            uart_puts(" ");
            uart_put_pct(probs[k]);
        }
        uart_puts(")  (");
        uart_put_int(signal_zones());
        uart_puts(" zones)\r\n");
    }
    if (state == ST_CAPTURE && m != RPS_NONE && conf >= DECISION_MIN_CONFIDENCE) {
        uint8_t votes = 0;
        rps_vote_add(&vote, m);                  /* un vote de plus pour ce coup */
        rps_move_t winner = rps_vote_winner(&vote, &votes);
        if (votes >= GAME_VOTES_NEEDED) {
            finish_round(winner);
        }
    }
}

void decision_on_frame(const tof_frame_t *f)
{
    uint32_t e = now_ms;                         /* le bruit des mesures : une bonne source de hasard */
    for (int i = 0; i < TOF_ZONES; i++) {
        e = (e * 31u) ^ (uint16_t)f->distance_mm[i];
    }
    rps_rng_mix(&game, e);
}

void decision_loop(uint32_t now)
{
    static const char *const WORDS[] = { "Pierre... ", "Feuille... ", "Ciseaux... ", "CHIFOUMI !\r\n" };
    now_ms = now;
    if (state == ST_COUNTDOWN && now - t0 >= GAME_COUNTDOWN_STEP_MS) {
        t0 = now;
        uart_puts(WORDS[step]);
        HAL_GPIO_TogglePin(LD2_GPIO_Port, LD2_Pin);
        if (++step == 4) {
            rps_vote_reset(&vote);
            HAL_GPIO_WritePin(LD2_GPIO_Port, LD2_Pin, GPIO_PIN_SET);
            state = ST_CAPTURE;                  /* à vous de montrer votre main */
        }
    } else if (state == ST_CAPTURE && now - t0 > GAME_CAPTURE_MS) {
        uint8_t votes = 0;
        rps_move_t winner = rps_vote_winner(&vote, &votes);
        if (votes >= 2) {
            finish_round(winner);                /* peu de votes, mais un gagnant clair */
        } else {
            uart_puts("  Je n'ai pas bien vu ta main... manche annulee. [B1] pour rejouer.\r\n");
            HAL_GPIO_WritePin(LD2_GPIO_Port, LD2_Pin, GPIO_PIN_RESET);
            state = ST_IDLE;
        }
    }
}

void decision_on_key(int c)
{
    if (state != ST_IDLE) {
        return;
    }
    if (c == 'B' || c == ' ' || c == '\r' || c == '\n') {
        start_round();
    } else if (c == 'm' || c == 'M') {
        game.strategy = (game.strategy == RPS_STRAT_ADAPTIVE) ? RPS_STRAT_RANDOM : RPS_STRAT_ADAPTIVE;
        print_menu();
    } else if (c == 'r' || c == 'R') {
        rps_game_reset_score(&game);
        uart_puts("  Score remis a zero.\r\n");
        print_score();
    } else if (c == 'd' || c == 'D') {
        live = !live;
        uart_puts(live ? "  Direct : ON\r\n" : "  Direct : OFF\r\n");
    } else if (c == 'h' || c == '?') {
        print_menu();
    }
}
