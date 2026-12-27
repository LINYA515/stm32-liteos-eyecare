#include "bsp_i2c_oled.h"
#include "bsp_guard.h"
#include "bsp_sys.h"

#define SSD1306_I2C_ADDR  0x78U
#define EEPROM_I2C_ADDR   0xA0U

static uint8_t g_oledFb[1024];
static volatile uint8_t g_oledDirty = 1U;

/* Standard 5x7 ASCII Font (0x20..0x7E) */
static const uint8_t g_font5x7[95][5] = {
    {0x00,0x00,0x00,0x00,0x00}, {0x00,0x00,0x5F,0x00,0x00}, {0x00,0x07,0x00,0x07,0x00},
    {0x14,0x7F,0x14,0x7F,0x14}, {0x24,0x2A,0x7F,0x2A,0x12}, {0x23,0x13,0x08,0x64,0x62},
    {0x36,0x49,0x55,0x22,0x50}, {0x00,0x05,0x03,0x00,0x00}, {0x00,0x1C,0x22,0x41,0x00},
    {0x00,0x41,0x22,0x1C,0x00}, {0x14,0x08,0x3E,0x08,0x14}, {0x08,0x08,0x3E,0x08,0x08},
    {0x00,0x50,0x30,0x00,0x00}, {0x08,0x08,0x08,0x08,0x08}, {0x00,0x60,0x60,0x00,0x00},
    {0x20,0x10,0x08,0x04,0x02}, {0x3E,0x51,0x49,0x45,0x3E}, {0x00,0x42,0x7F,0x40,0x00},
    {0x42,0x61,0x51,0x49,0x46}, {0x21,0x41,0x45,0x4B,0x31}, {0x18,0x14,0x12,0x7F,0x10},
    {0x27,0x45,0x45,0x45,0x39}, {0x3C,0x4A,0x49,0x49,0x30}, {0x01,0x71,0x09,0x05,0x03},
    {0x36,0x49,0x49,0x49,0x36}, {0x06,0x49,0x49,0x29,0x1E}, {0x00,0x36,0x36,0x00,0x00},
    {0x00,0x56,0x36,0x00,0x00}, {0x08,0x14,0x22,0x41,0x00}, {0x14,0x14,0x14,0x14,0x14},
    {0x00,0x41,0x22,0x14,0x08}, {0x02,0x01,0x51,0x09,0x06}, {0x32,0x49,0x79,0x41,0x3E},
    {0x7E,0x11,0x11,0x11,0x7E}, {0x7F,0x49,0x49,0x49,0x36}, {0x3E,0x41,0x41,0x41,0x22},
    {0x7F,0x41,0x41,0x22,0x1C}, {0x7F,0x49,0x49,0x49,0x41}, {0x7F,0x09,0x09,0x09,0x01},
    {0x3E,0x41,0x49,0x49,0x7A}, {0x7F,0x08,0x08,0x08,0x7F}, {0x00,0x41,0x7F,0x41,0x00},
    {0x20,0x40,0x41,0x3F,0x01}, {0x7F,0x08,0x14,0x22,0x41}, {0x7F,0x40,0x40,0x40,0x40},
    {0x7F,0x02,0x0C,0x02,0x7F}, {0x7F,0x04,0x08,0x10,0x7F}, {0x3E,0x41,0x41,0x41,0x3E},
    {0x7F,0x09,0x09,0x09,0x06}, {0x3E,0x41,0x51,0x21,0x5E}, {0x7F,0x09,0x19,0x29,0x46},
    {0x46,0x49,0x49,0x49,0x31}, {0x01,0x01,0x7F,0x01,0x01}, {0x3F,0x40,0x40,0x40,0x3F},
    {0x1F,0x20,0x40,0x20,0x1F}, {0x3F,0x40,0x38,0x40,0x3F}, {0x63,0x14,0x08,0x14,0x63},
    {0x07,0x08,0x70,0x08,0x07}, {0x61,0x51,0x49,0x45,0x43}, {0x00,0x7F,0x41,0x41,0x00},
    {0x02,0x04,0x08,0x10,0x20}, {0x00,0x41,0x41,0x7F,0x00}, {0x04,0x02,0x01,0x02,0x04},
    {0x40,0x40,0x40,0x40,0x40}, {0x00,0x01,0x02,0x04,0x00}, {0x20,0x54,0x54,0x54,0x78},
    {0x7F,0x48,0x44,0x44,0x38}, {0x38,0x44,0x44,0x44,0x20}, {0x38,0x44,0x44,0x48,0x7F},
    {0x38,0x54,0x54,0x54,0x18}, {0x08,0x7E,0x09,0x01,0x02}, {0x0C,0x52,0x52,0x52,0x3E},
    {0x7F,0x08,0x04,0x04,0x78}, {0x00,0x44,0x7D,0x40,0x00}, {0x20,0x40,0x44,0x3D,0x00},
    {0x7F,0x10,0x28,0x44,0x00}, {0x00,0x41,0x7F,0x40,0x00}, {0x7C,0x04,0x18,0x04,0x78},
    {0x7C,0x08,0x04,0x04,0x78}, {0x38,0x44,0x44,0x44,0x38}, {0x7C,0x14,0x14,0x14,0x08},
    {0x08,0x14,0x14,0x18,0x7C}, {0x7C,0x08,0x04,0x04,0x08}, {0x48,0x54,0x54,0x54,0x20},
    {0x04,0x3F,0x44,0x40,0x20}, {0x3C,0x40,0x40,0x20,0x7C}, {0x1C,0x20,0x40,0x20,0x1C},
    {0x3C,0x40,0x30,0x40,0x3C}, {0x44,0x28,0x10,0x28,0x44}, {0x0C,0x50,0x50,0x50,0x3C},
    {0x44,0x64,0x54,0x4C,0x44}, {0x00,0x08,0x36,0x41,0x00}, {0x00,0x00,0x7F,0x00,0x00},
    {0x00,0x41,0x36,0x08,0x00}, {0x10,0x08,0x08,0x10,0x08}
};

