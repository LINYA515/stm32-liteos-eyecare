#ifndef _TARGET_CONFIG_H
#define _TARGET_CONFIG_H

#include "ARMCM3.h"

#ifdef __cplusplus
#if __cplusplus
extern "C" {
#endif
#endif

/*=============================================================================
                        System clock module configuration
=============================================================================*/
#define OS_SYS_CLOCK                                        SystemCoreClock
#define LOSCFG_BASE_CORE_TICK_PER_SECOND                    (1000UL)
#define LOSCFG_BASE_CORE_TICK_PER_SECOND_MINI               (1000UL)
#define LOSCFG_BASE_CORE_TICK_HW_TIME                       0
#define LOSCFG_BASE_CORE_TICK_WTIMER                        0
#define LOSCFG_BASE_CORE_TICK_RESPONSE_MAX                  0xFFFFFFUL

/*=============================================================================
                        Hardware interrupt module configuration
=============================================================================*/
#define LOSCFG_PLATFORM_HWI                                 1
#define LOSCFG_USE_SYSTEM_DEFINED_INTERRUPT                 0
#define LOSCFG_PLATFORM_HWI_LIMIT                           84

/*=============================================================================
                        Task module configuration
=============================================================================*/
#define LOSCFG_BASE_CORE_TSK_LIMIT                          12
#define LOSCFG_BASE_CORE_TSK_IDLE_STACK_SIZE                (0x300U)
#define LOSCFG_BASE_CORE_TSK_DEFAULT_STACK_SIZE             (0x600U)
#define LOSCFG_BASE_CORE_TSK_MIN_STACK_SIZE                 (0x180U)
#define LOSCFG_BASE_CORE_TIMESLICE                          1
#define LOSCFG_BASE_CORE_TIMESLICE_TIMEOUT                  10

/*=============================================================================
                        IPC & Software timer configuration
=============================================================================*/
#define LOSCFG_BASE_IPC_SEM                                 1
#define LOSCFG_BASE_IPC_SEM_LIMIT                           16
#define LOSCFG_BASE_IPC_MUX                                 1
#define LOSCFG_BASE_IPC_MUX_LIMIT                           16
#define LOSCFG_BASE_IPC_QUEUE                               1
#define LOSCFG_BASE_IPC_QUEUE_LIMIT                         12
#define LOSCFG_BASE_IPC_EVENT                               1
#define LOSCFG_BASE_CORE_SWTMR                              1
#define LOSCFG_BASE_CORE_SWTMR_ALIGN                        0
#define LOSCFG_BASE_CORE_SWTMR_LIMIT                        12

/*=============================================================================
                        Memory module configuration (24 KiB on 48 KiB SRAM)
=============================================================================*/
extern unsigned char g_memStart[];
#define LOSCFG_SYS_EXTERNAL_HEAP                            1
#define LOSCFG_SYS_HEAP_ADDR                                (&g_memStart[0])
#define LOSCFG_SYS_HEAP_SIZE                                0x00006000UL
#define LOSCFG_MEM_MUL_POOL                                 0
#define LOSCFG_MEM_WATERLINE                                1
#define OS_SYS_MEM_NUM                                      12

/*=============================================================================
                        Exception & Debug configuration
=============================================================================*/
#define LOSCFG_PLATFORM_EXC                                 1
#define LOSCFG_KERNEL_PRINTF                                0

#ifdef __cplusplus
#if __cplusplus
}
#endif
#endif

#endif /* _TARGET_CONFIG_H */
