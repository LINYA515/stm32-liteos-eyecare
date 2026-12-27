#include "bsp_guard.h"
#include "app_state.h"
#include "bsp_gpio_exti.h"

/* Both the key task and the serial command handler hold the state mutex.
 * The kernel tick is 1 ms. Unsigned subtraction also works over tick rollover. */
static uint32_t last_tick;
static uint32_t fraction_ms;

void AppPomo_ResetLocked(uint8_t start)
{
    last_tick = osKernelGetTickCount();
    fraction_ms = 0U;
    g_state.pomo_state = start ? POMO_FOCUS : POMO_IDLE;
    g_state.pomo_prev_active_state = POMO_FOCUS;
    g_state.pomo_total_sec = (uint16_t)(g_state.focus_cfg_min * 60U);
    g_state.pomo_rem_sec = g_state.pomo_total_sec;
    if (start) { g_state.color_temp = CT_FOCUS_5500K; }
}

uint8_t AppPomo_AdvanceLocked(void)
{
    uint32_t now = osKernelGetTickCount();
    uint32_t elapsed = now - last_tick;
    uint32_t seconds;
    uint8_t changed = 0U;
    last_tick = now;

    /* Pausing freezes the fractional second. Resume rebases the tick above. */
    if (g_state.pomo_state != POMO_FOCUS && g_state.pomo_state != POMO_BREAK) {
        return 0U;
    }
    fraction_ms += elapsed * g_state.demo_speed;
    seconds = fraction_ms / 1000U;
    fraction_ms %= 1000U;

    /* Delayed service at 60x can cross a phase boundary by several seconds. */
    while (seconds >= g_state.pomo_rem_sec) {
        seconds -= g_state.pomo_rem_sec;
        if (g_state.pomo_state == POMO_BREAK) {
            AppPomo_ResetLocked(0U);
            g_state.color_temp = CT_FOCUS_5500K;
            AppUI_RequestSound(SOUND_CLICK);
            return 1U;
        }
        g_state.pomodoros_done++;
        g_state.pomo_state = POMO_BREAK;
        g_state.pomo_prev_active_state = POMO_BREAK;
        g_state.pomo_total_sec = (uint16_t)(g_state.break_cfg_min * 60U);
        g_state.pomo_rem_sec = g_state.pomo_total_sec;
        g_state.color_temp = CT_REST_2700K;
        AppUI_RequestSound(SOUND_VICTORY);
        changed = 1U;
    }
    g_state.pomo_rem_sec = (uint16_t)(g_state.pomo_rem_sec - seconds);
    return changed;
}

/*
 * Member C: Task_Pomodoro
 * 4-Button EXTI event dispatcher, elapsed-tick Pomodoro (1x / 60x) & history logger.
 * RTC supplies wall-clock labels; it does not drive this countdown.
 */
void Task_Pomodoro(void *arg)
{
    uint32_t logged_at = osKernelGetTickCount();
    (void)arg;

    AppState_LogHistory(); /* Initial boot snapshot */

    for (;;) {
        BSP_Guard_Beat(3U);
        uint8_t key;
        uint8_t need_save = 0U;
        uint8_t need_log  = 0U;

        while ((key = BSP_Key_PopEvent()) != 0U) {
            AppState_Lock();
            need_log |= AppPomo_AdvanceLocked();
            if (key == KEY_ID_MODE) {
                g_state.light_mode = (g_state.light_mode == LIGHT_MODE_AUTO) ? LIGHT_MODE_MANUAL : LIGHT_MODE_AUTO;
                need_save = 1U;
                AppUI_RequestSound(SOUND_CLICK);
            } else if (key == KEY_ID_POMO) {
                if (g_state.pomo_state == POMO_IDLE) {
                    AppPomo_ResetLocked(1U);
                    need_log = 1U;
                } else if ((g_state.pomo_state == POMO_FOCUS) || (g_state.pomo_state == POMO_BREAK)) {
                    g_state.pomo_prev_active_state = g_state.pomo_state;
                    g_state.pomo_state = POMO_PAUSED;
                } else if (g_state.pomo_state == POMO_PAUSED) {
                    g_state.pomo_state = g_state.pomo_prev_active_state;
                }
                AppUI_RequestSound(SOUND_CLICK);
            } else if (key == KEY_ID_PAGE) {
                g_state.oled_page = (uint8_t)((g_state.oled_page + 1U) % 3U);
                AppUI_RequestSound(SOUND_CLICK);
            } else if (key == KEY_ID_MUTE) {
                if (g_state.near_eye_alarm || g_state.sedentary_alarm || g_state.temp_fault) {
                    g_state.alarm_muted = (uint8_t)!g_state.alarm_muted;
                } else if (g_state.pomo_state == POMO_PAUSED) {
                    AppPomo_ResetLocked(0U);
                } else {
                    g_state.color_temp = (uint8_t)((g_state.color_temp + 1U) % 3U);
                    need_save = 1U;
                }
                AppUI_RequestSound(SOUND_CLICK);
            }
            AppState_Unlock();
        }

        if (need_save) {
            AppState_SaveConfigEEPROM();
        }

        AppState_Lock();
        need_log |= AppPomo_AdvanceLocked();
        AppState_Unlock();

        if (osKernelGetTickCount() - logged_at >= 10000U) {
            logged_at += 10000U;
            need_log = 1U;
        }
        if (need_log) {
            AppState_LogHistory();
        }

        osDelay(50U);
    }
}
