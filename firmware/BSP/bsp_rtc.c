#include "bsp_rtc.h"
#include "bsp_sys.h"

/*
 * RTC on the backup domain. LSE (32.768 kHz) is preferred for calendar accuracy;
 * LSI (~40 kHz, wide tolerance) is used only if LSE does not start.
 * At run time the driver checks that RTC_CNT actually advances; if it does not
 * (e.g. a simulator without an RTC model), timekeeping falls back to the
 * TIM6/SysTick millisecond base so that the application timeline stays valid.
 */

static uint32_t g_baseDaySec = 9UL * 3600UL;
static uint32_t g_baseMillis = 0U;
static uint32_t g_baseCnt = 0U;
static uint8_t  g_rtcRunning = 0U;
static uint8_t  g_rtcProbeDone = 0U;
static uint32_t g_probeStartCnt = 0U;
static uint8_t  g_clockSrc = 0U; /* 0 = none, 1 = LSE, 2 = LSI */

static void RTC_WaitSync(void)
{
    uint32_t guard = 4096U;
    while (((RTC->CRL & RTC_CRL_RTOFF) == 0U) && (guard > 0U)) { guard--; }
}

static uint32_t RTC_ReadCounter(void)
{
    uint16_t h1 = RTC->CNTH;
    uint16_t l  = RTC->CNTL;
    uint16_t h2 = RTC->CNTH;
    if (h1 != h2) {
        l = RTC->CNTL; /* low half rolled over between reads */
    }
    return ((uint32_t)h2 << 16U) | l;
}

static void RTC_WriteCounter(uint32_t cnt)
{
    RTC_WaitSync();
    RTC->CRL |= RTC_CRL_CNF;
    RTC->CNTH = (uint16_t)((cnt >> 16U) & 0xFFFFU);
    RTC->CNTL = (uint16_t)(cnt & 0xFFFFU);
    RTC->CRL &= (uint16_t)~RTC_CRL_CNF;
    RTC_WaitSync();
}

void BSP_RTC_Init(void)
{
    uint32_t guard;
    uint32_t prescaler = 32767U;

    PWR->CR |= PWR_CR_DBP;

    RCC->BDCR |= RCC_BDCR_LSEON;
    guard = BSP_GetMillis();
    while (((RCC->BDCR & RCC_BDCR_LSERDY) == 0U) && ((BSP_GetMillis() - guard) < 2500U)) { __NOP(); }
    if (RCC->BDCR & RCC_BDCR_LSERDY) {
        RCC->BDCR = (RCC->BDCR & ~RCC_BDCR_RTCSEL) | RCC_BDCR_RTCSEL_LSE | RCC_BDCR_RTCEN;
        g_clockSrc = 1U;
    } else {
        RCC->BDCR &= ~RCC_BDCR_LSEON;
        RCC->CSR |= RCC_CSR_LSION;
        guard = 20000U;
        while (((RCC->CSR & RCC_CSR_LSIRDY) == 0U) && (guard > 0U)) { guard--; }
        RCC->BDCR = (RCC->BDCR & ~RCC_BDCR_RTCSEL) | RCC_BDCR_RTCSEL_LSI | RCC_BDCR_RTCEN;
        prescaler = 39999U;
        g_clockSrc = 2U;
    }

    RTC->CRL &= (uint16_t)~RTC_CRL_RSF;
    guard = 4096U;
    while (((RTC->CRL & RTC_CRL_RSF) == 0U) && (guard > 0U)) { guard--; }

    RTC_WaitSync();
    RTC->CRL |= RTC_CRL_CNF;
    RTC->PRLH = (uint16_t)(prescaler >> 16U);
    RTC->PRLL = (uint16_t)(prescaler & 0xFFFFU);
    RTC->CRL &= (uint16_t)~RTC_CRL_CNF;
    RTC_WaitSync();

    RTC_WriteCounter(g_baseDaySec);
    g_baseCnt = g_baseDaySec;
    g_probeStartCnt = RTC_ReadCounter();
    g_baseMillis = BSP_GetMillis();
    g_rtcRunning = 0U;
    g_rtcProbeDone = 0U;
}

static void RTC_ProbeRunning(void)
{
    if (g_rtcProbeDone) {
        return;
    }
    if (RTC_ReadCounter() != g_probeStartCnt) {
        g_rtcRunning = 1U;
        g_rtcProbeDone = 1U;
    } else if ((BSP_GetMillis() - g_baseMillis) > 2500U) {
        g_rtcRunning = 0U; /* counter frozen for > 2 s: no RTC clock present */
        g_rtcProbeDone = 1U;
    }
}

void BSP_RTC_SetHMS(uint8_t hour, uint8_t min, uint8_t sec)
{
    uint32_t total = ((uint32_t)(hour % 24U) * 3600UL) +
                     ((uint32_t)(min % 60U) * 60UL) +
                     (uint32_t)(sec % 60U);
    g_baseDaySec = total;
    g_baseCnt = total;
    g_baseMillis = BSP_GetMillis();
    RTC_WriteCounter(total);
}

uint32_t BSP_RTC_GetDaySeconds(void)
{
    RTC_ProbeRunning();
    if (g_rtcRunning) {
        return RTC_ReadCounter() % 86400UL;
    }
    return (g_baseDaySec + (BSP_GetMillis() - g_baseMillis) / 1000UL) % 86400UL;
}

uint8_t BSP_RTC_GetSource(void)
{
    RTC_ProbeRunning();
    return g_rtcRunning ? g_clockSrc : 0U;
}

void BSP_RTC_FormatHMS(char out_hms[9])
{
    uint32_t s = BSP_RTC_GetDaySeconds();
    uint32_t h = s / 3600UL;
    uint32_t m = (s / 60UL) % 60UL;
    uint32_t sec = s % 60UL;

    out_hms[0] = (char)('0' + (h / 10UL));
    out_hms[1] = (char)('0' + (h % 10UL));
    out_hms[2] = ':';
    out_hms[3] = (char)('0' + (m / 10UL));
    out_hms[4] = (char)('0' + (m % 10UL));
    out_hms[5] = ':';
    out_hms[6] = (char)('0' + (sec / 10UL));
    out_hms[7] = (char)('0' + (sec % 10UL));
    out_hms[8] = '\0';
}
