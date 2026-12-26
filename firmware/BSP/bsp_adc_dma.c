#include "bsp_adc_dma.h"

/*
 * Dual-channel DMA1_Channel1 circular destination buffer:
 * [0] -> ADC1_IN2 (PA2 Photoresistor LDR: brighter light -> lower resistance -> lower ADC code)
 * [1] -> ADC1_IN3 (PA3 Potentiometer: 0..4095)
 */
static volatile uint16_t g_adcDmaBuf[2] = {2560U, 2048U};

void BSP_ADC_DMA_Init(void)
{
    uint32_t timeout;

    /* PA2, PA3 -> Analog Input (MODE=00, CNF=00) */
    GPIOA->CRL &= ~(0xFFUL << 8U);

    /* Configure DMA1_Channel1: ADC1->DR to g_adcDmaBuf[2], 16-bit circular */
    DMA1_Channel1->CCR = 0U;
    DMA1_Channel1->CPAR = (uint32_t)&(ADC1->DR);
    DMA1_Channel1->CMAR = (uint32_t)&g_adcDmaBuf[0];
    DMA1_Channel1->CNDTR = 2U;
    DMA1_Channel1->CCR = DMA_CCR_PL_1 | DMA_CCR_MSIZE_0 | DMA_CCR_PSIZE_0 |
                         DMA_CCR_MINC | DMA_CCR_CIRC | DMA_CCR_EN;

    /* Configure ADC1: Scan + Continuous + DMA, 239.5 cycles sample time on CH2 & CH3 */
    ADC1->CR1 = ADC_CR1_SCAN;
    ADC1->CR2 = ADC_CR2_DMA | ADC_CR2_CONT | ADC_CR2_EXTTRIG | (7UL << 17U); /* SWSTART */
    ADC1->SMPR2 = (7UL << 6U) | (7UL << 9U);
    ADC1->SQR1  = (1UL << 20U);              /* L = 1 -> 2 conversions */
    ADC1->SQR3  = (2UL << 0U) | (3UL << 5U); /* Rank 1 = CH2, Rank 2 = CH3 */

    ADC1->CR2 |= ADC_CR2_ADON;
    for (timeout = 0U; timeout < 128U; timeout++) { __NOP(); }

    ADC1->CR2 |= ADC_CR2_RSTCAL;
    timeout = 1024U;
    while ((ADC1->CR2 & ADC_CR2_RSTCAL) && (timeout > 0U)) { timeout--; }

    ADC1->CR2 |= ADC_CR2_CAL;
    timeout = 1024U;
    while ((ADC1->CR2 & ADC_CR2_CAL) && (timeout > 0U)) { timeout--; }

    /* Start continuous conversion */
    ADC1->CR2 |= ADC_CR2_ADON | ADC_CR2_SWSTART;
}

uint16_t BSP_ADC_GetRawLDR(void)
{
    return (uint16_t)(g_adcDmaBuf[0] & 0x0FFFU);
}

uint16_t BSP_ADC_GetRawPot(void)
{
    return (uint16_t)(g_adcDmaBuf[1] & 0x0FFFU);
}

uint16_t BSP_ADC_GetAmbientLux(void)
{
    /* Board LDR pull-up divider: D=4095 -> 0 lux, D=0 -> 1200 lux */
    uint32_t code = BSP_ADC_GetRawLDR();
    uint32_t inv = 4095UL - code;
    return (uint16_t)((inv * 1200UL + 2047UL) / 4095UL);
}

uint8_t BSP_ADC_GetPotPercent(void)
{
    uint32_t code = BSP_ADC_GetRawPot();
    return (uint8_t)((code * 100UL + 2047UL) / 4095UL);
}

void BSP_ADC_SimSetLux(uint16_t lux)
{
    uint32_t clamped = (lux > 1200U) ? 1200UL : (uint32_t)lux;
    uint32_t code = 4095UL - ((clamped * 4095UL + 600UL) / 1200UL);
    g_adcDmaBuf[0] = (uint16_t)code;
}

void BSP_ADC_SimSetPotRaw(uint16_t pot_raw)
{
    g_adcDmaBuf[1] = (pot_raw > 4095U) ? 4095U : pot_raw;
}
