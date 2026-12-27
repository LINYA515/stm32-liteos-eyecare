#include "board_pins.h"
#include "bsp_sys.h"
#include "bsp_guard.h"

/* BKP DR1 holds the boot counter. DR2:DR3 hold the CRC of its tagged word.
 * This record is independent of the RTC and the parameter EEPROM. */
static uint32_t BootCRC(uint16_t count)
{
    CRC->CR = CRC_CR_RESET;
    CRC->DR = 0xEC010000UL | count;
    return CRC->DR;
}

uint16_t BSP_Guard_Boots(void)
{
    return (uint16_t)BKP->DR1;
}

uint8_t BSP_Guard_RecordValid(void)
{
    uint32_t stored = (uint32_t)BKP->DR2 | ((uint32_t)BKP->DR3 << 16U);
    return stored == BootCRC(BSP_Guard_Boots());
}

uint8_t BSP_Guard_LowSupply(void)
{
    return (PWR->CSR & PWR_CSR_PVDO) != 0U;
}

void BSP_Guard_Init(void)
{
    RCC->AHBENR |= RCC_AHBENR_CRCEN;
    RCC->APB1ENR |= RCC_APB1ENR_DACEN | RCC_APB1ENR_BKPEN | RCC_APB1ENR_PWREN;
    GPIOA->CRL &= ~(15UL << 16U);   /* PA4: analog, PA5 stays SPI1 SCK */
    DAC->CR = DAC_CR_EN1;
    PWR->CR = (PWR->CR & ~PWR_CR_PLS) | PWR_CR_DBP | PWR_CR_PLS_2V9 | PWR_CR_PVDE;
    BSP_DelayUs(100U);
    if (!BSP_Guard_LowSupply()) {
        uint16_t count = BSP_Guard_RecordValid() ? (uint16_t)(BSP_Guard_Boots() + 1U) : 1U;
        uint32_t crc = BootCRC(count);
        BKP->DR1 = count;
        BKP->DR2 = (uint16_t)crc;
        BKP->DR3 = (uint16_t)(crc >> 16U);
    }
}

void BSP_Guard_DAC(uint8_t duty)
{
    /* 0..100 percent AFTER standby and NTC limits. Monitor with a high-Z input. */
    DAC->DHR12R1 = (4095UL * duty + 50U) / 100U;
}

/* Each thread owns one byte. Only Task_Comm clears them and reloads IWDG. */
static volatile uint8_t seen[6];
static uint32_t feeds;
static volatile uint8_t omit_light;

void BSP_Guard_OmitLight(void)
{
    uint32_t irq = __get_PRIMASK();
    __disable_irq();
    omit_light = 1U;
    seen[0] = 0U;
    __set_PRIMASK(irq);
}

void BSP_Guard_Beat(uint8_t task)
{
    if (task < 6U && (task != 0U || !omit_light)) { seen[task] = 1U; }
}

uint32_t BSP_Guard_Feeds(void)
{
    return feeds;
}

void BSP_Guard_Poll(void)
{
    static uint8_t armed;
    uint32_t irq;
    uint8_t i;
    if (!armed) {
        /* Start in Task_Comm, after startup waits. 40 kHz nominal / 256, 1000 ticks. */
        uint32_t wait = 100000U;
        RCC->CSR |= RCC_CSR_LSION;
        while (!(RCC->CSR & RCC_CSR_LSIRDY) && --wait) { }
        if (!wait) { return; }
        IWDG->KR = 0x5555U;
        IWDG->PR = 6U;
        IWDG->RLR = 999U;
        wait = 100000U;
        while ((IWDG->SR & (IWDG_SR_PVU | IWDG_SR_RVU)) && --wait) { }
        if (!wait) { return; }
        IWDG->KR = 0xAAAAU;
        IWDG->KR = 0xCCCCU;
        armed = 1U;
    }
    for (i = 0U; i < 6U; i++) {
        if (!seen[i]) { return; }
    }
    irq = __get_PRIMASK();
    __disable_irq();
    for (i = 0U; i < 6U; i++) { seen[i] = 0U; }
    __set_PRIMASK(irq);
    IWDG->KR = 0xAAAAU;
    feeds++;
}
