#include "cmsis_os2.h"
#include "los_task.h"
#include "bsp_sys.h"
#include "bsp_guard.h"
#include "bsp_gpio_exti.h"
#include "bsp_pwm_capture.h"
#include "bsp_adc_dma.h"
#include "bsp_spi_seg.h"
#include "bsp_i2c_oled.h"
#include "bsp_ds18b20.h"
#include "bsp_rtc.h"
#include "bsp_uart_dma.h"
#include "app_state.h"

static void RegisterThreadSlot(uint8_t slot, osThreadId_t th)
{
    if (th != NULL) {
        const LosTaskCB *tcb = (const LosTaskCB *)th;
        BSP_RegisterTaskId(slot, tcb->taskID);
    }
}

int main(void)
{
    static const osThreadAttr_t attr_light = { "Task_Light",    0U, NULL, 0U, NULL, 1536U, osPriorityAboveNormal, 0U, 0U };
    static const osThreadAttr_t attr_temp  = { "Task_Temp",     0U, NULL, 0U, NULL, 1536U, osPriorityNormal,      0U, 0U };
    static const osThreadAttr_t attr_post  = { "Task_Posture",  0U, NULL, 0U, NULL, 1536U, osPriorityAboveNormal, 0U, 0U };
    static const osThreadAttr_t attr_pomo  = { "Task_Pomodoro", 0U, NULL, 0U, NULL, 1536U, osPriorityNormal,      0U, 0U };
    static const osThreadAttr_t attr_ui    = { "Task_UI",       0U, NULL, 0U, NULL, 2048U, osPriorityBelowNormal, 0U, 0U };
    static const osThreadAttr_t attr_comm  = { "Task_Comm",     0U, NULL, 0U, NULL, 2560U, osPriorityNormal,      0U, 0U };

    /* 1. Initialize STM32F103ZCT6 System Clock (nominal 72 MHz) & Board Peripherals */
    uint32_t csr = RCC->CSR;
    RCC->CSR |= RCC_CSR_RMVF;
    BSP_SystemInit();
    BSP_UART_DMA_Init();
    BSP_GPIO_EXTI_Init();
    BSP_PWM_Capture_Init();
    BSP_ADC_DMA_Init();
    BSP_SPI_Seg_Init();
    BSP_I2C_OLED_Init();
    BSP_DS18B20_Init();
    BSP_RTC_Init();
    BSP_Guard_Init();

    BSP_UART_SendStr(UART_PORT_CONSOLE, "\r\n========================================================\r\n");
    BSP_UART_SendStr(UART_PORT_CONSOLE, " Smart Eye-Care Study Companion | STM32F103ZCT6 @ ");
    BSP_UART_SendStr(UART_PORT_CONSOLE, (SystemCoreClock == 72000000UL) ? "72MHz HSE+PLL\r\n" :
                     ((SystemCoreClock == 64000000UL) ? "64MHz HSI+PLL\r\n" : "8MHz HSI\r\n"));
    BSP_UART_SendStr(UART_PORT_CONSOLE, " Kernel: OpenHarmony LiteOS-M (CMSIS-RTOS v2, 24KB Heap)\r\n");
    BSP_UART_SendStr(UART_PORT_CONSOLE, "========================================================\r\n");

    {
        char msg[56];
        char *end = msg + sizeof(msg) - 1U;
        char *p = StrAppend(msg, end, "[RESET] csr=");
        p = StrAppendU32(p, end, csr);
        p = StrAppend(p, end, " iwdg=");
        p = StrAppendU32(p, end, (csr & RCC_CSR_IWDGRSTF) != 0U);
        StrAppend(p, end, "\r\n");
        BSP_UART_SendStr(UART_PORT_CONSOLE, msg);
    }

    /* 2. Initialize OpenHarmony LiteOS-M Kernel via CMSIS-RTOS v2 */
    if ((osKernelInitialize() == osOK) && AppState_Init()) {

        RegisterThreadSlot(0U, osThreadNew(Task_LightCtrl, NULL, &attr_light));
        RegisterThreadSlot(1U, osThreadNew(Task_EnvTemp,   NULL, &attr_temp));
        RegisterThreadSlot(2U, osThreadNew(Task_Posture,   NULL, &attr_post));
        RegisterThreadSlot(3U, osThreadNew(Task_Pomodoro,  NULL, &attr_pomo));
        RegisterThreadSlot(4U, osThreadNew(Task_UI,        NULL, &attr_ui));
        RegisterThreadSlot(5U, osThreadNew(Task_Comm,      NULL, &attr_comm));

        BSP_UART_SendStr(UART_PORT_CONSOLE, "[BOOT] 6 CMSIS-RTOS2 Tasks Created. Starting Scheduler...\r\n");
        (void)osKernelStart();
    }

    for (;;) {
        __NOP();
    }
}
