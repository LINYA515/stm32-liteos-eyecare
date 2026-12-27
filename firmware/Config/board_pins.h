#ifndef BOARD_PINS_H
#define BOARD_PINS_H

#include "stm32f1xx.h"

/*
 * STM32F103ZCT6 (LQFP144, nominal 72 MHz, 256 KiB Flash, 48 KiB SRAM)
 * Pin & Peripheral Allocation for Smart Eye-Care Study Companion
 *
 * 1. RGB Lamp (TIM1 Complementary PWM, Active-Low Common Anode):
 *    PB13 -> TIM1_CH1N (Red)
 *    PB14 -> TIM1_CH2N (Green)
 *    PB15 -> TIM1_CH3N (Blue)
 *
 * 2. Passive Buzzer (TIM4 PWM):
 *    PB8  -> TIM4_CH3
 *
 * 3. 8-Digit 7-Segment Display (Hardware SPI1 + 74HC595 + TIM2 1ms Scan):
 *    PA5  -> SPI1_SCK  (595 SHCP)
 *    PA7  -> SPI1_MOSI (595 DS)
 *    PA8  -> GPIO Out  (595 STCP / RCK Latch)
 *    PF8..PF15 -> Digit Select (PF15 leftmost .. PF8 rightmost, Active-Low)
 *
 * 4. 0.96" OLED SSD1306 & 24LC02 EEPROM (Hardware I2C1):
 *    PB6  -> I2C1_SCL (400 kHz)
 *    PB7  -> I2C1_SDA
 *    OLED Addr: 0x78 (7-bit 0x3C), EEPROM Addr: 0xA0 (7-bit 0x50)
 *
 * 5. HC-SR04 Ultrasonic Posture Sensor (GPIO Trig + TIM8 Input Capture):
 *    PC0  -> GPIO Out  (Trig, requested 12 us pulse)
 *    PC6  -> TIM8_CH1  (Echo through an external 5 V to 3.3 V divider/level shifter, 1 MHz)
 *
 * 6. Ambient Light, Manual Dimmer & Lamp Thermal Sensor (ADC1 + DMA1_Channel1):
 *    PA2  -> ADC1_IN2  (Photoresistor LDR)
 *    PA3  -> ADC1_IN3  (Potentiometer)
 *    PC1  -> ADC1_IN11 (10k top resistor, NTC to ground; check jumper before use)
 *    PA4  -> DAC_OUT1  (post-limit duty monitor, high impedance)
 *    CAN1 -> silent loopback, no external pin assignment
 *
 * 7. DS18B20 Digital Temperature Sensor (1-Wire):
 *    PG11 -> Open-Drain / Input 1-Wire Bus
 *
 * 8. L9110S Silent Cooling Fan & 8 Progress LEDs (GPIO):
 *    PD12 -> L9110S IA, PD13 -> L9110S IB
 *    PF0..PF7 -> 8 Status / Pomodoro Progress LEDs (Active-High)
 *
 * 9. 4 Independent Pushbuttons (EXTI, Active-Low with Internal Pull-Up):
 *    PE0  -> KB1 (EXTI0): Mode Toggle (Auto / Manual)
 *    PE1  -> KB2 (EXTI1): Pomodoro Start / Pause
 *    PD6  -> KB3 (EXTI6): Next OLED page
 *    PD7  -> KB4 (EXTI7): Alarm mute toggle, else reset paused timer, else next RGB preset
 *
 * 10. Serial Interfaces:
 *    PA9/PA10   -> USART1 (115200 8N1 + DMA1_Ch4 TX): PC Console & CSV Export
 *    PB10/PB11  -> USART3 (115200 8N1): Bluetooth Wireless Control
 *    PC10/PC11  -> UART4  (115200 8N1): Transparent Simulation Hardware Bridge
 *
 * 11. Timebases:
 *    SysTick -> OpenHarmony LiteOS-M Scheduler Tick (1000 Hz)
 *    TIM6    -> Basic Timer 1 ms Hardware Timebase & Microsecond Delay Counter
 *    RTC     -> Calendar/log labels (fallback: milliseconds). Pomodoro uses task delays.
 */

/* AHB = SYSCLK, APB1 = HCLK/2, APB2 = HCLK. APB1 timer inputs are doubled. */
#define APB1_CLK_HZ            (SystemCoreClock / 2UL)
#define APB2_CLK_HZ            SystemCoreClock
#define TIMER_1MHZ_PSC         (SystemCoreClock / 1000000UL - 1UL)

#define KEY_ID_MODE            1U
#define KEY_ID_POMO            2U
#define KEY_ID_PAGE            3U
#define KEY_ID_MUTE            4U

#endif /* BOARD_PINS_H */
