#ifndef BSP_RTC_H
#define BSP_RTC_H

#include <stdint.h>
#include "board_pins.h"

void     BSP_RTC_Init(void);
void     BSP_RTC_SetHMS(uint8_t hour, uint8_t min, uint8_t sec);
uint32_t BSP_RTC_GetDaySeconds(void);
void     BSP_RTC_FormatHMS(char out_hms[9]);
uint8_t  BSP_RTC_GetSource(void); /* 0 = millisecond fallback, 1 = LSE, 2 = LSI */

#endif /* BSP_RTC_H */
