#ifndef BSP_I2C_OLED_H
#define BSP_I2C_OLED_H

#include <stdint.h>
#include "board_pins.h"

void BSP_I2C_OLED_Init(void);

/* 128x64 Framebuffer Drawing Primitives */
void BSP_OLED_Clear(void);
void BSP_OLED_SetPixel(uint8_t x, uint8_t y, uint8_t color);
void BSP_OLED_FillRect(uint8_t x, uint8_t y, uint8_t w, uint8_t h, uint8_t color);
void BSP_OLED_DrawRect(uint8_t x, uint8_t y, uint8_t w, uint8_t h, uint8_t color);
void BSP_OLED_DrawProgressBar(uint8_t x, uint8_t y, uint8_t w, uint8_t h, uint8_t pct);
void BSP_OLED_DrawChar(uint8_t x, uint8_t y, char c, uint8_t invert);
void BSP_OLED_DrawStr(uint8_t x, uint8_t y, const char *str, uint8_t invert);
void BSP_OLED_DrawStr2X(uint8_t x, uint8_t y, const char *str);
void BSP_OLED_Flush(void);

/* Dirty flag & Lossless RLE-Hex Serialization for Digital Twin Sync */
uint8_t  BSP_OLED_IsDirty(void);
void     BSP_OLED_ClearDirty(void);
uint16_t BSP_OLED_EncodeRLE(char *out_buf, uint16_t max_len);

/* 24LC02 Hardware I2C1 EEPROM Parameter Storage (256 Bytes) */
uint8_t BSP_EEPROM_WriteBytes(uint8_t mem_addr, const uint8_t *data, uint8_t len);
uint8_t BSP_EEPROM_ReadBytes(uint8_t mem_addr, uint8_t *data, uint8_t len);

#endif /* BSP_I2C_OLED_H */
