#include "bsp_sys.h"
#include "los_config.h"
#include "los_tick.h"
#include "los_task.h"
#include "los_memory.h"

__attribute__((aligned(8))) unsigned char g_memStart[LOSCFG_SYS_HEAP_SIZE];

extern BOOL g_taskScheduled;

static volatile uint32_t g_tim6Millis = 0;
static uint32_t g_appTaskIds[6] = {0xFFFFFFFFU, 0xFFFFFFFFU, 0xFFFFFFFFU, 0xFFFFFFFFU, 0xFFFFFFFFU, 0xFFFFFFFFU};

void SysTick_Handler(void)
{
    if (g_taskScheduled) {
        OsTickHandler();
    }
}

void TIM6_IRQHandler(void)
{
    if (TIM6->SR & TIM_SR_UIF) {
        TIM6->SR = (uint16_t)~TIM_SR_UIF;
        g_tim6Millis++;
    }
}

static void ConfigureClock(void)
{
    uint32_t pll_hz;
    uint32_t timeout = 65536U;
    RCC->CR |= RCC_CR_HSEON;
    while (((RCC->CR & RCC_CR_HSERDY) == 0U) && (timeout > 0U)) {
        timeout--;
    }

    FLASH->ACR = FLASH_ACR_PRFTBE | FLASH_ACR_LATENCY_2;
    RCC->CFGR &= ~(RCC_CFGR_PLLSRC | RCC_CFGR_PLLXTPRE | RCC_CFGR_PLLMULL);

    if (RCC->CR & RCC_CR_HSERDY) {
        RCC->CFGR |= RCC_CFGR_PLLSRC | RCC_CFGR_PLLMULL9;
        pll_hz = 72000000UL; /* 8 MHz external crystal x 9 */
    } else {
        RCC->CFGR |= RCC_CFGR_PLLMULL16;
        pll_hz = 64000000UL; /* 8 MHz HSI / 2 x 16 */
    }

    RCC->CFGR &= ~(RCC_CFGR_HPRE | RCC_CFGR_PPRE1 | RCC_CFGR_PPRE2 | RCC_CFGR_ADCPRE);
    RCC->CFGR |= RCC_CFGR_HPRE_DIV1 | RCC_CFGR_PPRE2_DIV1 | RCC_CFGR_PPRE1_DIV2 | RCC_CFGR_ADCPRE_DIV6;

    RCC->CR |= RCC_CR_PLLON;
    timeout = 4096U;
    while (((RCC->CR & RCC_CR_PLLRDY) == 0U) && (timeout > 0U)) {
        timeout--;
    }

    if (RCC->CR & RCC_CR_PLLRDY) {
        RCC->CFGR = (RCC->CFGR & ~RCC_CFGR_SW) | RCC_CFGR_SW_PLL;
        timeout = 2048U;
        while (((RCC->CFGR & RCC_CFGR_SWS) != RCC_CFGR_SWS_PLL) && (timeout > 0U)) {
            timeout--;
        }
    }
    if ((RCC->CFGR & RCC_CFGR_SWS) == RCC_CFGR_SWS_PLL) {
        SystemCoreClock = pll_hz;
        return;
    }

    /* Cancel a delayed PLL switch before deriving any peripheral clocks. */
    RCC->CFGR &= ~RCC_CFGR_SW;
    while ((RCC->CFGR & RCC_CFGR_SWS) != RCC_CFGR_SWS_HSI) { __NOP(); }
    RCC->CR &= ~RCC_CR_PLLON;
    SystemCoreClock = 8000000UL;
}

static void TIM6_BasicTimebaseInit(void)
{
    RCC->APB1ENR |= RCC_APB1ENR_TIM6EN;
    TIM6->CR1 = 0U;
    TIM6->PSC = TIMER_1MHZ_PSC; /* 1 us per count on all startup paths */
    TIM6->ARR = 999U;  /* 1000 us = 1 ms overflow */
    TIM6->CNT = 0U;
    TIM6->EGR = TIM_EGR_UG;
    TIM6->SR = 0U;
    TIM6->DIER = TIM_DIER_UIE;
    NVIC_SetPriority(TIM6_IRQn, 6U);
    NVIC_EnableIRQ(TIM6_IRQn);
    TIM6->CR1 = TIM_CR1_CEN;
}

