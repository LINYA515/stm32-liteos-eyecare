#ifndef BSP_GUARD_H
#define BSP_GUARD_H
#include <stdint.h>

void BSP_Guard_Init(void);
void BSP_Guard_DAC(uint8_t duty);
void BSP_Guard_Beat(uint8_t task);
void BSP_Guard_OmitLight(void);
void BSP_Guard_Poll(void);
uint32_t BSP_Guard_Feeds(void);
uint16_t BSP_Guard_Boots(void);
uint8_t BSP_Guard_RecordValid(void);
uint8_t BSP_Guard_LowSupply(void);
#endif
