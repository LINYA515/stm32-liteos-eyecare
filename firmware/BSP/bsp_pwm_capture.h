#ifndef BSP_PWM_CAPTURE_H
#define BSP_PWM_CAPTURE_H

#include <stdint.h>
#include "board_pins.h"

void BSP_PWM_Capture_Init(void);

/* RGB Complementary PWM on TIM1 CH1N/2N/3N (0..100%) */
void BSP_RGB_SetDuty(uint8_t r_pct, uint8_t g_pct, uint8_t b_pct);
void BSP_RGB_GetDuty(uint8_t *r_pct, uint8_t *g_pct, uint8_t *b_pct);

/* Passive Buzzer Square Wave on TIM4_CH3 (0 = off, else Hz) */
void BSP_Buzzer_SetFreq(uint16_t freq_hz);
uint16_t BSP_Buzzer_GetFreq(void);

/* HC-SR04 Ultrasonic Trigger & TIM8_CH1 1 MHz Input Capture */
void BSP_Ultrasonic_Trigger(void);
uint32_t BSP_Ultrasonic_GetEchoUs(uint8_t *valid);
void BSP_Ultrasonic_SimSetEchoUs(uint32_t echo_us);

#endif /* BSP_PWM_CAPTURE_H */
