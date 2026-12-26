#include "bsp_pwm_capture.h"
#include "bsp_sys.h"

static volatile uint8_t g_rgbDuty[3] = {0U, 0U, 0U};
static volatile uint16_t g_buzzerHz = 0U;

static volatile uint16_t g_capRiseCnt = 0U;
static volatile uint8_t  g_capWaitFall = 0U;
static volatile uint32_t g_echoWidthUs = 0U;
static volatile uint8_t  g_echoValid = 0U;
static volatile uint8_t  g_capArmed = 0U;
static volatile uint8_t  g_simEchoActive = 0U; /* set once the SimBridge injects an echo width */

void BSP_PWM_Capture_Init(void)
{
    /* 1. PB13, PB14, PB15 -> AF Push-Pull 50 MHz for TIM1_CH1N/2N/3N */
    GPIOB->CRH = (GPIOB->CRH & ~(0xFFFUL << 20U)) | (0xBBBUL << 20U);

    TIM1->CR1 = 0U;
    TIM1->PSC = TIMER_1MHZ_PSC;   /* 1 MHz timer clock */
    TIM1->ARR = 99U;   /* 100 us period -> 10 kHz target PWM */
    TIM1->CCR1 = 0U;
    TIM1->CCR2 = 0U;
    TIM1->CCR3 = 0U;

    /* PWM Mode 1 (OCxM = 110) + Preload Enable on CH1, CH2, CH3 */
    TIM1->CCMR1 = (6UL << 4U) | TIM_CCMR1_OC1PE | (6UL << 12U) | TIM_CCMR1_OC2PE;
    TIM1->CCMR2 = (6UL << 4U) | TIM_CCMR2_OC3PE;

    /* Enable Complementary Outputs CH1N/2N/3N, Active-Low Polarity for Common-Anode RGB */
    TIM1->CCER = TIM_CCER_CC1NE | TIM_CCER_CC1NP |
                 TIM_CCER_CC2NE | TIM_CCER_CC2NP |
                 TIM_CCER_CC3NE | TIM_CCER_CC3NP;
    TIM1->BDTR = TIM_BDTR_MOE;
    TIM1->EGR  = TIM_EGR_UG;
    TIM1->CR1  = TIM_CR1_ARPE | TIM_CR1_CEN;

    /* 2. PB8 -> AF Push-Pull 10 MHz for TIM4_CH3 Passive Buzzer */
    GPIOB->CRH = (GPIOB->CRH & ~0x0FUL) | 0x09UL;
    TIM4->CR1  = 0U;
    TIM4->PSC  = TIMER_1MHZ_PSC;  /* 1 MHz timer clock */
    TIM4->ARR  = 999U;
    TIM4->CCR3 = 0U;
    TIM4->CCMR2 = (6UL << 4U) | TIM_CCMR2_OC3PE;
    TIM4->CCER  = TIM_CCER_CC3E;
    TIM4->EGR   = TIM_EGR_UG;
    TIM4->CR1   = TIM_CR1_ARPE | TIM_CR1_CEN;

    /* 3. PC0 -> Trig Push-Pull Output; PC6 -> TIM8_CH1 Input Pull-Down (level-shift Echo externally) */
    GPIOC->CRL = (GPIOC->CRL & ~(0x0FUL | (0x0FUL << 24U))) | 0x02UL | (0x08UL << 24U);
    GPIOC->BRR = (1UL << 0U) | (1UL << 6U);

    TIM8->CR1   = 0U;
    TIM8->PSC   = TIMER_1MHZ_PSC;     /* 1 MHz -> 1 us per tick */
    TIM8->ARR   = 0xFFFFU; /* 65.536 ms overflow period */
    TIM8->EGR   = TIM_EGR_UG; /* Load prescaler before the first measurement */
    TIM8->SR    = 0U;
    TIM8->CCMR1 = TIM_CCMR1_CC1S_0; /* CC1 mapped to TI1 (PC6) */
    TIM8->CCER  = TIM_CCER_CC1E;    /* Rising edge initial */
    TIM8->DIER  = TIM_DIER_CC1IE;
    NVIC_SetPriority(TIM8_CC_IRQn, 4U);
    NVIC_EnableIRQ(TIM8_CC_IRQn);
    TIM8->CR1   = TIM_CR1_CEN;
}

