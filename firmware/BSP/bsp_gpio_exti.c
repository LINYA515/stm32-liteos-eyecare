#include "bsp_gpio_exti.h"
#include "bsp_sys.h"

static volatile uint8_t g_ledMask = 0U;
static volatile uint8_t g_fanOn = 0U;

static volatile uint8_t g_keyFifo[16];
static volatile uint8_t g_keyHead = 0U;
static volatile uint8_t g_keyTail = 0U;
static volatile uint32_t g_keyLastMs[4] = {0U, 0U, 0U, 0U};
static volatile uint8_t g_simBypassDebounce = 0U;
static volatile uint32_t g_simExtiMask = 0U;

static void PushKeyEvent(uint8_t key_id)
{
    uint32_t now = BSP_GetMillis();
    uint8_t idx = (uint8_t)(key_id - 1U);
    uint8_t next;

    if (idx >= 4U) {
        return;
    }
    if (!g_simBypassDebounce) {
        if ((g_keyLastMs[idx] != 0U) && ((now - g_keyLastMs[idx]) < 30U)) {
            return;
        }
    }
    g_simBypassDebounce = 0U;
    g_keyLastMs[idx] = (now == 0U) ? 1U : now;

    next = (uint8_t)((g_keyHead + 1U) & 0x0FU);
    if (next != g_keyTail) {
        g_keyFifo[g_keyHead] = key_id;
        g_keyHead = next;
    }
}

void BSP_GPIO_EXTI_Init(void)
{
    /* PF0..PF7: 8 Status / Pomodoro Progress LEDs, Push-Pull 2 MHz */
    GPIOF->CRL = 0x22222222UL;
    GPIOF->BRR = 0x00FFUL;

    /* PD12, PD13: L9110S Fan Motor Driver, Push-Pull 2 MHz */
    GPIOD->CRH = (GPIOD->CRH & ~(0xFFUL << 16U)) | (0x22UL << 16U);
    GPIOD->BRR = (1UL << 12U) | (1UL << 13U);

    /* PE0 (KB1), PE1 (KB2): Input with Pull-Up */
    GPIOE->CRL = (GPIOE->CRL & ~0xFFUL) | 0x88UL;
    GPIOE->BSRR = (1UL << 0U) | (1UL << 1U);

    /* PD6 (KB3), PD7 (KB4): Input with Pull-Up */
    GPIOD->CRL = (GPIOD->CRL & ~(0xFFUL << 24U)) | (0x88UL << 24U);
    GPIOD->BSRR = (1UL << 6U) | (1UL << 7U);

    /* Route EXTI0/1 -> Port E (0x4), EXTI6/7 -> Port D (0x3) */
    AFIO->EXTICR[0] = (AFIO->EXTICR[0] & ~0x00FFUL) | 0x0044UL;
    AFIO->EXTICR[1] = (AFIO->EXTICR[1] & ~0xFF00UL) | 0x3300UL;

    EXTI->IMR  |= (1UL << 0U) | (1UL << 1U) | (1UL << 6U) | (1UL << 7U);
    EXTI->FTSR |= (1UL << 0U) | (1UL << 1U) | (1UL << 6U) | (1UL << 7U);
    EXTI->PR    = (1UL << 0U) | (1UL << 1U) | (1UL << 6U) | (1UL << 7U);

    NVIC_SetPriority(EXTI0_IRQn, 5U);
    NVIC_SetPriority(EXTI1_IRQn, 5U);
    NVIC_SetPriority(EXTI9_5_IRQn, 5U);
    NVIC_EnableIRQ(EXTI0_IRQn);
    NVIC_EnableIRQ(EXTI1_IRQn);
    NVIC_EnableIRQ(EXTI9_5_IRQn);
}

void EXTI0_IRQHandler(void)
{
    if ((EXTI->PR & (1UL << 0U)) || (g_simExtiMask & (1UL << 0U))) {
        g_simExtiMask &= ~(1UL << 0U);
        EXTI->PR = (1UL << 0U);
        PushKeyEvent(KEY_ID_MODE);
    }
}

void EXTI1_IRQHandler(void)
{
    if ((EXTI->PR & (1UL << 1U)) || (g_simExtiMask & (1UL << 1U))) {
        g_simExtiMask &= ~(1UL << 1U);
        EXTI->PR = (1UL << 1U);
        PushKeyEvent(KEY_ID_POMO);
    }
}

void EXTI9_5_IRQHandler(void)
{
    if ((EXTI->PR & (1UL << 6U)) || (g_simExtiMask & (1UL << 6U))) {
        g_simExtiMask &= ~(1UL << 6U);
        EXTI->PR = (1UL << 6U);
        PushKeyEvent(KEY_ID_PAGE);
    }
    if ((EXTI->PR & (1UL << 7U)) || (g_simExtiMask & (1UL << 7U))) {
        g_simExtiMask &= ~(1UL << 7U);
        EXTI->PR = (1UL << 7U);
        PushKeyEvent(KEY_ID_MUTE);
    }
}

void BSP_LED_SetBar(uint8_t mask)
{
    uint32_t set_bits = (uint32_t)mask & 0xFFUL;
    uint32_t clr_bits = ((uint32_t)(~mask) & 0xFFUL) << 16U;
    GPIOF->BSRR = set_bits | clr_bits;
    g_ledMask = mask;
}

uint8_t BSP_LED_GetBar(void)
{
    return g_ledMask;
}

void BSP_Fan_Set(uint8_t on)
{
    if (on) {
        GPIOD->BSRR = (1UL << 12U) | (1UL << (13U + 16U));
        g_fanOn = 1U;
    } else {
        GPIOD->BRR = (1UL << 12U) | (1UL << 13U);
        g_fanOn = 0U;
    }
}

uint8_t BSP_Fan_Get(void)
{
    return g_fanOn;
}

uint8_t BSP_Key_PopEvent(void)
{
    uint8_t k;
    if (g_keyTail == g_keyHead) {
        return 0U;
    }
    k = g_keyFifo[g_keyTail];
    g_keyTail = (uint8_t)((g_keyTail + 1U) & 0x0FU);
    return k;
}

void BSP_Key_SimTrigger(uint8_t key_id)
{
    g_simBypassDebounce = 1U;
    if (key_id == KEY_ID_MODE) {
        g_simExtiMask |= (1UL << 0U);
        NVIC_SetPendingIRQ(EXTI0_IRQn);
    } else if (key_id == KEY_ID_POMO) {
        g_simExtiMask |= (1UL << 1U);
        NVIC_SetPendingIRQ(EXTI1_IRQn);
    } else if (key_id == KEY_ID_PAGE) {
        g_simExtiMask |= (1UL << 6U);
        NVIC_SetPendingIRQ(EXTI9_5_IRQn);
    } else if (key_id == KEY_ID_MUTE) {
        g_simExtiMask |= (1UL << 7U);
        NVIC_SetPendingIRQ(EXTI9_5_IRQn);
    } else {
        g_simBypassDebounce = 0U;
    }
}