#define I2C_GUARD 6000U

static uint8_t I2C1_WaitFlag(volatile uint32_t *reg, uint32_t flag)
{
    uint32_t guard = I2C_GUARD;
    while (((*reg & flag) == 0U) && (guard > 0U)) { guard--; }
    return (uint8_t)(guard > 0U);
}

static uint8_t I2C1_StartAddr(uint8_t addr8)
{
    I2C1->CR1 |= I2C_CR1_START;
    if (!I2C1_WaitFlag(&I2C1->SR1, I2C_SR1_SB)) { I2C1->CR1 |= I2C_CR1_STOP; return 0U; }
    I2C1->DR = addr8;
    if (!I2C1_WaitFlag(&I2C1->SR1, I2C_SR1_ADDR)) {
        I2C1->SR1 &= (uint16_t)~I2C_SR1_AF;
        I2C1->CR1 |= I2C_CR1_STOP;
        return 0U; /* no ACK from slave */
    }
    return 1U;
}

static uint8_t I2C1_WriteReg(uint8_t dev_addr, uint8_t reg_addr, const uint8_t *buf, uint16_t len)
{
    uint16_t i;

    if (!I2C1_StartAddr(dev_addr)) { return 0U; }
    (void)I2C1->SR1;
    (void)I2C1->SR2;

    I2C1->DR = reg_addr;
    if (!I2C1_WaitFlag(&I2C1->SR1, I2C_SR1_TXE)) { I2C1->CR1 |= I2C_CR1_STOP; return 0U; }

    for (i = 0U; i < len; i++) {
        I2C1->DR = buf[i];
        if (!I2C1_WaitFlag(&I2C1->SR1, I2C_SR1_TXE)) { I2C1->CR1 |= I2C_CR1_STOP; return 0U; }
    }
    /* EV8_2: a timeout on the last byte must propagate to the caller. */
    uint8_t complete = I2C1_WaitFlag(&I2C1->SR1, I2C_SR1_BTF);
    I2C1->CR1 |= I2C_CR1_STOP;
    return complete;
}

