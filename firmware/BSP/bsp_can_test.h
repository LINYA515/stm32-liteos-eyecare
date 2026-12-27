#ifndef BSP_CAN_TEST_H
#define BSP_CAN_TEST_H

#include <stdint.h>

/* Called by Task_Comm only. One means the standard data frame matched. */
uint8_t BSP_CAN_Loopback(uint32_t payload);

uint8_t BSP_CAN_Publish(uint32_t payload);

#endif /* BSP_CAN_TEST_H */
