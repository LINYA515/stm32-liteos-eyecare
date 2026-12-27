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
    uint8_t key = key_pending;
    key_pending = 0U;
    return key;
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
/* Run exactly one scan of the real key task at an imposed kernel tick. */
static void scan(uint32_t at, uint8_t key)
{
    tick = at;
    key_pending = key;
    if (!setjmp(stop_task)) { Task_Pomodoro(NULL); }
}

static void timer_regression(void)
{
    const uint32_t base = UINT32_MAX - 800U;
    memset(&g_state, 0, sizeof(g_state));
    pomo_test = 1U;
    jitter = 0U;
    g_state.demo_speed = 1U;
    g_state.focus_cfg_min = 25U;
    g_state.break_cfg_min = 5U;
    scan(base - 985U, 0U);
    scan(base, KEY_ID_POMO);
    assert(g_state.pomo_state == POMO_FOCUS && g_state.pomo_rem_sec == 1500U);
    scan(base + 999U, 0U);
    assert(g_state.pomo_rem_sec == 1500U);
    scan(base + 1000U, 0U);
    assert(g_state.pomo_rem_sec == 1499U);

    scan(base + 1733U, KEY_ID_POMO);
    assert(g_state.pomo_state == POMO_PAUSED);
    scan(base + 5267U, KEY_ID_POMO);
    assert(g_state.pomo_rem_sec == 1499U);
    scan(base + 5533U, 0U);
    assert(g_state.pomo_rem_sec == 1499U);
    scan(base + 5534U, 0U);
    assert(g_state.pomo_rem_sec == 1498U);

    scan(base + 5900U, KEY_ID_POMO);
    scan(base + 6000U, KEY_ID_MUTE);
    assert(g_state.pomo_state == POMO_IDLE && g_state.pomo_rem_sec == 1500U);
    scan(base + 7000U, KEY_ID_POMO);
    scan(base + 7999U, 0U);
    assert(g_state.pomo_rem_sec == 1500U);
    scan(base + 8000U, 0U);
    assert(g_state.pomo_rem_sec == 1499U);

    /* Jitter and late wakeups during an entire normal-speed 25+5 min cycle. */
    for (uint32_t t = 1051U; t < 1500000U; t += 247U) {
        scan(base + 7000U + t, 0U);
        assert(g_state.pomo_rem_sec == 1500U - t / 1000U);
    }
    scan(base + 7000U + 1500043U, 0U);
    assert(g_state.pomo_state == POMO_BREAK && g_state.pomo_rem_sec == 300U);
    scan(base + 7000U + 1799999U, 0U);
    assert(g_state.pomo_rem_sec == 1U);
    scan(base + 7000U + 1800000U, 0U);
    assert(g_state.pomo_state == POMO_IDLE && g_state.pomodoros_done == 1U);

    g_state.demo_speed = 60U;
    g_state.focus_cfg_min = 2U;
    g_state.break_cfg_min = 1U;
    scan(2000000U, KEY_ID_POMO);
    scan(2001999U, 0U);
    assert(g_state.pomo_state == POMO_FOCUS && g_state.pomo_rem_sec == 1U);
    scan(2002041U, 0U);
    assert(g_state.pomo_state == POMO_BREAK && g_state.pomo_rem_sec == 58U);
    scan(2002999U, 0U);
    assert(g_state.pomo_rem_sec == 1U && g_state.color_temp == CT_REST_2700K);
    scan(2003000U, 0U);
    assert(g_state.pomo_state == POMO_IDLE && g_state.pomodoros_done == 2U);

    scan(3000000U, KEY_ID_POMO);
    scan(3000010U, 0U);
    g_state.demo_speed = 1U;
    scan(3000409U, 0U);
    assert(g_state.pomo_rem_sec == 120U);
    scan(3000410U, 0U);
    assert(g_state.pomo_rem_sec == 119U);
    puts("PASS Pomodoro: first second across tick wrap, pause/resume, reset, 25+5 min jitter, 2+1 min at 60x, speed switch");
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
    pomo_test = 1U;
    key_pending = KEY_ID_MUTE;
    g_state.sedentary_alarm = 1U;
    g_state.seated_sec = SEDENTARY_LIMIT_SEC;
    g_state.alarm_muted = 0U;
    if (!setjmp(stop_task)) { Task_Pomodoro(NULL); }
    assert(g_state.alarm_muted && g_state.sedentary_alarm);
    assert(g_state.seated_sec == SEDENTARY_LIMIT_SEC);
    puts("PASS: 12 scenarios (5s/180s/600s, 60x, unknown, recovery, jitter, tick wrap, mute)");
    timer_regression();
    return 0;
}
