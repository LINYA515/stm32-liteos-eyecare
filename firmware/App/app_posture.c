#include "bsp_guard.h"
#include "app_state.h"
#include "bsp_pwm_capture.h"

static uint16_t Median5(const uint16_t v[5])
{
    uint16_t a[5];
    uint8_t i, j;
    for (i = 0U; i < 5U; i++) { a[i] = v[i]; }
    for (i = 0U; i < 4U; i++) {
        for (j = (uint8_t)(i + 1U); j < 5U; j++) {
            if (a[j] < a[i]) {
                uint16_t t = a[i];
                a[i] = a[j];
                a[j] = t;
            }
        }
    }
    return a[2];
}

/*
 * HC-SR04 TIM8 capture and 5-point median filter.
 * Unknown distance is not absence: retain the last reading/seat state, pause
 * seated time, cancel continuous near/away windows and release standby.
 * Near hold uses real 1 kHz kernel ticks; the long timers obey SPEED 1/60.
 */
void Task_Posture(void *arg)
{
    uint16_t win[5];
    uint8_t win_idx = 0U, filter_ready = 0U;
    uint8_t prev_valid = 0U, prev_seated = 0U, prev_near = 0U;
    uint32_t last_tick = osKernelGetTickCount();
    uint32_t near_hold_ms = 0U, seated_ms = 0U, away_ms = 0U;
    uint32_t seated_samples = 0U, good_samples = 0U;
    uint32_t beep_cooldown_ms = 0U;
    (void)arg;

    for (;;) {
        BSP_Guard_Beat(2U);
        uint8_t valid = 0U, log_evt = 0U;
        uint32_t cycle_start = osKernelGetTickCount();
        uint32_t echo_us, now, elapsed_ms;
        uint16_t filt_cm = 0U;

        BSP_Ultrasonic_Trigger();
        osDelay(20U);
        echo_us = BSP_Ultrasonic_GetEchoUs(&valid);
        now = osKernelGetTickCount();
        elapsed_ms = now - last_tick; /* unsigned subtraction also handles tick wrap */
        last_tick = now;

        if (valid) {
            uint16_t raw_cm = (uint16_t)((echo_us + 29UL) / 58UL);
            if (raw_cm < 5U) { raw_cm = 5U; }
            if (raw_cm > 200U) { raw_cm = 200U; }
            if (!filter_ready) {
                uint8_t i;
                for (i = 0U; i < 5U; i++) { win[i] = raw_cm; }
                filter_ready = 1U;
            }
            win[win_idx] = raw_cm;
            win_idx = (uint8_t)((win_idx + 1U) % 5U);
            filt_cm = Median5(win);
        } else {
            filter_ready = 0U;
        }

        if (beep_cooldown_ms > elapsed_ms) { beep_cooldown_ms -= elapsed_ms; }
        else { beep_cooldown_ms = 0U; }

        AppState_Lock();
        if (g_state.dist_valid != valid) { log_evt = 1U; }
        g_state.dist_valid = valid;

        if (!valid) {
            /* No echo cannot establish a rest period or justify dimming. */
            near_hold_ms = 0U;
            away_ms = 0U;
            g_state.away_sec = 0U;
            g_state.seat_away_standby = 0U;
            g_state.near_eye_alarm = 0U;
            prev_near = 0U;
        } else {
            uint8_t seated = (uint8_t)(filt_cm <= SEAT_AWAY_CM);
            uint8_t near = (uint8_t)(seated && (filt_cm < g_state.near_thresh_cm));
            uint32_t scaled_ms = elapsed_ms * (uint32_t)g_state.demo_speed;
            g_state.dist_cm = filt_cm;
            g_state.seat_present = seated;

            if (seated) {
                g_state.away_sec = 0U;
                away_ms = 0U;
                g_state.seat_away_standby = 0U;
                seated_samples++;
                if (!near) { good_samples++; }
                g_state.posture_compliance_pct = (uint8_t)((good_samples * 100UL) / seated_samples);

                if (near && prev_valid && prev_near) {
                    if (near_hold_ms < NEAR_EYE_HOLD_MS) { near_hold_ms += elapsed_ms; }
                } else {
                    near_hold_ms = 0U;
                }
                if (near_hold_ms >= NEAR_EYE_HOLD_MS) {
                    if (!g_state.near_eye_alarm) {
                        g_state.near_eye_alarm = 1U;
                        log_evt = 1U;
                    }
                    if (!g_state.alarm_muted && beep_cooldown_ms == 0U) {
                        AppUI_RequestSound(SOUND_ALARM_BEEP);
                        beep_cooldown_ms = 2000U;
                    }
                } else {
                    g_state.near_eye_alarm = 0U;
                }

                if (prev_valid && prev_seated) {
                    seated_ms += scaled_ms;
                    g_state.seated_sec += seated_ms / 1000U;
                    seated_ms %= 1000U;
                }
                if (g_state.seated_sec >= SEDENTARY_LIMIT_SEC && !g_state.sedentary_alarm) {
                    g_state.sedentary_alarm = 1U;
                    if (!g_state.alarm_muted) { AppUI_RequestSound(SOUND_ALARM_BEEP); }
                    log_evt = 1U;
                }
            } else {
                near_hold_ms = 0U;
                g_state.near_eye_alarm = 0U;
                if (prev_valid && !prev_seated) {
                    away_ms += scaled_ms;
                    g_state.away_sec += away_ms / 1000U;
                    away_ms %= 1000U;
                }
                if (g_state.away_sec >= AWAY_STANDBY_SEC) {
                    g_state.seat_away_standby = 1U;
                }
                if (g_state.away_sec >= REST_RESET_SEC) {
                    g_state.seated_sec = 0U;
                    seated_ms = 0U;
                    g_state.sedentary_alarm = 0U;
                }
            }
            prev_seated = seated;
            prev_near = near;
        }
        prev_valid = valid;
        AppState_Unlock();

        if (log_evt) { AppState_LogHistory(); }
        /* Bound sampling to 5 Hz without losing execution time from timers. */
        elapsed_ms = osKernelGetTickCount() - cycle_start;
        osDelay((elapsed_ms < 200U) ? (200U - elapsed_ms) : 1U);
    }
}
