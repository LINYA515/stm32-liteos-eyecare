#include "bsp_guard.h"
#include "app_state.h"
#include "bsp_ds18b20.h"
#include "bsp_gpio_exti.h"

/*
 * Member B: Task_EnvTemp
 * DS18B20 CRC-8 verified sampling, hysteresis fan cooling & 3-strike safe fault shutdown
 */
void Task_EnvTemp(void *arg)
{
    uint8_t err_streak = 0U;
    (void)arg;

    for (;;) {
        BSP_Guard_Beat(1U);
        int16_t tenths = 0;
        uint8_t rc = BSP_DS18B20_ReadTempTenths(&tenths);
        uint8_t log_event = 0U;

        if (rc == DS18B20_BUSY) {
            osDelay(800U); /* Convert T issued; 12-bit conversion needs <= 750 ms before reading */
            continue;
        }

        AppState_Lock();
        if (rc == DS18B20_OK) {
            uint8_t was_fault = g_state.temp_fault;
            err_streak = 0U;
            g_state.temp_fault = 0U;
            g_state.temp_err_code = DS18B20_OK;
            g_state.temp_tenths_c = tenths;

            /* Dual-threshold hysteresis fan control: >= 28.5 C ON, <= 26.5 C OFF */
            if (!g_state.fan_on && (tenths >= g_state.fan_on_tenths_c)) {
                g_state.fan_on = 1U;
                BSP_Fan_Set(1U);
                log_event = 1U;
            } else if (g_state.fan_on && (tenths <= g_state.fan_off_tenths_c)) {
                g_state.fan_on = 0U;
                BSP_Fan_Set(0U);
                log_event = 1U;
            }
            if (was_fault) {
                log_event = 1U;
            }
        } else {
            g_state.temp_err_code = rc;
            if (err_streak < 10U) {
                err_streak++;
            }
            if ((err_streak >= 3U) && (!g_state.temp_fault)) {
                g_state.temp_fault = 1U;
                g_state.fan_on = 0U;
                BSP_Fan_Set(0U); /* Mandatory actuator shutdown on sensor failure */
                if (!g_state.alarm_muted) {
                    AppUI_RequestSound(SOUND_FAULT);
                }
                log_event = 1U;
            }
        }
        AppState_Unlock();

        if (log_event) {
            AppState_LogHistory();
        }
        osDelay(400U);
    }
}
