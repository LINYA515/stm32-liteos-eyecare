#include "bsp_guard.h"
#include "app_state.h"
#include "bsp_sys.h"
#include "bsp_uart_dma.h"
#include "bsp_adc_dma.h"
#include "bsp_pwm_capture.h"
#include "bsp_ds18b20.h"
#include "bsp_gpio_exti.h"
#include "bsp_spi_seg.h"
#include "bsp_i2c_oled.h"
#include "bsp_rtc.h"
#include "bsp_can_test.h"

static char g_oledRleBuf[2200];
static uint8_t g_simBridgeActive = 0U;
static uint8_t g_canActive, g_canPending;
volatile uint32_t g_testMode;  /* Written by the simulation rig, never by a UART command. */

static uint32_t AlertPayload(void)
{
    uint32_t event;
    AppState_Lock();
    event = ((uint32_t)g_state.near_eye_alarm | ((uint32_t)g_state.sedentary_alarm << 1)
            | ((uint32_t)g_state.temp_fault << 2) | ((!g_state.dist_valid) ? 8U : 0U))
            | ((uint32_t)g_state.thermal_limit << 8)
            | ((uint32_t)g_state.brightness_pct << 16) | ((uint32_t)g_state.fan_on << 24);
    AppState_Unlock();
    return event;
}

static void PublishAlert(void)
{
    static uint32_t last, seq;
    uint32_t event = AlertPayload();
    if (g_canPending || event != last) {
        char msg[64];
        char *end = msg + sizeof(msg) - 1U;
        uint8_t ok = BSP_CAN_Publish(event);
        char *p = StrAppend(msg, end, "[CAN] seq=");
        p = StrAppendU32(p, end, ++seq);
        p = StrAppend(p, end, " event="); p = StrAppendU32(p, end, event);
        p = StrAppend(p, end, " ok="); p = StrAppendU32(p, end, ok);
        StrAppend(p, end, "\r\n");
        BSP_UART_SendStr(UART_PORT_SIM, msg);
        last = event;
        g_canPending = 0U;
    }
}

static void CsvSend(uint8_t port, const char *s, uint32_t *bytes, uint32_t *word)
{
    const char *p = s;
    while (*p) {
        *word = (*word << 8U) | (uint8_t)*p++;
        (*bytes)++;
        if ((*bytes & 3U) == 0U) {
            CRC->DR = *word;
            *word = 0U;
        }
    }
    BSP_UART_SendStr(port, s);
}

static uint8_t StrStartsWith(const char *s, const char *prefix)
{
    while (*prefix != '\0') {
        if (*s++ != *prefix++) {
            return 0U;
        }
    }
    return 1U;
}

static int32_t ParseInt(const char *s, const char **next_out)
{
    int32_t sign = 1;
    int32_t val = 0;
    while (*s == ' ') { s++; }
    if (*s == '-') { sign = -1; s++; }
    while ((*s >= '0') && (*s <= '9')) {
        val = (val * 10) + (int32_t)(*s - '0');
        s++;
    }
    if (next_out) { *next_out = s; }
    return val * sign;
}

