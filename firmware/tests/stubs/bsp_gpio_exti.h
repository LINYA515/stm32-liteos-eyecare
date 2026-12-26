#ifndef TEST_BSP_GPIO_H
#define TEST_BSP_GPIO_H
#include <stdint.h>
#define KEY_ID_MODE 1U
#define KEY_ID_POMO 2U
#define KEY_ID_PAGE 3U
#define KEY_ID_MUTE 4U
uint8_t BSP_Key_PopEvent(void);
#endif
