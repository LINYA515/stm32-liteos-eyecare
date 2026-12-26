#ifndef BSP_GPIO_EXTI_H
#define BSP_GPIO_EXTI_H

#include <stdint.h>
#include "board_pins.h"

void BSP_GPIO_EXTI_Init(void);
void BSP_LED_SetBar(uint8_t mask);
uint8_t BSP_LED_GetBar(void);
void BSP_Fan_Set(uint8_t on);
uint8_t BSP_Fan_Get(void);

/* Pop next debounced key press event (0 if none, or KEY_ID_MODE..KEY_ID_MUTE) */
uint8_t BSP_Key_PopEvent(void);

/* Trigger real EXTI interrupt line via EXTI->SWIER for Hardware-in-the-Loop simulation */
void BSP_Key_SimTrigger(uint8_t key_id);

#endif /* BSP_GPIO_EXTI_H */