static void HandleSimCommand(const char *cmd)
{
    g_simBridgeActive = 1U; /* simulation host opt-in; no sensor overrides at physical boot */
    if (StrStartsWith(cmd, "SIM WDG ONCE") && cmd[12] == '\0') {
        if (g_testMode == 0x45435453UL) {
            char msg[48];
            char *end = msg + sizeof(msg) - 1U;
            char *p = StrAppend(msg, end, "[WDG] task=0 feeds=");
            g_testMode = 0U;
            BSP_Guard_OmitLight();
            p = StrAppendU32(p, end, BSP_Guard_Feeds());
            StrAppend(p, end, "\r\n");
            BSP_UART_SendStr(UART_PORT_SIM, msg);
        } else {
            BSP_UART_SendStr(UART_PORT_SIM, "[WDG] disabled\r\n");
        }
    } else if (StrStartsWith(cmd, "SIM CAN ") && (cmd[8] == '0' || cmd[8] == '1') && cmd[9] == '\0') {
        g_canPending = g_canActive = (uint8_t)(cmd[8] == '1');
    } else if (StrStartsWith(cmd, "SIM LUX ")) {
        int32_t v = ParseInt(cmd + 8, 0);
        if (v < 0) { v = 0; }
        BSP_ADC_SimSetLux((uint16_t)v);
    } else if (StrStartsWith(cmd, "SIM NTC ")) {
        const char *p = cmd + 8;
        uint32_t adc = 0U;
        if (!*p) { return; }
        while (*p >= '0' && *p <= '9') {
            adc = adc * 10U + (uint32_t)(*p++ - '0');
            if (adc > 4095U) { return; }
        }
        if (!*p) { BSP_ADC_SimSetNTC((uint16_t)adc); }
    } else if (StrStartsWith(cmd, "SIM POT ")) {
        int32_t v = ParseInt(cmd + 8, 0);
        if (v < 0) { v = 0; }
        BSP_ADC_SimSetPotRaw((uint16_t)v);
    } else if (StrStartsWith(cmd, "SIM DIST ")) {
        int32_t cm = ParseInt(cmd + 9, 0);
        if (cm <= 0 || cm > 300) {
            BSP_Ultrasonic_SimSetEchoUs(35000UL); /* Timeout / unknown, never confirmed absence */
        } else {
            BSP_Ultrasonic_SimSetEchoUs((uint32_t)cm * 58UL);
        }
    } else if (StrStartsWith(cmd, "SIM TEMP ")) {
        int32_t tenths = ParseInt(cmd + 9, 0);
        BSP_DS18B20_SimSetTemp((int16_t)tenths);
    } else if (StrStartsWith(cmd, "SIM TFAULT ")) {
        int32_t fm = ParseInt(cmd + 11, 0);
        BSP_DS18B20_SimSetFault((uint8_t)fm);
    } else if (StrStartsWith(cmd, "SIM KEY ")) {
        int32_t kid = ParseInt(cmd + 8, 0);
        BSP_Key_SimTrigger((uint8_t)kid);
    }
}

