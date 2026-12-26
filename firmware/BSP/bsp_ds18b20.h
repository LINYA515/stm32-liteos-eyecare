#ifndef BSP_DS18B20_H
#define BSP_DS18B20_H

#include <stdint.h>
#include "board_pins.h"

#define DS18B20_OK           0U
#define DS18B20_ERR_PRESENCE 1U
#define DS18B20_ERR_CRC      2U
#define DS18B20_BUSY         3U  /* conversion started, result available on next call */
#define DS18B20_ERR_RANGE    4U

void    BSP_DS18B20_Init(void);
uint8_t BSP_DS18B20_CalcCRC8(const uint8_t *data, uint8_t len);
uint8_t BSP_DS18B20_ReadTempTenths(int16_t *out_tenths_c);

/* Software-in-the-loop scratchpad & Bus Fault Injection */
void    BSP_DS18B20_SimSetTemp(int16_t tenths_c);
void    BSP_DS18B20_SimSetFault(uint8_t fault_mode);

#endif /* BSP_DS18B20_H */
