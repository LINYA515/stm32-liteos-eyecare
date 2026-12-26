#ifndef BSP_ADC_DMA_H
#define BSP_ADC_DMA_H

#include <stdint.h>
#include "board_pins.h"

void BSP_ADC_DMA_Init(void);
uint16_t BSP_ADC_GetRawLDR(void);
uint16_t BSP_ADC_GetRawPot(void);
uint16_t BSP_ADC_GetAmbientLux(void);
uint8_t  BSP_ADC_GetPotPercent(void);

/* Update DMA sample buffer for Hardware-in-the-Loop simulation */
void BSP_ADC_SimSetLux(uint16_t lux);
void BSP_ADC_SimSetPotRaw(uint16_t pot_raw);

#endif /* BSP_ADC_DMA_H */
