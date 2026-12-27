#include "bsp_guard.h"
#include "app_state.h"
#include "bsp_sys.h"
#include "bsp_gpio_exti.h"
#include "bsp_spi_seg.h"
#include "bsp_i2c_oled.h"
#include "bsp_pwm_capture.h"
#include "bsp_rtc.h"
#include "bsp_uart_dma.h"

typedef struct {
    uint16_t hz;
    uint16_t ticks_100ms;
} NoteStep_t;

static volatile uint8_t g_pendingSound = SOUND_NONE;

void AppUI_RequestSound(uint8_t sound_id)
{
    if (sound_id >= g_pendingSound) {
        g_pendingSound = sound_id;
    }
}

static void FormatMMSS(uint16_t total_sec, char out5[6])
{
    uint16_t m = (uint16_t)(total_sec / 60U);
    uint16_t s = (uint16_t)(total_sec % 60U);
    if (m > 99U) { m = 99U; }
    out5[0] = (char)('0' + (m / 10U));
    out5[1] = (char)('0' + (m % 10U));
    out5[2] = ':';
    out5[3] = (char)('0' + (s / 10U));
    out5[4] = (char)('0' + (s % 10U));
    out5[5] = '\0';
}

static void RenderPage0_Dashboard(const AppState_t *s, const char hms[9])
{
    char line[24];
    char *p, *end = &line[sizeof(line) - 1U];

    /* Top Inverted Header: "OH-LiteOS EYE  09:12" */
    BSP_OLED_FillRect(0U, 0U, 128U, 10U, 1U);
    p = StrAppend(line, end, "OH-LiteOS EYE  ");
    line[15] = hms[0]; line[16] = hms[1]; line[17] = ':'; line[18] = hms[3]; line[19] = hms[4]; line[20] = '\0';
    BSP_OLED_DrawStr(2U, 1U, line, 1U);

    /* Row 1: Mode + Color Temp + Brightness % */
    p = StrAppend(line, end, (s->light_mode == LIGHT_MODE_AUTO) ? "AUTO " : "MANU ");
    p = StrAppend(p, end, AppState_ColorName(s->color_temp));
    p = StrAppend(p, end, s->seat_away_standby ? " STBY " : "      ");
    p = StrAppendU32(p, end, s->brightness_pct);
    p = StrAppend(p, end, "%");
    BSP_OLED_DrawStr(0U, 13U, line, 0U);

    /* Row 2: Brightness Progress Bar */
    BSP_OLED_DrawProgressBar(0U, 22U, 128U, 7U, s->brightness_pct);

    /* Row 3: Lux & Ultrasonic Distance */
    p = StrAppend(line, end, "LUX:");
    p = StrAppendU32(p, end, s->ambient_lux);
    p = StrAppend(p, end, "   DIST:");
    if (s->dist_valid) {
        p = StrAppendU32(p, end, s->dist_cm);
        p = StrAppend(p, end, "cm");
    } else {
        p = StrAppend(p, end, "ERR");
    }
    BSP_OLED_DrawStr(0U, 32U, line, 0U);

    /* Row 4: Temperature & Fan */
    p = StrAppend(line, end, "TMP:");
    if (s->temp_fault) {
        p = StrAppend(p, end, "ERR! ");
    } else {
        p = StrAppendTenths(p, end, s->temp_tenths_c);
        p = StrAppend(p, end, "C");
    }
    p = StrAppend(p, end, s->fan_on ? "  FAN:ON" : "  FAN:OFF");
    BSP_OLED_DrawStr(0U, 42U, line, 0U);

    /* Row 5: Bottom Status / Alarm Banner */
    if (s->temp_fault) {
        BSP_OLED_FillRect(0U, 53U, 128U, 11U, 1U);
        BSP_OLED_DrawStr(4U, 55U, "! DS18B20 FAULT STOP", 1U);
    } else if (s->thermal_limit < 100U) {
        BSP_OLED_FillRect(0U, 53U, 128U, 11U, 1U);
        BSP_OLED_DrawStr(4U, 55U, s->thermal_limit == 10U ?
                         "! NTC FAULT CAP 10%" : "! NTC HOT   CAP 40%", 1U);
    } else if (s->near_eye_alarm) {
        BSP_OLED_FillRect(0U, 53U, 128U, 11U, 1U);
        BSP_OLED_DrawStr(4U, 55U, "! POSTURE TOO CLOSE!", 1U);
    } else if (s->sedentary_alarm) {
        BSP_OLED_FillRect(0U, 53U, 128U, 11U, 1U);
        BSP_OLED_DrawStr(4U, 55U, "! SEDENTARY 40M BRK!", 1U);
    } else if (!s->dist_valid) {
        BSP_OLED_DrawStr(0U, 55U, "DIST: NO VALID ECHO", 0U);
    } else if (!s->seat_present) {
        BSP_OLED_DrawStr(0U, 55U, s->seat_away_standby ? "SEAT: AWAY (STANDBY)" : "SEAT: AWAY", 0U);
    } else {
        p = StrAppend(line, end, "POMO:");
        p = StrAppend(p, end, AppState_PomoName(s->pomo_state));
        p = StrAppend(p, end, "  OK:");
        p = StrAppendU32(p, end, s->posture_compliance_pct);
        p = StrAppend(p, end, "%");
        BSP_OLED_DrawStr(0U, 55U, line, 0U);
    }
}

