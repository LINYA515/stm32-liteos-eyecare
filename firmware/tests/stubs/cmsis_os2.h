#ifndef TEST_CMSIS_OS2_H
#define TEST_CMSIS_OS2_H
#include <stdint.h>
typedef void *osMutexId_t;
uint32_t osKernelGetTickCount(void);
void osDelay(uint32_t ticks);
#endif