void BSP_SystemInit(void)
{
    NVIC_SetPriorityGrouping(3U); /* 4-bit preemption priority */
    ConfigureClock();

    /* Enable all peripheral clocks needed across the system */
    RCC->AHBENR |= RCC_AHBENR_DMA1EN;
    RCC->APB2ENR |= RCC_APB2ENR_AFIOEN |
                    RCC_APB2ENR_IOPAEN | RCC_APB2ENR_IOPBEN | RCC_APB2ENR_IOPCEN |
                    RCC_APB2ENR_IOPDEN | RCC_APB2ENR_IOPEEN | RCC_APB2ENR_IOPFEN |
                    RCC_APB2ENR_IOPGEN |
                    RCC_APB2ENR_ADC1EN | RCC_APB2ENR_TIM1EN | RCC_APB2ENR_TIM8EN |
                    RCC_APB2ENR_SPI1EN | RCC_APB2ENR_USART1EN;
    RCC->APB1ENR |= RCC_APB1ENR_TIM2EN | RCC_APB1ENR_TIM4EN | RCC_APB1ENR_TIM6EN |
                    RCC_APB1ENR_I2C1EN | RCC_APB1ENR_USART3EN | RCC_APB1ENR_UART4EN |
                    RCC_APB1ENR_PWREN  | RCC_APB1ENR_BKPEN;

    /* Preserve SWD on PA13/PA14, release JTAG pins */
    AFIO->MAPR = (AFIO->MAPR & ~AFIO_MAPR_SWJ_CFG) | AFIO_MAPR_SWJ_CFG_JTAGDISABLE;

    TIM6_BasicTimebaseInit();
}

uint32_t BSP_GetMillis(void)
{
    uint32_t tim_ms = g_tim6Millis;
    if (g_taskScheduled) {
        uint32_t los_ms = (uint32_t)LOS_TickCountGet();
        return (los_ms > tim_ms) ? los_ms : tim_ms;
    }
    return tim_ms;
}

void BSP_DelayUs(uint32_t us)
{
    uint16_t start = TIM6->CNT;
    uint32_t elapsed = 0U;
    uint32_t guard = us * 18U + 32U;

    while ((elapsed < us) && (guard > 0U)) {
        uint16_t now = TIM6->CNT;
        uint16_t diff = (now >= start) ? (uint16_t)(now - start) : (uint16_t)(1000U - start + now);
        if (diff > 0U) {
            elapsed += diff;
            start = now;
        } else {
            guard--;
            __NOP();
        }
    }
}

void BSP_RegisterTaskId(uint8_t slot, uint32_t los_task_id)
{
    if (slot < 6U) {
        g_appTaskIds[slot] = los_task_id;
    }
}

void BSP_GetKernelStats(KernelStats_t *out)
{
    LOS_MEM_POOL_STATUS status;
    uint8_t i;

    if (out == 0) {
        return;
    }
    out->heap_total = LOSCFG_SYS_HEAP_SIZE;
    if (LOS_MemInfoGet(LOSCFG_SYS_HEAP_ADDR, &status) == LOS_OK) {
        out->heap_used = status.totalUsedSize;
        out->heap_free = status.totalFreeSize;
        out->heap_peak = status.usageWaterLine;
    } else {
        out->heap_used = LOS_MemTotalUsedGet(LOSCFG_SYS_HEAP_ADDR);
        out->heap_free = LOSCFG_SYS_HEAP_SIZE - out->heap_used;
        out->heap_peak = out->heap_used;
    }

    for (i = 0U; i < 6U; i++) {
        TSK_INFO_S info;
        if ((g_appTaskIds[i] != 0xFFFFFFFFU) && (LOS_TaskInfoGet(g_appTaskIds[i], &info) == LOS_OK) && (info.uwStackSize > 0U)) {
            uint32_t pct = (info.uwPeakUsed * 100U) / info.uwStackSize;
            if (pct > 100U) {
                pct = 100U;
            }
            out->task_stack_peak_pct[i] = (uint16_t)pct;
        } else {
            out->task_stack_peak_pct[i] = 0U; /* task not registered / info unavailable */
        }
    }
}