static void RenderPage1_Pomodoro(const AppState_t *s)
{
    char line[24];
    char mmss[6];
    char *p, *end = &line[sizeof(line) - 1U];
    uint8_t pct = 0U;

    BSP_OLED_FillRect(0U, 0U, 128U, 10U, 1U);
    p = StrAppend(line, end, "POMODORO TIMER  ");
    p = StrAppend(p, end, (s->demo_speed >= 60U) ? "60X" : " 1X");
    BSP_OLED_DrawStr(2U, 1U, line, 1U);

    FormatMMSS(s->pomo_rem_sec, mmss);
    BSP_OLED_DrawStr2X(4U, 14U, mmss);
    BSP_OLED_DrawStr(74U, 14U, AppState_PomoName(s->pomo_state), 0U);

    p = StrAppend(line, end, "DONE:");
    p = StrAppendU32(p, end, s->pomodoros_done);
    BSP_OLED_DrawStr(74U, 23U, line, 0U);

    if (s->pomo_total_sec > 0U && s->pomo_rem_sec <= s->pomo_total_sec) {
        pct = (uint8_t)(((uint32_t)(s->pomo_total_sec - s->pomo_rem_sec) * 100UL) / s->pomo_total_sec);
    }
    BSP_OLED_DrawProgressBar(0U, 32U, 128U, 8U, pct);

    p = StrAppend(line, end, "POSTURE OK: ");
    p = StrAppendU32(p, end, s->posture_compliance_pct);
    p = StrAppend(p, end, "%");
    BSP_OLED_DrawStr(0U, 44U, line, 0U);

    p = StrAppend(line, end, "SEAT:");
    p = StrAppendU32(p, end, s->seated_sec / 60UL);
    p = StrAppend(p, end, "m  TGT:");
    p = StrAppendU32(p, end, s->target_lux);
    p = StrAppend(p, end, "Lx");
    BSP_OLED_DrawStr(0U, 54U, line, 0U);
}