static void HandleControlCommand(uint8_t reply_port, const char *cmd)
{
    if (StrStartsWith(cmd, "MODE AUTO")) {
        AppState_Lock();
        g_state.light_mode = LIGHT_MODE_AUTO;
        AppState_Unlock();
        AppState_SaveConfigEEPROM();
        BSP_UART_SendStr(reply_port, "OK MODE=AUTO\r\n");
    } else if (StrStartsWith(cmd, "MODE MANUAL")) {
        AppState_Lock();
        g_state.light_mode = LIGHT_MODE_MANUAL;
        AppState_Unlock();
        AppState_SaveConfigEEPROM();
        BSP_UART_SendStr(reply_port, "OK MODE=MANUAL\r\n");
    } else if (StrStartsWith(cmd, "BRIGHT ")) {
        int32_t pct = ParseInt(cmd + 7, 0);
        if (pct < 0) { pct = 0; }
        if (pct > 100) { pct = 100; }
        AppState_Lock();
        g_state.light_mode = LIGHT_MODE_MANUAL;
        g_state.manual_override_active = 1U;
        g_state.manual_override_pct = (uint8_t)pct;
        AppState_Unlock();
        BSP_UART_SendStr(reply_port, "OK BRIGHT\r\n");
    } else if (StrStartsWith(cmd, "LUX ")) {
        int32_t lx = ParseInt(cmd + 4, 0);
        if (lx < 150) { lx = 150; }
        if (lx > 900) { lx = 900; }
        AppState_Lock();
        g_state.target_lux = (uint16_t)lx;
        AppState_Unlock();
        AppState_SaveConfigEEPROM();
        BSP_UART_SendStr(reply_port, "OK TARGET_LUX\r\n");
    } else if (StrStartsWith(cmd, "COLOR ")) {
        const char *arg = cmd + 6;
        uint8_t ct = CT_FOCUS_5500K;
        if (StrStartsWith(arg, "WARM"))      { ct = CT_WARM_4000K; }
        else if (StrStartsWith(arg, "REST")) { ct = CT_REST_2700K; }
        AppState_Lock();
        g_state.color_temp = ct;
        AppState_Unlock();
        AppState_SaveConfigEEPROM();
        BSP_UART_SendStr(reply_port, "OK COLOR\r\n");
    } else if (StrStartsWith(cmd, "POMO START")) {
        AppState_Lock();
        if (g_state.pomo_state == POMO_PAUSED) {
            (void)AppPomo_AdvanceLocked();
            g_state.pomo_state = g_state.pomo_prev_active_state;
        } else {
            AppPomo_ResetLocked(1U);
        }
        AppState_Unlock();
        AppUI_RequestSound(SOUND_CLICK);
        AppState_LogHistory();
        BSP_UART_SendStr(reply_port, "OK POMO=START\r\n");
    } else if (StrStartsWith(cmd, "POMO PAUSE")) {
        AppState_Lock();
        uint8_t changed = AppPomo_AdvanceLocked();
        if ((g_state.pomo_state == POMO_FOCUS) || (g_state.pomo_state == POMO_BREAK)) {
            g_state.pomo_prev_active_state = g_state.pomo_state;
            g_state.pomo_state = POMO_PAUSED;
        }
        AppState_Unlock();
        if (changed) { AppState_LogHistory(); }
        BSP_UART_SendStr(reply_port, "OK POMO=PAUSE\r\n");
    } else if (StrStartsWith(cmd, "POMO RESET")) {
        AppState_Lock();
        AppPomo_ResetLocked(0U);
        AppState_Unlock();
        BSP_UART_SendStr(reply_port, "OK POMO=RESET\r\n");
    } else if (StrStartsWith(cmd, "POMO SET ")) {
        const char *nxt = 0;
        int32_t fm = ParseInt(cmd + 9, &nxt);
        int32_t bm = ParseInt(nxt, 0);
        if (fm < 1) { fm = 1; }
        if (fm > 90) { fm = 90; }
        if (bm < 1) { bm = 1; }
        if (bm > 30) { bm = 30; }
        AppState_Lock();
        g_state.focus_cfg_min = (uint16_t)fm;
        g_state.break_cfg_min = (uint16_t)bm;
        if (g_state.pomo_state == POMO_IDLE) {
            g_state.pomo_total_sec = (uint16_t)(fm * 60);
            g_state.pomo_rem_sec   = g_state.pomo_total_sec;
        }
        AppState_Unlock();
        AppState_SaveConfigEEPROM();
        BSP_UART_SendStr(reply_port, "OK POMO_SET\r\n");
    } else if (StrStartsWith(cmd, "SPEED ")) {
        int32_t sp = ParseInt(cmd + 6, 0);
        AppState_Lock();
        uint8_t changed = AppPomo_AdvanceLocked();
        g_state.demo_speed = (sp >= 60) ? 60U : 1U;
        AppState_Unlock();
        if (changed) { AppState_LogHistory(); }
        BSP_UART_SendStr(reply_port, (sp >= 60) ? "OK SPEED=60X\r\n" : "OK SPEED=1X\r\n");
    } else if (StrStartsWith(cmd, "PAGE ")) {
        int32_t pg = ParseInt(cmd + 5, 0);
        if ((pg >= 1) && (pg <= 3)) {
            AppState_Lock();
            g_state.oled_page = (uint8_t)(pg - 1);
            AppState_Unlock();
            BSP_UART_SendStr(reply_port, "OK PAGE\r\n");
        }
    } else if (StrStartsWith(cmd, "MUTE")) {
        AppState_Lock();
        g_state.alarm_muted = (uint8_t)!g_state.alarm_muted;
        AppState_Unlock();
        BSP_UART_SendStr(reply_port, "OK MUTE_TOGGLE\r\n");
    } else if (StrStartsWith(cmd, "TIME ")) {
        const char *p = cmd + 5;
        int32_t hh = ParseInt(p, &p);
        if (*p == ':') { p++; }
        int32_t mm = ParseInt(p, &p);
        if (*p == ':') { p++; }
        int32_t ss = ParseInt(p, 0);
        BSP_RTC_SetHMS((uint8_t)hh, (uint8_t)mm, (uint8_t)ss);
        BSP_UART_SendStr(reply_port, "OK RTC_SET\r\n");
    } else if (StrStartsWith(cmd, "GUARD")) {
        /* Local CAN diagnostic: [alarm flags, thermal cap, brightness, fan]. */
        char msg[160];
        char *end = msg + sizeof(msg) - 2U;
        uint32_t event = AlertPayload();
        uint8_t loop = BSP_CAN_Loopback(event);
        char *p = StrAppend(msg, end, "[GUARD] boots=");
        p = StrAppendU32(p, end, BSP_Guard_Boots());
        p = StrAppend(p, end, " valid="); p = StrAppendU32(p, end, BSP_Guard_RecordValid());
        p = StrAppend(p, end, " low="); p = StrAppendU32(p, end, BSP_Guard_LowSupply());
        p = StrAppend(p, end, " feeds="); p = StrAppendU32(p, end, BSP_Guard_Feeds());
        p = StrAppend(p, end, " dac="); p = StrAppendU32(p, end, DAC->DHR12R1);
        p = StrAppend(p, end, " can="); p = StrAppendU32(p, end, loop);
        p = StrAppend(p, end, " event="); p = StrAppendU32(p, end, event);
        StrAppend(p, end, "\r\n");
        BSP_UART_SendStr(reply_port, msg);
    } else if (StrStartsWith(cmd, "STATUS")) {
        char buf[240];
        char hms[9];
        KernelStats_t ks;
        char *p = buf, *end = &buf[sizeof(buf) - 1U];
        BSP_RTC_FormatHMS(hms);
        BSP_GetKernelStats(&ks);
        AppState_Lock();
        p = StrAppend(p, end, "[STATUS] RTC=");
        p = StrAppend(p, end, hms);
        p = StrAppend(p, end, " MODE=");
        p = StrAppend(p, end, (g_state.light_mode == LIGHT_MODE_AUTO) ? "AUTO" : "MANUAL");
        p = StrAppend(p, end, " LUX=");
        p = StrAppendU32(p, end, g_state.ambient_lux);
        p = StrAppend(p, end, " LAMP=");
        p = StrAppendU32(p, end, g_state.brightness_pct);
        p = StrAppend(p, end, "% DIST=");
        p = StrAppendU32(p, end, g_state.dist_cm);
        p = StrAppend(p, end, "cm DISTOK=");
        p = StrAppendU32(p, end, g_state.dist_valid);
        p = StrAppend(p, end, " TEMP=");
        p = StrAppendTenths(p, end, g_state.temp_tenths_c);
        p = StrAppend(p, end, "C FAN=");
        p = StrAppendU32(p, end, g_state.fan_on);
        p = StrAppend(p, end, " POMO=");
        p = StrAppend(p, end, AppState_PomoName(g_state.pomo_state));
        p = StrAppend(p, end, " HEAP_FREE=");
        p = StrAppendU32(p, end, ks.heap_free);
        p = StrAppend(p, end, "B\r\n");
        AppState_Unlock();
        BSP_UART_SendStr(reply_port, buf);
    } else if (StrStartsWith(cmd, "EXPORT CSV")) {
        uint16_t cnt = AppState_GetHistoryCount();
        uint16_t i;
        uint32_t bytes = 0U, word = 0U, rows = 0U;
        CRC->CR = CRC_CR_RESET;
        BSP_UART_SendStr(reply_port, "CSV_BEGIN\r\n");
        CsvSend(reply_port, "seq,rtc_time,ambient_lux,brightness_pct,dist_cm,temp_c,fan_on,pomo_state,alarm_flags\r\n", &bytes, &word);
        for (i = 0U; i < cnt; i++) {
            HistoryRecord_t rec;
            if (AppState_GetHistoryItem(i, &rec)) {
                char row[128];
                char *p = row, *end = &row[sizeof(row) - 1U];
                uint32_t h = rec.day_sec / 3600UL;
                uint32_t m = (rec.day_sec / 60UL) % 60UL;
                uint32_t s = rec.day_sec % 60UL;
                p = StrAppendU32(p, end, rec.seq);
                p = StrAppend(p, end, ",");
                if (h < 10U) { p = StrAppend(p, end, "0"); }
                p = StrAppendU32(p, end, h);
                p = StrAppend(p, end, ":");
                if (m < 10U) { p = StrAppend(p, end, "0"); }
                p = StrAppendU32(p, end, m);
                p = StrAppend(p, end, ":");
                if (s < 10U) { p = StrAppend(p, end, "0"); }
                p = StrAppendU32(p, end, s);
                p = StrAppend(p, end, ",");
                p = StrAppendU32(p, end, rec.ambient_lux);
                p = StrAppend(p, end, ",");
                p = StrAppendU32(p, end, rec.brightness_pct);
                p = StrAppend(p, end, ",");
                if (!(rec.alarm_flags & 0x08U)) { p = StrAppendU32(p, end, rec.dist_cm); }
                p = StrAppend(p, end, ",");
                p = StrAppendTenths(p, end, rec.temp_tenths_c);
                p = StrAppend(p, end, ",");
                p = StrAppendU32(p, end, rec.fan_on);
                p = StrAppend(p, end, ",");
                p = StrAppend(p, end, AppState_PomoName(rec.pomo_state));
                p = StrAppend(p, end, ",");
                p = StrAppendU32(p, end, rec.alarm_flags);
                p = StrAppend(p, end, "\r\n");
                CsvSend(reply_port, row, &bytes, &word);
                rows++;
            }
        }
        if (bytes & 3U) { CRC->DR = word << ((4U - (bytes & 3U)) * 8U); }
        BSP_UART_SendStr(reply_port, "CSV_END\r\n");
        {
            char msg[64];
            char *end = msg + sizeof(msg) - 1U;
            char *p = StrAppend(msg, end, "[CRC] rows=");
            p = StrAppendU32(p, end, rows);
            p = StrAppend(p, end, " bytes="); p = StrAppendU32(p, end, bytes);
            p = StrAppend(p, end, " crc="); p = StrAppendU32(p, end, CRC->DR);
            StrAppend(p, end, "\r\n");
            BSP_UART_SendStr(reply_port, msg);
        }
    } else if (StrStartsWith(cmd, "HELP")) {
        BSP_UART_SendStr(reply_port, "CMDS: STATUS | GUARD | EXPORT CSV | MODE AUTO/MANUAL | BRIGHT n | LUX n | COLOR FOCUS/WARM/REST | POMO START/PAUSE/RESET/SET f b | SPEED 1/60 | PAGE 1..3 | MUTE | TIME HH:MM:SS\r\n");
    }
}

