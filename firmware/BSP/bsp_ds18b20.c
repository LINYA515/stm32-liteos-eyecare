#include "bsp_ds18b20.h"
#include "bsp_sys.h"

/*
 * DS18B20 1-Wire driver on PG11 (open-drain, external 4.7 kOhm pull-up).
 *
 * Bus timing follows the DS18B20 datasheet (standard speed):
 *   reset low >= 480 us, presence sampled 70 us after release,
 *   write-1: low 6 us / write-0: low 60 us, read slot: low 6 us, sample at ~15 us.
 *
 * Conversion is non-blocking: the caller alternates "start conversion" and
 * "read scratchpad"; with a 400 ms task period the read happens >= 800 ms
 * after Convert T, which exceeds the 750 ms max conversion time at 12 bit.
 *
 * Simulation path: when the UART4 SimBridge injects a temperature or a fault
 * (BSP_DS18B20_SimSetTemp / SimSetFault), the driver switches to an injected
 * 9-byte scratchpad that is still validated by the same CRC-8 check.
 */

#define OW_PIN_MASK     (1UL << 11U)
#define OW_LOW()        (GPIOG->BRR = OW_PIN_MASK)
#define OW_RELEASE()    (GPIOG->BSRR = OW_PIN_MASK)
#define OW_READ()       ((GPIOG->IDR & OW_PIN_MASK) != 0U)

#define CMD_SKIP_ROM    0xCCU
#define CMD_CONVERT_T   0x44U
#define CMD_READ_SCR    0xBEU

static uint8_t g_simScratchpad[9];
static volatile uint8_t g_simFaultMode = DS18B20_OK;
static volatile uint8_t g_simActive = 0U;
static uint8_t g_convPending = 0U;

uint8_t BSP_DS18B20_CalcCRC8(const uint8_t *data, uint8_t len)
{
    uint8_t crc = 0U;
    uint8_t i, bit;

    for (i = 0U; i < len; i++) {
        uint8_t inbyte = data[i];
        for (bit = 0U; bit < 8U; bit++) {
            uint8_t mix = (uint8_t)((crc ^ inbyte) & 0x01U);
            crc >>= 1U;
            if (mix) {
                crc ^= 0x8CU; /* Dallas/Maxim x^8 + x^5 + x^4 + 1 (reflected) */
            }
            inbyte >>= 1U;
        }
    }
    return crc;
}

static void RebuildScratchpad(int16_t tenths_c)
{
    /* Quantise to the 12-bit LSB (1/16 C) with round-to-nearest, as the sensor's ADC does. */
    int32_t num = (int32_t)tenths_c * 16;
    int32_t raw16 = (num >= 0) ? ((num + 5) / 10) : ((num - 5) / 10);
    uint16_t u16 = (uint16_t)raw16;

    g_simScratchpad[0] = (uint8_t)(u16 & 0xFFU);
    g_simScratchpad[1] = (uint8_t)((u16 >> 8U) & 0xFFU);
    g_simScratchpad[2] = 0x4BU; /* TH */
    g_simScratchpad[3] = 0x46U; /* TL */
    g_simScratchpad[4] = 0x7FU; /* 12-bit resolution */
    g_simScratchpad[5] = 0xFFU;
    g_simScratchpad[6] = 0x0CU;
    g_simScratchpad[7] = 0x10U;
    g_simScratchpad[8] = BSP_DS18B20_CalcCRC8(g_simScratchpad, 8U);
}

static uint8_t OW_Reset(void)
{
    uint8_t presence;
    uint32_t primask;

    OW_LOW();
    BSP_DelayUs(490U);
    primask = __get_PRIMASK();
    __disable_irq();
    OW_RELEASE();
    BSP_DelayUs(70U);
    presence = (uint8_t)(OW_READ() ? 0U : 1U); /* slave pulls low = present */
    __set_PRIMASK(primask);
    BSP_DelayUs(420U);
    return presence;
}

static void OW_WriteBit(uint8_t bit)
{
    uint32_t primask = __get_PRIMASK();
    __disable_irq();
    OW_LOW();
    if (bit) {
        BSP_DelayUs(6U);
        OW_RELEASE();
        BSP_DelayUs(64U);
    } else {
        BSP_DelayUs(60U);
        OW_RELEASE();
        BSP_DelayUs(10U);
    }
    __set_PRIMASK(primask);
}