static void RenderPage2_Kernel(void)
{
    KernelStats_t ks;
    char line[24];
    char *p, *end = &line[sizeof(line) - 1U];

    BSP_GetKernelStats(&ks);
    BSP_OLED_FillRect(0U, 0U, 128U, 10U, 1U);
    BSP_OLED_DrawStr(2U, 1U, "LITEOS-M KERNEL MON", 1U);

    p = StrAppend(line, end, "HEAP FREE:");
    p = StrAppendU32(p, end, ks.heap_free);
    p = StrAppend(p, end, "B");
    BSP_OLED_DrawStr(0U, 13U, line, 0U);

    p = StrAppend(line, end, "PEAK USED:");
    p = StrAppendU32(p, end, ks.heap_peak);
    p = StrAppend(p, end, "/24576");
    BSP_OLED_DrawStr(0U, 23U, line, 0U);

    p = StrAppend(line, end, "LGT:");
    p = StrAppendU32(p, end, ks.task_stack_peak_pct[0]);
    p = StrAppend(p, end, "% PST:");
    p = StrAppendU32(p, end, ks.task_stack_peak_pct[2]);
    p = StrAppend(p, end, "%");
    BSP_OLED_DrawStr(0U, 35U, line, 0U);

    p = StrAppend(line, end, "TMP:");
    p = StrAppendU32(p, end, ks.task_stack_peak_pct[1]);
    p = StrAppend(p, end, "% POM:");
    p = StrAppendU32(p, end, ks.task_stack_peak_pct[3]);
    p = StrAppend(p, end, "%");
    BSP_OLED_DrawStr(0U, 45U, line, 0U);

    p = StrAppend(line, end, "UI :");
    p = StrAppendU32(p, end, ks.task_stack_peak_pct[4]);
    p = StrAppend(p, end, "% COM:");
    p = StrAppendU32(p, end, ks.task_stack_peak_pct[5]);
    p = StrAppend(p, end, "%");
    BSP_OLED_DrawStr(0U, 55U, line, 0U);
}

static void UpdateSegAndLEDs(const AppState_t *s, const char hms[9], uint8_t flash_bit)
{
    char seg_txt[12];
    uint8_t led_mask = 0U;

    if (s->temp_fault) {
        BSP_Seg_SetText("Err-t   ");
    } else if (s->near_eye_alarm) {
        uint16_t d = (s->dist_cm > 99U) ? 99U : s->dist_cm;
        seg_txt[0] = 'n'; seg_txt[1] = 'E'; seg_txt[2] = 'A'; seg_txt[3] = 'r';
        seg_txt[4] = '-'; seg_txt[5] = ' ';
        seg_txt[6] = (char)('0' + (d / 10U));
        seg_txt[7] = (char)('0' + (d % 10U));
        seg_txt[8] = '\0';
        BSP_Seg_SetText(seg_txt);
    } else if (s->pomo_state != POMO_IDLE) {
        uint16_t m = (uint16_t)(s->pomo_rem_sec / 60U);
        uint16_t sec = (uint16_t)(s->pomo_rem_sec % 60U);
        if (m > 99U) { m = 99U; }
        seg_txt[0] = (s->pomo_state == POMO_FOCUS) ? 'F' : ((s->pomo_state == POMO_BREAK) ? 'b' : 'P');
        seg_txt[1] = '-';
        seg_txt[2] = (char)('0' + (m / 10U));
        seg_txt[3] = (char)('0' + (m % 10U));
        seg_txt[4] = '-';
        seg_txt[5] = (char)('0' + (sec / 10U));
        seg_txt[6] = (char)('0' + (sec % 10U));
        seg_txt[7] = ' ';
        seg_txt[8] = '\0';
        BSP_Seg_SetText(seg_txt);
    } else {
        /* HH-MM-SS on 8-digit 74HC595 display */
        seg_txt[0] = hms[0]; seg_txt[1] = hms[1]; seg_txt[2] = '-';
        seg_txt[3] = hms[3]; seg_txt[4] = hms[4]; seg_txt[5] = '-';
        seg_txt[6] = hms[6]; seg_txt[7] = hms[7]; seg_txt[8] = '\0';
        BSP_Seg_SetText(seg_txt);
    }

    if ((s->near_eye_alarm || s->temp_fault || s->sedentary_alarm) && flash_bit) {
        led_mask = 0xAAU;
    } else if ((s->pomo_state != POMO_IDLE) && (s->pomo_total_sec > 0U)) {
        uint32_t done = (s->pomo_rem_sec <= s->pomo_total_sec) ? (s->pomo_total_sec - s->pomo_rem_sec) : s->pomo_total_sec;
        uint8_t bars = (uint8_t)(((done * 8UL) + (s->pomo_total_sec / 2U)) / s->pomo_total_sec);
        if ((bars == 0U) && (s->pomo_state == POMO_FOCUS)) { bars = 1U; }
        if (bars > 8U) { bars = 8U; }
        led_mask = (bars == 8U) ? 0xFFU : (uint8_t)((1U << bars) - 1U);
    } else {
        led_mask = 0x01U; /* Idle heartbeat LED0 */
    }
    BSP_LED_SetBar(led_mask);
}