static void SendSimTelemetry(uint8_t force_oled)
{
    AppState_t s;
    KernelStats_t ks;
    uint8_t seg[8];
    char hms[9];
    char tel[512];
    char *p = tel, *end = &tel[sizeof(tel) - 2U];
    uint8_t i;

    AppState_Lock();
    s = g_state;
    AppState_Unlock();

    BSP_GetKernelStats(&ks);
    BSP_Seg_GetRaw(seg);
    BSP_RTC_FormatHMS(hms);

    p = StrAppend(p, end, "$TEL,tick=");
    p = StrAppendU32(p, end, BSP_GetMillis());
    p = StrAppend(p, end, ",lux=");    p = StrAppendU32(p, end, s.ambient_lux);
    p = StrAppend(p, end, ",pot=");    p = StrAppendU32(p, end, s.pot_pct);
    p = StrAppend(p, end, ",ntc=");    p = StrAppendU32(p, end, s.ntc_raw);
    p = StrAppend(p, end, ",cap=");    p = StrAppendU32(p, end, s.thermal_limit);
    p = StrAppend(p, end, ",dist=");   p = StrAppendU32(p, end, s.dist_cm);
    p = StrAppend(p, end, ",distok="); p = StrAppendU32(p, end, s.dist_valid);
    p = StrAppend(p, end, ",seat=");   p = StrAppendU32(p, end, s.seat_present);
    p = StrAppend(p, end, ",stby=");   p = StrAppendU32(p, end, s.seat_away_standby);
    p = StrAppend(p, end, ",near=");   p = StrAppendU32(p, end, s.near_eye_alarm);
    p = StrAppend(p, end, ",sed=");    p = StrAppendU32(p, end, s.sedentary_alarm);
    p = StrAppend(p, end, ",temp=");   p = StrAppendI32(p, end, s.temp_tenths_c);
    p = StrAppend(p, end, ",tfault="); p = StrAppendU32(p, end, s.temp_fault);
    p = StrAppend(p, end, ",fan=");    p = StrAppendU32(p, end, s.fan_on);
    p = StrAppend(p, end, ",mode=");   p = StrAppendU32(p, end, s.light_mode);
    p = StrAppend(p, end, ",tlux=");   p = StrAppendU32(p, end, s.target_lux);
    p = StrAppend(p, end, ",ct=");     p = StrAppendU32(p, end, s.color_temp);
    p = StrAppend(p, end, ",bright="); p = StrAppendU32(p, end, s.brightness_pct);
    p = StrAppend(p, end, ",r=");      p = StrAppendU32(p, end, s.rgb_r);
    p = StrAppend(p, end, ",g=");      p = StrAppendU32(p, end, s.rgb_g);
    p = StrAppend(p, end, ",b=");      p = StrAppendU32(p, end, s.rgb_b);
    p = StrAppend(p, end, ",buzz=");   p = StrAppendU32(p, end, BSP_Buzzer_GetFreq());
    p = StrAppend(p, end, ",mute=");   p = StrAppendU32(p, end, s.alarm_muted);
    p = StrAppend(p, end, ",leds=");   p = StrAppendU32(p, end, BSP_LED_GetBar());
    p = StrAppend(p, end, ",seg=");
    for (i = 0U; i < 8U; i++) {
        p = StrAppendHexByte(p, end, seg[i]);
    }
    p = StrAppend(p, end, ",pomo=");   p = StrAppend(p, end, AppState_PomoName(s.pomo_state));
    p = StrAppend(p, end, ",rem=");    p = StrAppendU32(p, end, s.pomo_rem_sec);
    p = StrAppend(p, end, ",tot=");    p = StrAppendU32(p, end, s.pomo_total_sec);
    p = StrAppend(p, end, ",done=");   p = StrAppendU32(p, end, s.pomodoros_done);
    p = StrAppend(p, end, ",comp=");   p = StrAppendU32(p, end, s.posture_compliance_pct);
    p = StrAppend(p, end, ",seat_s="); p = StrAppendU32(p, end, s.seated_sec);
    p = StrAppend(p, end, ",spd=");    p = StrAppendU32(p, end, s.demo_speed);
    p = StrAppend(p, end, ",page=");   p = StrAppendU32(p, end, s.oled_page);
    p = StrAppend(p, end, ",rtc=");    p = StrAppend(p, end, hms);
    p = StrAppend(p, end, ",rtcsrc="); p = StrAppendU32(p, end, BSP_RTC_GetSource());
    p = StrAppend(p, end, ",cfg=");    p = StrAppendU32(p, end, s.cfg_loaded);
    p = StrAppend(p, end, ",heap=");   p = StrAppendU32(p, end, ks.heap_free);
    p = StrAppend(p, end, ",hpeak=");  p = StrAppendU32(p, end, ks.heap_peak);
    p = StrAppend(p, end, ",stk=");
    for (i = 0U; i < 6U; i++) {
        if (i > 0U) { p = StrAppend(p, end, "/"); }
        p = StrAppendU32(p, end, ks.task_stack_peak_pct[i]);
    }
    p = StrAppend(p, end, "\n");
    BSP_UART_SendStr(UART_PORT_SIM, tel);

    if (g_simBridgeActive && (force_oled || BSP_OLED_IsDirty())) {
        uint16_t rle_len;
        BSP_OLED_ClearDirty();
        g_oledRleBuf[0] = '$'; g_oledRleBuf[1] = 'O'; g_oledRleBuf[2] = 'L';
        g_oledRleBuf[3] = 'E'; g_oledRleBuf[4] = 'D'; g_oledRleBuf[5] = ',';
        rle_len = BSP_OLED_EncodeRLE(&g_oledRleBuf[6], (uint16_t)(sizeof(g_oledRleBuf) - 8U));
        g_oledRleBuf[6U + rle_len] = '\n';
        g_oledRleBuf[7U + rle_len] = '\0';
        BSP_UART_SendBytes(UART_PORT_SIM, g_oledRleBuf, (uint16_t)(7U + rle_len));
    }
}

