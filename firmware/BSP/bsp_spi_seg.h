#ifndef BSP_SPI_SEG_H
#define BSP_SPI_SEG_H

#include <stdint.h>
#include "board_pins.h"

void BSP_SPI_Seg_Init(void);
void BSP_Seg_SetText(const char *str8);
void BSP_Seg_GetRaw(uint8_t out_raw[8]);

#endif /* BSP_SPI_SEG_H */
