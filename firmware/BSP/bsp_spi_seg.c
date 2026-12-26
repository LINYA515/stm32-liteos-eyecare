#include "bsp_spi_seg.h"

static volatile uint8_t g_segBuf[8] = {0x3FU, 0x3FU, 0x40U, 0x3FU, 0x3FU, 0x40U, 0x3FU, 0x3FU};
static volatile uint8_t g_scanIdx = 0U;

static uint8_t EncodeChar7Seg(char c)
{
    static const uint8_t digits[10] = {
        0x3FU, 0x06U, 0x5BU, 0x4FU, 0x66U,
        0x6DU, 0x7DU, 0x07U, 0x7FU, 0x6FU
    };
    if ((c >= '0') && (c <= '9')) {
        return digits[(uint8_t)(c - '0')];
    }
    switch (c) {
        case '-': return 0x40U;
        case '_': return 0x08U;
        case 'A': case 'a': return 0x77U;
        case 'b': case 'B': return 0x7CU;
        case 'C': return 0x39U;
        case 'c': return 0x58U;
        case 'd': case 'D': return 0x5EU;
        case 'E': case 'e': return 0x79U;
        case 'F': case 'f': return 0x71U;
        case 'H': case 'h': return 0x76U;
        case 'L': case 'l': return 0x38U;
        case 'n': case 'N': return 0x54U;
        case 'o': case 'O': return 0x5CU;
        case 'P': case 'p': return 0x73U;
        case 'r': case 'R': return 0x50U;
        case 'S': case 's': return 0x6DU;
        case 't': case 'T': return 0x78U;
        case 'U': case 'u': return 0x3EU;
        default:  return 0x00U;
    }
}

static void SPI1_Shift595(uint8_t seg)
{
    uint32_t guard = 256U;
    GPIOA->BRR = (1UL << 8U); /* RCK low */
    while (((SPI1->SR & SPI_SR_TXE) == 0U) && (guard > 0U)) { guard--; }
    SPI1->DR = seg;
    guard = 256U;
    while ((SPI1->SR & SPI_SR_BSY) && (guard > 0U)) { guard--; }
    GPIOA->BSRR = (1UL << 8U); /* RCK rising edge latches 74HC595 outputs */
    __NOP();
    GPIOA->BRR = (1UL << 8U);
}

void BSP_SPI_Seg_Init(void)
{
    /* PA5 (SPI1_SCK), PA7 (SPI1_MOSI) -> AF Push-Pull 50 MHz; PA8 (RCK) -> GPIO Push-Pull 50 MHz */
    GPIOA->CRL = (GPIOA->CRL & ~((0x0FUL << 20U) | (0x0FUL << 28U))) | (0x0BUL << 20U) | (0x0BUL << 28U);
    GPIOA->CRH = (GPIOA->CRH & ~0x0FUL) | 0x03UL;
    GPIOA->BRR = (1UL << 8U);

    /* PF8..PF15: Digit selects (Active-Low), Push-Pull 10 MHz, initially HIGH (all off) */
    GPIOF->CRH = 0x11111111UL;
    GPIOF->BSRR = 0xFF00UL;

    /* Hardware SPI1 Master: 8-bit, fPCLK2/16 (nominal 4.5 MHz), CPOL=0, CPHA=0, Software NSS */
    SPI1->CR1 = SPI_CR1_MSTR | SPI_CR1_BR_1 | SPI_CR1_BR_0 | SPI_CR1_SSM | SPI_CR1_SSI | SPI_CR1_SPE;

    /* TIM2: 1 ms update interrupt for flicker-free 125 Hz 8-digit multiplexing */
    TIM2->CR1  = 0U;
    TIM2->PSC  = TIMER_1MHZ_PSC;
    TIM2->ARR  = 999U;
    TIM2->EGR  = TIM_EGR_UG;
    TIM2->SR   = 0U;
    TIM2->DIER = TIM_DIER_UIE;
    NVIC_SetPriority(TIM2_IRQn, 6U);
    NVIC_EnableIRQ(TIM2_IRQn);
    TIM2->CR1  = TIM_CR1_CEN;
}

void TIM2_IRQHandler(void)
{
    if (TIM2->SR & TIM_SR_UIF) {
        uint8_t pos = g_scanIdx;
        TIM2->SR = (uint16_t)~TIM_SR_UIF;
        GPIOF->BSRR = 0xFF00UL; /* Blank all 8 digits */
        SPI1_Shift595(g_segBuf[pos]);
        GPIOF->BRR = (uint32_t)(1UL << (15U - pos)); /* Enable PF15..PF8 */
        g_scanIdx = (uint8_t)((pos + 1U) & 0x07U);
    }
}

void BSP_Seg_SetText(const char *str8)
{
    uint8_t tmp[8];
    uint8_t i = 0U;
    uint8_t out = 0U;

    while ((out < 8U) && (str8 != 0) && (str8[i] != '\0')) {
        uint8_t code = EncodeChar7Seg(str8[i]);
        i++;
        if (str8[i] == '.') {
            code |= 0x80U;
            i++;
        }
        tmp[out++] = code;
    }
    while (out < 8U) {
        tmp[out++] = 0x00U;
    }
    for (i = 0U; i < 8U; i++) {
        g_segBuf[i] = tmp[i];
    }
}

void BSP_Seg_GetRaw(uint8_t out_raw[8])
{
    uint8_t i;
    for (i = 0U; i < 8U; i++) {
        out_raw[i] = g_segBuf[i];
    }
}