/*
 * Member D: Task_Comm
 * UART4: 2 Hz physical-boot telemetry; SIM commands opt into the nominal 20 Hz twin stream.
 * The full stream rate depends on transport capacity; 115200 baud is not a 20 Hz OLED guarantee.
 */
void Task_Comm(void *arg)
{
    char line[128];
    uint8_t sync_cnt = 0U;
    (void)arg;

    for (;;) {
        BSP_Guard_Beat(5U);
        BSP_Guard_Poll();
        while (BSP_UART_ReadLine(UART_PORT_SIM, line, sizeof(line))) {
            if (StrStartsWith(line, "SIM ")) {
                HandleSimCommand(line);
            } else {
                HandleControlCommand(UART_PORT_SIM, line);
            }
        }
        while (BSP_UART_ReadLine(UART_PORT_BT, line, sizeof(line))) {
            HandleControlCommand(UART_PORT_BT, line);
        }
        while (BSP_UART_ReadLine(UART_PORT_CONSOLE, line, sizeof(line))) {
            HandleControlCommand(UART_PORT_CONSOLE, line);
        }

        if (g_canActive) { PublishAlert(); }
        sync_cnt++;
        if (g_simBridgeActive || sync_cnt >= 10U) {
            SendSimTelemetry((uint8_t)(sync_cnt >= 10U));
        }
        if (sync_cnt >= 10U) {
            sync_cnt = 0U;
        }

        osDelay(50U); /* 20 Hz telemetry rate */
    }
}
