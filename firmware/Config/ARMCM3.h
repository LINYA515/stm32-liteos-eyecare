#ifndef ARMCM3_SHIM_H
#define ARMCM3_SHIM_H

#ifndef STM32F103xE
#define STM32F103xE
#endif

#include "stm32f1xx.h"

#ifndef HARDFAULT_IRQN
#define HARDFAULT_IRQN (-13)
#endif

#endif /* ARMCM3_SHIM_H */
