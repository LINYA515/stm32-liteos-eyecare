#include "bsp_guard.h"
#include "app_state.h"
#include "bsp_gpio_exti.h"

/*
 * Member C: Task_Pomodoro
 * 4-Button EXTI event dispatcher, kernel-delay Pomodoro (1x / 60x) & history logger.
 * RTC supplies wall-clock labels; it does not drive this countdown.
 */
void Task_Pomodoro(void *arg)
{
    uint16_t tick_ms = 0U;
    uint16_t log_ms  = 0U;
    (void)arg;

    AppState_LogHistory(); /* Initial boot snapshot */

    for (;;) {
        BSP_Guard_Beat(3U);
        uint8_t key;
        uint8_t need_save = 0U;
        uint8_t need_log  = 0U;

        while ((key = BSP_Key_PopEvent()) != 0U) {
            AppState_Lock();
            if (key == KEY_ID_MODE) {
                g_state.light_mode = (g_state.light_mode == LIGHT_MODE_AUTO) ? LIGHT_MODE_MANUAL : LIGHT_MODE_AUTO;
                need_save = 1U;
                AppUI_RequestSound(SOUND_CLICK);
            } else if (key == KEY_ID_POMO) {
                if (g_state.pomo_state == POMO_IDLE) {
                    g_state.pomo_state = POMO_FOCUS;
                    g_state.pomo_prev_active_state = POMO_FOCUS;
                    g_state.pomo_total_sec = (uint16_t)(g_state.focus_cfg_min * 60U);
                    g_state.pomo_rem_sec   = g_state.pomo_total_sec;
                    g_state.color_temp     = CT_FOCUS_5500K;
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
                    g_state.pomo_state = POMO_IDLE;
                    g_state.pomo_total_sec = (uint16_t)(g_state.focus_cfg_min * 60U);
                    g_state.pomo_rem_sec   = g_state.pomo_total_sec;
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

        /* Advance Pomodoro countdown smoothly */
        tick_ms = (uint16_t)(tick_ms + 50U);
        log_ms  = (uint16_t)(log_ms + 50U);

        AppState_Lock();
        if ((g_state.pomo_state == POMO_FOCUS) || (g_state.pomo_state == POMO_BREAK)) {
            uint16_t dec_sec = 0U;
            if (g_state.demo_speed >= 60U) {
                dec_sec = 3U; /* 3s per 50ms = 60s per real second */
                tick_ms = 0U;
            } else if (tick_ms >= 1000U) {
                dec_sec = 1U;
                tick_ms = 0U;
            }

            if (dec_sec > 0U) {
                if (g_state.pomo_rem_sec > dec_sec) {
                    g_state.pomo_rem_sec = (uint16_t)(g_state.pomo_rem_sec - dec_sec);
                } else {
                    /* Phase completed */
                    if (g_state.pomo_state == POMO_FOCUS) {
                        g_state.pomodoros_done++;
                        g_state.pomo_state = POMO_BREAK;
                        g_state.pomo_prev_active_state = POMO_BREAK;
                        g_state.pomo_total_sec = (uint16_t)(g_state.break_cfg_min * 60U);
                        g_state.pomo_rem_sec   = g_state.pomo_total_sec;
                        g_state.color_temp     = CT_REST_2700K;
                        AppUI_RequestSound(SOUND_VICTORY);
                        need_log = 1U;
                    } else {
                        g_state.pomo_state = POMO_IDLE;
                        g_state.pomo_total_sec = (uint16_t)(g_state.focus_cfg_min * 60U);
                        g_state.pomo_rem_sec   = g_state.pomo_total_sec;
                        g_state.color_temp     = CT_FOCUS_5500K;
                        AppUI_RequestSound(SOUND_CLICK);
                        need_log = 1U;
                    }
                }
            }
        } else if (tick_ms >= 1000U) {
            tick_ms = 0U;
        }
        AppState_Unlock();

        if (log_ms >= 10000U) {
            log_ms = 0U;
            need_log = 1U;
        }
        if (need_log) {
            AppState_LogHistory();
        }

        osDelay(50U);
    }
}
