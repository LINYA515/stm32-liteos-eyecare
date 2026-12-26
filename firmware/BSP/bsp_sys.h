#ifndef BSP_SYS_H
#define BSP_SYS_H

#include <stdint.h>
#include "board_pins.h"

typedef struct {
    uint32_t heap_total;
    uint32_t heap_used;
    uint32_t heap_free;
    uint32_t heap_peak;
    uint16_t task_stack_peak_pct[6];
} KernelStats_t;

void BSP_SystemInit(void);
uint32_t BSP_GetMillis(void);
void BSP_DelayUs(uint32_t us);
void BSP_RegisterTaskId(uint8_t slot, uint32_t los_task_id);
void BSP_GetKernelStats(KernelStats_t *out);

#endif /* BSP_SYS_H */