/* Single-byte random read (RM0008 one-byte reception sequence). */
static uint8_t I2C1_ReadRegByte(uint8_t dev_addr, uint8_t reg_addr, uint8_t *out)
{
    if (!I2C1_StartAddr(dev_addr)) { return 0U; }
    (void)I2C1->SR1;
    (void)I2C1->SR2;
    I2C1->DR = reg_addr;
    if (!I2C1_WaitFlag(&I2C1->SR1, I2C_SR1_BTF)) { I2C1->CR1 |= I2C_CR1_STOP; return 0U; }

    if (!I2C1_StartAddr((uint8_t)(dev_addr | 0x01U))) { return 0U; }
    I2C1->CR1 &= (uint16_t)~I2C_CR1_ACK;  /* NACK the single byte */
    uint32_t primask = __get_PRIMASK();
    __disable_irq();
    (void)I2C1->SR1;
    (void)I2C1->SR2;                       /* clear ADDR and schedule STOP atomically */
    I2C1->CR1 |= I2C_CR1_STOP;
    __set_PRIMASK(primask);
    if (!I2C1_WaitFlag(&I2C1->SR1, I2C_SR1_RXNE)) {
        I2C1->CR1 |= I2C_CR1_ACK;
        return 0U;
    }
    *out = (uint8_t)I2C1->DR;
    I2C1->CR1 |= I2C_CR1_ACK;
    return 1U;
}

static void SSD1306_WriteCmd(uint8_t cmd)
{
    (void)I2C1_WriteReg(SSD1306_I2C_ADDR, 0x00U, &cmd, 1U);
}

void BSP_I2C_OLED_Init(void)
{
    static const uint8_t init_seq[] = {
        0xAEU, 0x20U, 0x02U, 0xB0U, 0xC8U, 0x00U, 0x10U, 0x40U,
        0x81U, 0xCFU, 0xA1U, 0xA6U, 0xA8U, 0x3FU, 0xA4U, 0xD3U,
        0x00U, 0xD5U, 0xF0U, 0xD9U, 0x22U, 0xDAU, 0x12U, 0xDBU,
        0x20U, 0x8DU, 0x14U, 0xAFU
    };
    uint16_t i;

    /* PB6 (I2C1_SCL), PB7 (I2C1_SDA) -> AF Open-Drain 50 MHz (avoids PB8 buzzer conflict) */
    GPIOB->CRL = (GPIOB->CRL & ~(0xFFUL << 24U)) | (0xFFUL << 24U);

    I2C1->CR1 = I2C_CR1_SWRST;
    I2C1->CR1 = 0U;
    uint32_t pclk_mhz = APB1_CLK_HZ / 1000000UL;
    I2C1->CR2 = pclk_mhz;
    if (pclk_mhz >= 8U) {
        /* Fast mode, duty 2:1. Round up CCR so SCL does not exceed 400 kHz. */
        I2C1->CCR = I2C_CCR_FS | ((APB1_CLK_HZ + 1199999UL) / 1200000UL);
        I2C1->TRISE = (pclk_mhz * 300U) / 1000U + 1U;
    } else {
        /* PLL unavailable: PCLK1 = 4 MHz, standard mode at 100 kHz. */
        I2C1->CCR = APB1_CLK_HZ / 200000UL;
        I2C1->TRISE = pclk_mhz + 1U;
    }
    I2C1->CR1 = I2C_CR1_PE;

    for (i = 0U; i < sizeof(init_seq); i++) {
        SSD1306_WriteCmd(init_seq[i]);
    }
    BSP_OLED_Clear();
    BSP_OLED_Flush();
}

void BSP_OLED_Clear(void)
{
    uint16_t i;
    for (i = 0U; i < 1024U; i++) {
        g_oledFb[i] = 0U;
    }
}