void TIM8_CC_IRQHandler(void)
{
    if (TIM8->SR & TIM_SR_CC1IF) {
        uint16_t cap = TIM8->CCR1;
        uint8_t overrun = (uint8_t)((TIM8->SR & TIM_SR_CC1OF) != 0U);
        TIM8->SR = (uint16_t)~(TIM_SR_CC1IF | TIM_SR_CC1OF);
        if (g_simEchoActive || !g_capArmed) { return; }
        if (overrun) {
            g_echoValid = 0U;
            g_capArmed = 0U;
            return;
        }
        if (!g_capWaitFall) {
            g_capRiseCnt = cap;
            g_capWaitFall = 1U;
            TIM8->CCER |= TIM_CCER_CC1P; /* Switch to falling edge */
        } else {
            uint16_t width = (uint16_t)(cap - g_capRiseCnt);
            g_capArmed = 0U; /* accept only one rise/fall pair per trigger */
            g_capWaitFall = 0U;
            TIM8->CCER &= (uint16_t)~TIM_CCER_CC1P; /* Back to rising edge */
            if ((width >= 116U) && (width <= 25000U)) {
                g_echoWidthUs = width;
                g_echoValid = 1U;
            } else {
                g_echoValid = 0U;
            }
        }
    }
}

void BSP_RGB_SetDuty(uint8_t r_pct, uint8_t g_pct, uint8_t b_pct)
{
    if (r_pct > 100U) { r_pct = 100U; }
    if (g_pct > 100U) { g_pct = 100U; }
    if (b_pct > 100U) { b_pct = 100U; }
    TIM1->CCR1 = r_pct;
    TIM1->CCR2 = g_pct;
    TIM1->CCR3 = b_pct;
    g_rgbDuty[0] = r_pct;
    g_rgbDuty[1] = g_pct;
    g_rgbDuty[2] = b_pct;
}

void BSP_RGB_GetDuty(uint8_t *r_pct, uint8_t *g_pct, uint8_t *b_pct)
{
    if (r_pct) { *r_pct = g_rgbDuty[0]; }
    if (g_pct) { *g_pct = g_rgbDuty[1]; }
    if (b_pct) { *b_pct = g_rgbDuty[2]; }
}

void BSP_Buzzer_SetFreq(uint16_t freq_hz)
{
    if ((freq_hz < 100U) || (freq_hz > 10000U)) {
        TIM4->CCR3 = 0U;
        g_buzzerHz = 0U;
    } else {
        uint32_t arr = (1000000UL / (uint32_t)freq_hz) - 1UL;
        TIM4->ARR  = (uint16_t)arr;
        TIM4->CCR3 = (uint16_t)((arr + 1UL) / 2UL);
        g_buzzerHz = freq_hz;
    }
}

uint16_t BSP_Buzzer_GetFreq(void)
{
    return g_buzzerHz;
}

void BSP_Ultrasonic_Trigger(void)
{
    uint32_t primask = __get_PRIMASK();
    __disable_irq();
    if (!g_simEchoActive) {
        g_capArmed = 0U;
        g_capWaitFall = 0U;
        g_echoValid = 0U;
        TIM8->CCER &= (uint16_t)~TIM_CCER_CC1P;
        TIM8->SR = (uint16_t)~(TIM_SR_CC1IF | TIM_SR_CC1OF);
        g_capArmed = 1U;
    }
    __set_PRIMASK(primask);
    GPIOC->BSRR = (1UL << 0U);
    BSP_DelayUs(12U);
    GPIOC->BRR  = (1UL << 0U);
}

uint32_t BSP_Ultrasonic_GetEchoUs(uint8_t *valid)
{
    uint32_t echo_us;
    uint32_t primask = __get_PRIMASK();
    __disable_irq();
    g_capArmed = 0U; /* close this measurement window; reject late edges */
    echo_us = g_echoWidthUs;
    if (valid) {
        *valid = g_echoValid;
    }
    __set_PRIMASK(primask);
    return echo_us;
}

void BSP_Ultrasonic_SimSetEchoUs(uint32_t echo_us)
{
    uint32_t primask = __get_PRIMASK();
    __disable_irq();
    g_simEchoActive = 1U;
    g_capArmed = 0U;
    if ((echo_us >= 116U) && (echo_us <= 25000U)) {
        g_echoWidthUs = echo_us;
        g_echoValid = 1U;
    } else {
        g_echoWidthUs = echo_us;
        g_echoValid = 0U;
    }
    __set_PRIMASK(primask);
}
