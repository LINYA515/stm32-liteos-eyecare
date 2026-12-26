#ifndef TEST_BSP_CAPTURE_H
#define TEST_BSP_CAPTURE_H
#include <stdint.h>
void BSP_Ultrasonic_Trigger(void);
uint32_t BSP_Ultrasonic_GetEchoUs(uint8_t *valid);
#endif