void BSP_OLED_SetPixel(uint8_t x, uint8_t y, uint8_t color)
{
    uint16_t idx;
    uint8_t mask;
    if ((x >= 128U) || (y >= 64U)) {
        return;
    }
    idx = (uint16_t)(((uint16_t)(y >> 3U) << 7U) | x);
    mask = (uint8_t)(1U << (y & 7U));
    if (color) {
        g_oledFb[idx] |= mask;
    } else {
        g_oledFb[idx] &= (uint8_t)~mask;
    }
}

void BSP_OLED_FillRect(uint8_t x, uint8_t y, uint8_t w, uint8_t h, uint8_t color)
{
    uint8_t ix, iy;
    for (iy = 0U; iy < h; iy++) {
        for (ix = 0U; ix < w; ix++) {
            BSP_OLED_SetPixel((uint8_t)(x + ix), (uint8_t)(y + iy), color);
        }
    }
}

void BSP_OLED_DrawRect(uint8_t x, uint8_t y, uint8_t w, uint8_t h, uint8_t color)
{
    uint8_t i;
    if ((w == 0U) || (h == 0U)) { return; }
    for (i = 0U; i < w; i++) {
        BSP_OLED_SetPixel((uint8_t)(x + i), y, color);
        BSP_OLED_SetPixel((uint8_t)(x + i), (uint8_t)(y + h - 1U), color);
    }
    for (i = 0U; i < h; i++) {
        BSP_OLED_SetPixel(x, (uint8_t)(y + i), color);
        BSP_OLED_SetPixel((uint8_t)(x + w - 1U), (uint8_t)(y + i), color);
    }
}

void BSP_OLED_DrawProgressBar(uint8_t x, uint8_t y, uint8_t w, uint8_t h, uint8_t pct)
{
    uint8_t fill_w;
    if (pct > 100U) { pct = 100U; }
    BSP_OLED_DrawRect(x, y, w, h, 1U);
    if (w > 4U && h > 4U) {
        fill_w = (uint8_t)(((uint16_t)(w - 4U) * pct) / 100U);
        if (fill_w > 0U) {
            BSP_OLED_FillRect((uint8_t)(x + 2U), (uint8_t)(y + 2U), fill_w, (uint8_t)(h - 4U), 1U);
        }
    }
}

void BSP_OLED_DrawChar(uint8_t x, uint8_t y, char c, uint8_t invert)
{
    uint8_t col, row, bits;
    if ((c < 0x20) || (c > 0x7E)) {
        c = '?';
    }
    for (col = 0U; col < 5U; col++) {
        bits = g_font5x7[(uint8_t)(c - 0x20)][col];
        for (row = 0U; row < 8U; row++) {
            uint8_t on = (row < 7U) ? (uint8_t)((bits >> row) & 1U) : 0U;
            if (invert) { on = (uint8_t)!on; }
            BSP_OLED_SetPixel((uint8_t)(x + col), (uint8_t)(y + row), on);
        }
    }
    for (row = 0U; row < 8U; row++) {
        BSP_OLED_SetPixel((uint8_t)(x + 5U), (uint8_t)(y + row), invert ? 1U : 0U);
    }
}

void BSP_OLED_DrawStr(uint8_t x, uint8_t y, const char *str, uint8_t invert)
{
    uint8_t cx = x;
    while ((str != 0) && (*str != '\0') && (cx <= 122U)) {
        BSP_OLED_DrawChar(cx, y, *str, invert);
        cx = (uint8_t)(cx + 6U);
        str++;
    }
}

void BSP_OLED_DrawStr2X(uint8_t x, uint8_t y, const char *str)
{
    uint8_t cx = x;
    while ((str != 0) && (*str != '\0') && (cx <= 116U)) {
        char c = *str++;
        uint8_t col, row;
        if ((c < 0x20) || (c > 0x7E)) { c = '?'; }
        for (col = 0U; col < 5U; col++) {
            uint8_t bits = g_font5x7[(uint8_t)(c - 0x20)][col];
            for (row = 0U; row < 7U; row++) {
                uint8_t on = (uint8_t)((bits >> row) & 1U);
                uint8_t px = (uint8_t)(cx + col * 2U);
                uint8_t py = (uint8_t)(y + row * 2U);
                BSP_OLED_SetPixel(px, py, on);
                BSP_OLED_SetPixel((uint8_t)(px + 1U), py, on);
                BSP_OLED_SetPixel(px, (uint8_t)(py + 1U), on);
                BSP_OLED_SetPixel((uint8_t)(px + 1U), (uint8_t)(py + 1U), on);
            }
        }
        cx = (uint8_t)(cx + 12U);
    }
}

