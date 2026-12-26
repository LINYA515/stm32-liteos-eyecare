#ifndef BSP_UART_DMA_H
#define BSP_UART_DMA_H

#include <stdint.h>
#include "board_pins.h"

#define UART_PORT_CONSOLE   1U  /* USART1 (PA9/PA10 + DMA1_Ch4 TX) */
#define UART_PORT_BT        3U  /* USART3 (PB10/PB11 Bluetooth)    */
#define UART_PORT_SIM       4U  /* UART4  (PC10/PC11 SimBridge)    */

void BSP_UART_DMA_Init(void);
void BSP_UART_SendBytes(uint8_t port, const char *data, uint16_t len);
void BSP_UART_SendStr(uint8_t port, const char *str);
uint8_t BSP_UART_ReadLine(uint8_t port, char *out_line, uint16_t max_len);

/* Lightweight zero-float string builder utilities (keeps image well under 32 KB) */
char *StrAppend(char *dst, char *end, const char *src);
char *StrAppendU32(char *dst, char *end, uint32_t val);
char *StrAppendI32(char *dst, char *end, int32_t val);
char *StrAppendTenths(char *dst, char *end, int16_t tenths);
char *StrAppendHexByte(char *dst, char *end, uint8_t b);

#endif /* BSP_UART_DMA_H */
