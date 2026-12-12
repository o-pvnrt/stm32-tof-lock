/**
 * decision.c - Gesture recognition output for the 7-class ToF lock model.
 *
 * Classes (loaded from NanoEdgeAI.h / libneai.a):
 *   PUSH, UP, DOWN, DIAGONAL_UPPER_RIGHT, DIAGONAL_UPPER_LEFT,
 *   DIAGONAL_DOWN_RIGHT, DIAGONAL_DOWN_LEFT
 *
 * Serial output (115200 baud):
 *   - Recognized gesture (>= DECISION_MIN_CONFIDENCE, Top-1/Top-2 gap >= DECISION_MIN_MARGIN,
 *     outside DECISION_COOLDOWN_MS): prints ONLY the class name, e.g.
 *       DIAGONAL_UPPER_RIGHT\r\n
 *   - Rejected / cooldown gesture: diagnostic `#` comment line (ignored by PC app).
 *   - LED LD2: lit while a hand is detected and ready (off during post-gesture cooldown).
 *   - Blue button B1 or key 'h': prints gesture counters as a `#` comment line.
 */
#include "decision.h"
#include "app_config.h"
#include "main.h"
#include "signal.h"
#include "tof_ai.h"
#include "uart_io.h"

#define MAX_CLASSES 16

static uint32_t compteurs[MAX_CLASSES + 1];   /* one per class, plus rejected '?' */
static uint32_t last_accepted_ms;
static int      has_accepted;

static int in_cooldown(uint32_t now)
{
    return has_accepted && ((now - last_accepted_ms) < DECISION_COOLDOWN_MS);
}

void decision_init(void)
{
    has_accepted = 0;
    last_accepted_ms = 0u;
    uart_puts("# Gestes reconnus :");
    for (int k = 0; k < tof_ai_class_count(); k++) {
        uart_puts(" ");
        uart_puts(tof_ai_class_name(k));
    }
    uart_puts("\r\n");
}

void decision_on_result(int best, const float *probs, int n)
{
    uint32_t now = HAL_GetTick();
    if (in_cooldown(now)) {
        uart_puts("# cooldown\r\n");
        return;
    }

    float p_best = (best >= 0 && best < n) ? probs[best] : 0.0f;
    float p_second = 0.0f;
    for (int k = 0; k < n; k++) {
        if (k != best && probs[k] > p_second) {
            p_second = probs[k];
        }
    }
    float margin = p_best - p_second;
    int sur = (best >= 0 && best < n)
              && (p_best >= DECISION_MIN_CONFIDENCE)
              && (margin >= DECISION_MIN_MARGIN);

    int pct = (int)(p_best * 100.0f + 0.5f);
    int margin_pct = (margin > 0.0f) ? (int)(margin * 100.0f + 0.5f) : 0;

    compteurs[(sur && best < MAX_CLASSES) ? best : MAX_CLASSES]++;
    if (sur) {
        last_accepted_ms = now;
        has_accepted = 1;
        uart_puts(tof_ai_class_name(best));
        uart_puts("\r\n");
    } else {
        uart_puts("# ? (");
        uart_put_int(pct);
        uart_puts("%, margin ");
        uart_put_int(margin_pct);
        uart_puts("%)\r\n");
    }
}

void decision_on_frame(const tof_frame_t *f)
{
    float x, y, d;
    int zones = signal_hand(f, &x, &y, &d);
    int la = (zones >= SIGNAL_MIN_ZONES) && !in_cooldown(HAL_GetTick());
    HAL_GPIO_WritePin(LD2_GPIO_Port, LD2_Pin, la ? GPIO_PIN_SET : GPIO_PIN_RESET);
}

void decision_loop(uint32_t now)
{
    (void)now;
}

void decision_on_key(int c)
{
    if (c != 'h' && c != 'B') {
        return;
    }
    uart_puts("# Compteurs :");
    for (int k = 0; k < tof_ai_class_count() && k < MAX_CLASSES; k++) {
        uart_puts(" ");
        uart_puts(tof_ai_class_name(k));
        uart_puts("=");
        uart_put_int((int32_t)compteurs[k]);
    }
    uart_puts(" ?=");
    uart_put_int((int32_t)compteurs[MAX_CLASSES]);
    uart_puts("\r\n");
}
