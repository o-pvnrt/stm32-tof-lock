/**
 * decision.c - Gesture recognition output and SG90 servo lock control (TIM3_CH1 on PC6).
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
 *
 * Serial input commands (1 byte from PC app or terminal):
 *   - 'O' / 'o': unlock SG90 servo (PC6 / CN10 pin 4) and turn ON external LED (PC8 / CN10 pin 2);
 *                both auto-close / turn OFF after SERVO_AUTO_CLOSE_MS.
 *   - 'C' / 'c': immediately lock SG90 servo and turn OFF external LED (PC8).
 *   - 'h' or blue button B1 ('B'): prints gesture counters as a `#` comment line.
 */
#include "decision.h"
#include "app_config.h"
#include "main.h"
#include "signal.h"
#include "tof_ai.h"
#include "uart_io.h"

#define MAX_CLASSES          16
#define SERVO_LED_GPIO_PORT  GPIOC
#define SERVO_LED_PIN        GPIO_PIN_8   /* ST Morpho CN10 pin 2 (right above PC6) */

static uint32_t compteurs[MAX_CLASSES + 1];   /* one per class, plus rejected '?' */
static uint32_t last_accepted_ms;
static int      has_accepted;

/* SG90 servo state (TIM3_CH1 on PC6) */
static int      servo_open;
static uint32_t servo_open_ms;
static int      servo_driving;
static uint32_t servo_move_ms;

static void servo_move(uint16_t pulse_us, uint32_t now)
{
    TIM3->CCR1    = pulse_us;
    servo_driving = 1;
    servo_move_ms = now;
}

static void servo_init(void)
{
    GPIO_InitTypeDef gpio = {0};

    __HAL_RCC_GPIOC_CLK_ENABLE();
    __HAL_RCC_TIM3_CLK_ENABLE();

    gpio.Pin       = GPIO_PIN_6;
    gpio.Mode      = GPIO_MODE_AF_PP;
    gpio.Pull      = GPIO_NOPULL;
    gpio.Speed     = GPIO_SPEED_FREQ_LOW;
    gpio.Alternate = GPIO_AF2_TIM3;
    HAL_GPIO_Init(GPIOC, &gpio);

    /* External status LED on PC8 (CN10 pin 2): push-pull output, OFF at boot */
    HAL_GPIO_WritePin(SERVO_LED_GPIO_PORT, SERVO_LED_PIN, GPIO_PIN_RESET);
    gpio.Pin       = SERVO_LED_PIN;
    gpio.Mode      = GPIO_MODE_OUTPUT_PP;
    gpio.Pull      = GPIO_NOPULL;
    gpio.Speed     = GPIO_SPEED_FREQ_LOW;
    gpio.Alternate = 0u;
    HAL_GPIO_Init(SERVO_LED_GPIO_PORT, &gpio);

    /* APB1 timer clock: PCLK1 if PPRE1 == 1, else 2 * PCLK1 -> prescale to 1 MHz (1 us/tick). */
    uint32_t pclk1   = HAL_RCC_GetPCLK1Freq();
    uint32_t tim_clk = ((RCC->CFGR & RCC_CFGR_PPRE1) == RCC_CFGR_PPRE1_DIV1)
                       ? pclk1 : (pclk1 * 2u);
    uint32_t psc     = tim_clk / 1000000u;
    if (psc > 0u) {
        psc -= 1u;
    }

    TIM3->CR1   = 0u;
    TIM3->PSC   = psc;
    TIM3->ARR   = SERVO_PERIOD_US - 1u;
    TIM3->CCR1  = 0u;
    /* CH1 PWM Mode 1 (OC1M = 0b0110) with preload enabled */
    TIM3->CCMR1 = (TIM3->CCMR1 & ~(TIM_CCMR1_OC1M | TIM_CCMR1_CC1S | TIM_CCMR1_OC1PE))
                | (TIM_CCMR1_OC1M_2 | TIM_CCMR1_OC1M_1 | TIM_CCMR1_OC1PE);
    /* CH1 active high output enable */
    TIM3->CCER  = (TIM3->CCER & ~(TIM_CCER_CC1P | TIM_CCER_CC1NP)) | TIM_CCER_CC1E;
    /* Auto-reload preload + update event to latch PSC/ARR/CCR1 before starting */
    TIM3->CR1   = TIM_CR1_ARPE;
    TIM3->EGR   = TIM_EGR_UG;
    TIM3->SR    = 0u;
    TIM3->CR1  |= TIM_CR1_CEN;

    servo_open = 0;
    servo_move((uint16_t)SERVO_CLOSED_US, HAL_GetTick());
}

static void servo_set_open(uint32_t now)
{
    servo_open    = 1;
    servo_open_ms = now;
    HAL_GPIO_WritePin(SERVO_LED_GPIO_PORT, SERVO_LED_PIN, GPIO_PIN_SET);
    servo_move((uint16_t)SERVO_OPEN_US, now);
    uart_puts("# SERVO OPEN\r\n");
}

static void servo_set_closed(uint32_t now, int auto_closed)
{
    servo_open = 0;
    HAL_GPIO_WritePin(SERVO_LED_GPIO_PORT, SERVO_LED_PIN, GPIO_PIN_RESET);
    servo_move((uint16_t)SERVO_CLOSED_US, now);
    uart_puts(auto_closed ? "# SERVO AUTO-CLOSED\r\n" : "# SERVO CLOSED\r\n");
}

static int in_cooldown(uint32_t now)
{
    return has_accepted && ((now - last_accepted_ms) < DECISION_COOLDOWN_MS);
}

void decision_init(void)
{
    has_accepted = 0;
    last_accepted_ms = 0u;
    servo_init();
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
    if (servo_open && ((now - servo_open_ms) >= SERVO_AUTO_CLOSE_MS)) {
        servo_set_closed(now, 1);
    }
    if (SERVO_SETTLE_MS > 0u && servo_driving && ((now - servo_move_ms) >= SERVO_SETTLE_MS)) {
        TIM3->CCR1    = 0u;
        servo_driving = 0;
    }
}

void decision_on_key(int c)
{
    if (c == 'O' || c == 'o') {
        servo_set_open(HAL_GetTick());
        return;
    }
    if (c == 'C' || c == 'c') {
        servo_set_closed(HAL_GetTick(), 0);
        return;
    }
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
