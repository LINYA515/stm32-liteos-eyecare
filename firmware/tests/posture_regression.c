/* Host regression of the actual application tasks. No Renode or hardware needed. */
#include <assert.h>
#include <setjmp.h>
#include <stdio.h>
#include <string.h>
#include "app_state.h"
#include "bsp_gpio_exti.h"

AppState_t g_state;
osMutexId_t g_stateMutex;
static jmp_buf stop_task;
static uint32_t tick, start_tick, duration, sample, near_at, standby_at, recovery_at;
static uint32_t cutoff, resume, saved_seat, sounds;
static uint8_t scenario, jitter, pomo_test, key_pending;

uint32_t osKernelGetTickCount(void) { return tick; }
void osDelay(uint32_t ticks)
{
    tick += ticks;
    if (ticks != 20U && jitter) { tick += (sample % 3U) * 37U; }
    if (pomo_test || (tick - start_tick >= duration)) { longjmp(stop_task, 1); }
}
void BSP_Ultrasonic_Trigger(void) { sample++; }
uint32_t BSP_Ultrasonic_GetEchoUs(uint8_t *valid)
{
    uint32_t t = tick - start_tick;
    uint16_t cm = (scenario == 1U || scenario == 4U) ? 155U : 20U;
    *valid = 1U;
    if (scenario == 2U || ((scenario == 3U || scenario == 4U) && t >= cutoff && t < resume)) {
        *valid = 0U;
    }
    return cm * 58U;
}
void AppState_Lock(void) {}
void AppState_Unlock(void)
{
    uint32_t t = tick - start_tick;
    if (pomo_test) { return; }
    if (g_state.near_eye_alarm && near_at == 0U) { near_at = t; }
    if (g_state.seat_away_standby && standby_at == 0U) { standby_at = t; }
    if ((scenario == 3U || scenario == 4U) && t >= cutoff && t < resume) {
        assert(g_state.dist_valid == 0U);
        assert(g_state.near_eye_alarm == 0U);
        assert(g_state.seat_away_standby == 0U);
        assert(g_state.away_sec == 0U);
        if (saved_seat == UINT32_MAX) { saved_seat = g_state.seated_sec; }
        assert(g_state.seated_sec == saved_seat);
    }
    if ((scenario == 3U || scenario == 4U) && t >= resume && recovery_at == 0U) {
        recovery_at = t;
        assert(g_state.dist_valid == 1U);
        assert(g_state.dist_cm == ((scenario == 4U) ? 155U : 20U));
        assert(g_state.near_eye_alarm == 0U);
        assert(g_state.seat_away_standby == 0U);
    }
}
void AppState_LogHistory(void) {}
void AppState_SaveConfigEEPROM(void) {}
void AppUI_RequestSound(uint8_t sound) { (void)sound; sounds++; }
uint8_t BSP_Key_PopEvent(void)
{
    if (key_pending) { key_pending = 0U; return KEY_ID_MUTE; }
    return 0U;
}
static void run(uint8_t sc, uint8_t speed, uint32_t ms, uint32_t initial_tick, uint8_t lag)
{
    memset(&g_state, 0, sizeof(g_state));
    g_state.near_thresh_cm = NEAR_EYE_THRESH_CM;
    g_state.demo_speed = speed;
    g_state.seat_present = 1U;
    g_state.seated_sec = 42U;
    tick = start_tick = initial_tick;
    duration = ms;
    scenario = sc;
    jitter = lag;
    sample = near_at = standby_at = recovery_at = sounds = 0U;
    saved_seat = UINT32_MAX;
    if (!setjmp(stop_task)) { Task_Posture(NULL); }
}
int main(void)
{
    run(0U, 1U, 6000U, 0U, 0U);
    assert(near_at == 5020U);
    run(0U, 60U, 6000U, 0U, 0U);
    assert(near_at == 5020U); /* the safety hold is never demo-accelerated */
    run(1U, 1U, 181000U, 0U, 0U);
    assert(standby_at == 180020U);
    assert(g_state.seated_sec == 42U);
    run(1U, 60U, 11000U, 0U, 0U);
    assert(standby_at == 3020U);
    assert(g_state.seated_sec == 0U); /* 10 min confirmed rest at 60x */
    run(2U, 60U, 700000U, 0U, 0U);
    assert(g_state.seated_sec == 42U);
    assert(g_state.seat_present == 1U);
    assert(!g_state.dist_valid && !g_state.seat_away_standby && !g_state.away_sec);
    cutoff = 4000U; resume = 8000U;
    run(3U, 1U, 14000U, 0U, 0U);
    assert(near_at == recovery_at + 5000U);
    cutoff = 170000U; resume = 175000U;
    run(4U, 1U, 356000U, 0U, 0U);
    assert(standby_at == recovery_at + 180000U);
    run(0U, 1U, 6000U, UINT32_MAX - 3000U, 0U);
    assert(near_at == 5020U); /* 32-bit tick rollover */
    run(0U, 1U, 6000U, 0U, 1U);
    assert(near_at >= 5020U && near_at < 5294U);
    run(1U, 1U, 181000U, 0U, 1U);
    assert(standby_at >= 180020U && standby_at < 180294U);
    run(0U, 1U, 1U, 0U, 0U);
    g_state.alarm_muted = 1U;
    duration = 6000U;
    if (!setjmp(stop_task)) { Task_Posture(NULL); }
    assert(g_state.near_eye_alarm && g_state.alarm_muted && sounds == 0U);
    pomo_test = key_pending = 1U;
    g_state.sedentary_alarm = 1U;
    g_state.seated_sec = SEDENTARY_LIMIT_SEC;
    g_state.alarm_muted = 0U;
    if (!setjmp(stop_task)) { Task_Pomodoro(NULL); }
    assert(g_state.alarm_muted && g_state.sedentary_alarm);
    assert(g_state.seated_sec == SEDENTARY_LIMIT_SEC);
    puts("PASS: 12 scenarios (5s/180s/600s, 60x, unknown, recovery, jitter, tick wrap, mute)");
    return 0;
}