/*
 * Member C: Task_UI
 * Mutually-exclusive I2C1 OLED renderer, SPI1 8-digit 7-seg updater, PF0..7 LED bar & TIM4 buzzer player
 */
void Task_UI(void *arg)
{
    static const NoteStep_t seq_click[]   = { {1800U, 1U}, {0U, 0U} };
    static const NoteStep_t seq_alarm[]   = { {2200U, 1U}, {0U, 1U}, {2200U, 1U}, {0U, 0U} };
    static const NoteStep_t seq_victory[] = { {1046U, 1U}, {1318U, 1U}, {1568U, 2U}, {0U, 0U} };
    static const NoteStep_t seq_fault[]   = { {900U,  2U}, {600U,  2U}, {0U, 0U} };

    const NoteStep_t *cur_seq = 0;
    uint8_t seq_idx = 0U;
    uint16_t note_rem = 0U;
    uint8_t ui_div = 0U;
    uint8_t flash_phase = 0U;
    (void)arg;

    for (;;) {
        BSP_Guard_Beat(4U);
        AppState_t snap;
        char hms[9];

        AppState_Lock();
        snap = g_state;
        AppState_Unlock();

        /* Buzzer non-blocking sequencer (100 ms tick) */
        if (snap.alarm_muted) {
            g_pendingSound = SOUND_NONE;
            cur_seq = 0;
            BSP_Buzzer_SetFreq(0U);
        } else {
            if (g_pendingSound != SOUND_NONE) {
                uint8_t sid = g_pendingSound;
                g_pendingSound = SOUND_NONE;
                if (sid == SOUND_CLICK)        { cur_seq = seq_click; }
                else if (sid == SOUND_VICTORY) { cur_seq = seq_victory; }
                else if (sid == SOUND_FAULT)   { cur_seq = seq_fault; }
                else                           { cur_seq = seq_alarm; }
                seq_idx = 0U;
                note_rem = cur_seq[0].ticks_100ms;
                BSP_Buzzer_SetFreq(cur_seq[0].hz);
            } else if (cur_seq != 0) {
                if (note_rem > 1U) {
                    note_rem--;
                } else {
                    seq_idx++;
                    if (cur_seq[seq_idx].ticks_100ms == 0U) {
                        cur_seq = 0;
                        BSP_Buzzer_SetFreq(0U);
                    } else {
                        note_rem = cur_seq[seq_idx].ticks_100ms;
                        BSP_Buzzer_SetFreq(cur_seq[seq_idx].hz);
                    }
                }
            }
        }

        BSP_RTC_FormatHMS(hms);
        flash_phase = (uint8_t)((flash_phase + 1U) & 0x03U);
        UpdateSegAndLEDs(&snap, hms, (uint8_t)(flash_phase < 2U));

        /* Refresh 128x64 I2C1 OLED at 5 Hz (every 200 ms) */
        ui_div++;
        if (ui_div >= 2U) {
            ui_div = 0U;
            BSP_OLED_Clear();
            if (snap.oled_page == 1U) {
                RenderPage1_Pomodoro(&snap);
            } else if (snap.oled_page == 2U) {
                RenderPage2_Kernel();
            } else {
                RenderPage0_Dashboard(&snap, hms);
            }
            if (osMutexAcquire(g_i2c1Mutex, osWaitForever) == osOK) {
                BSP_OLED_Flush();
                (void)osMutexRelease(g_i2c1Mutex);
            }
        }

        osDelay(100U);
    }
}