void BSP_OLED_Flush(void)
{
    uint8_t page;
    for (page = 0U; page < 8U; page++) {
        SSD1306_WriteCmd((uint8_t)(0xB0U + page));
        SSD1306_WriteCmd(0x00U);
        SSD1306_WriteCmd(0x10U);
        if (!I2C1_WriteReg(SSD1306_I2C_ADDR, 0x40U, &g_oledFb[(uint16_t)page * 128U], 128U)) {
            break;
        }
    }
    g_oledDirty = 1U;
}

uint8_t BSP_OLED_IsDirty(void)
{
    return g_oledDirty;
}

void BSP_OLED_ClearDirty(void)
{
    g_oledDirty = 0U;
}

static char NibbleHex(uint8_t v)
{
    v &= 0x0FU;
    return (v < 10U) ? (char)('0' + v) : (char)('A' + (v - 10U));
}

uint16_t BSP_OLED_EncodeRLE(char *out_buf, uint16_t max_len)
{
    uint16_t i = 0U;
    uint16_t pos = 0U;

    while (i < 1024U) {
        uint8_t val = g_oledFb[i];
        uint16_t run = 1U;
        while (((i + run) < 1024U) && (g_oledFb[i + run] == val) && (run < 255U)) {
            run++;
        }
        if ((val == 0x00U) && (run >= 2U)) {
            if ((pos + 3U) >= max_len) { break; }
            out_buf[pos++] = 'Z';
            out_buf[pos++] = NibbleHex((uint8_t)(run >> 4U));
            out_buf[pos++] = NibbleHex((uint8_t)run);
        } else if (run >= 3U) {
            if ((pos + 5U) >= max_len) { break; }
            out_buf[pos++] = 'R';
            out_buf[pos++] = NibbleHex((uint8_t)(run >> 4U));
            out_buf[pos++] = NibbleHex((uint8_t)run);
            out_buf[pos++] = NibbleHex((uint8_t)(val >> 4U));
            out_buf[pos++] = NibbleHex(val);
        } else {
            uint16_t k;
            for (k = 0U; k < run; k++) {
                if ((pos + 2U) >= max_len) { break; }
                out_buf[pos++] = NibbleHex((uint8_t)(val >> 4U));
                out_buf[pos++] = NibbleHex(val);
            }
        }
        i = (uint16_t)(i + run);
    }
    if (pos < max_len) {
        out_buf[pos] = '\0';
    }
    return pos;
}

/* 24LC02: 8-byte page buffer, max 5 ms internal write cycle (tWC). */
uint8_t BSP_EEPROM_WriteBytes(uint8_t mem_addr, const uint8_t *data, uint8_t len)
{
    uint8_t done = 0U;
    while (done < len) {
        uint8_t addr = (uint8_t)(mem_addr + done);
        uint8_t room = (uint8_t)(8U - (addr & 0x07U));
        uint8_t chunk = (uint8_t)(((len - done) < room) ? (len - done) : room);
        if (BSP_Guard_LowSupply()) { return 0U; }  /* Check before each page. */
        if (!I2C1_WriteReg(EEPROM_I2C_ADDR, addr, &data[done], chunk)) {
            return 0U;
        }
        BSP_DelayUs(5000U);
        done = (uint8_t)(done + chunk);
    }
    return 1U;
}

uint8_t BSP_EEPROM_ReadBytes(uint8_t mem_addr, uint8_t *data, uint8_t len)
{
    uint8_t i;
    for (i = 0U; i < len; i++) {
        if (!I2C1_ReadRegByte(EEPROM_I2C_ADDR, (uint8_t)(mem_addr + i), &data[i])) {
            return 0U;
        }
    }
    return 1U;
}