static uint8_t OW_ReadBit(void)
{
    uint8_t bit;
    uint32_t primask = __get_PRIMASK();
    __disable_irq();
    OW_LOW();
    BSP_DelayUs(6U);
    OW_RELEASE();
    BSP_DelayUs(9U);
    bit = (uint8_t)(OW_READ() ? 1U : 0U);
    __set_PRIMASK(primask);
    BSP_DelayUs(55U);
    return bit;
}

static void OW_WriteByte(uint8_t v)
{
    uint8_t i;
    for (i = 0U; i < 8U; i++) {
        OW_WriteBit((uint8_t)(v & 0x01U));
        v >>= 1U;
    }
}

static uint8_t OW_ReadByte(void)
{
    uint8_t i, v = 0U;
    for (i = 0U; i < 8U; i++) {
        v >>= 1U;
        if (OW_ReadBit()) {
            v |= 0x80U;
        }
    }
    return v;
}

void BSP_DS18B20_Init(void)
{
    /* PG11 -> open-drain output 10 MHz, idle released (high via pull-up) */
    GPIOG->CRH = (GPIOG->CRH & ~(0x0FUL << 12U)) | (0x05UL << 12U);
    OW_RELEASE();
    RebuildScratchpad(254);
    g_convPending = 0U;
}

static uint8_t ValidateScratchpad(const uint8_t rx[9], int16_t *out_tenths_c)
{
    uint8_t i, all00 = 1U, allFF = 1U;
    int16_t raw;

    for (i = 0U; i < 9U; i++) {
        if (rx[i] != 0x00U) { all00 = 0U; }
        if (rx[i] != 0xFFU) { allFF = 0U; }
    }
    /* An all-zero frame has CRC 0 and would pass the CRC test; reject it explicitly. */
    if (all00 || allFF) {
        return DS18B20_ERR_PRESENCE;
    }
    if (BSP_DS18B20_CalcCRC8(rx, 8U) != rx[8]) {
        return DS18B20_ERR_CRC;
    }
    raw = (int16_t)((uint16_t)rx[0] | ((uint16_t)rx[1] << 8U));
    if ((raw < -55 * 16) || (raw > 125 * 16)) {
        return DS18B20_ERR_RANGE;
    }
    if (out_tenths_c) {
        /* raw LSB = 0.0625 C; convert to 0.1 C with round-to-nearest (truncation biased readings by up to -0.1 C) */
        int32_t num = (int32_t)raw * 10;
        *out_tenths_c = (int16_t)((num >= 0) ? ((num + 8) / 16) : ((num - 8) / 16));
    }
    return DS18B20_OK;
}

uint8_t BSP_DS18B20_ReadTempTenths(int16_t *out_tenths_c)
{
    uint8_t rx[9];
    uint8_t i;

    if (g_simActive) {
        if (g_simFaultMode == DS18B20_ERR_PRESENCE) {
            return DS18B20_ERR_PRESENCE;
        }
        for (i = 0U; i < 9U; i++) {
            rx[i] = g_simScratchpad[i];
        }
        if (g_simFaultMode == DS18B20_ERR_CRC) {
            rx[8] ^= 0x5AU; /* corrupt the CRC byte to emulate a bit error on the bus */
        }
        return ValidateScratchpad(rx, out_tenths_c);
    }

    /* Physical bus: phase 1 = start conversion, phase 2 = read result. */
    if (!g_convPending) {
        if (!OW_Reset()) {
            return DS18B20_ERR_PRESENCE;
        }
        OW_WriteByte(CMD_SKIP_ROM);
        OW_WriteByte(CMD_CONVERT_T);
        g_convPending = 1U;
        return DS18B20_BUSY;
    }

    g_convPending = 0U;
    if (!OW_Reset()) {
        return DS18B20_ERR_PRESENCE;
    }
    OW_WriteByte(CMD_SKIP_ROM);
    OW_WriteByte(CMD_READ_SCR);
    for (i = 0U; i < 9U; i++) {
        rx[i] = OW_ReadByte();
    }
    return ValidateScratchpad(rx, out_tenths_c);
}

void BSP_DS18B20_SimSetTemp(int16_t tenths_c)
{
    if (tenths_c < -550) { tenths_c = -550; }
    if (tenths_c > 1250) { tenths_c = 1250; }
    RebuildScratchpad(tenths_c);
    g_simActive = 1U;
}

void BSP_DS18B20_SimSetFault(uint8_t fault_mode)
{
    g_simFaultMode = fault_mode;
    g_simActive = 1U;
}
