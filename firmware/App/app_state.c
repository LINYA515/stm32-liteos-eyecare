#include "app_state.h"
#include "bsp_i2c_oled.h"
#include "bsp_rtc.h"

AppState_t g_state;
osMutexId_t g_stateMutex = NULL;
osMutexId_t g_i2c1Mutex = NULL;

static HistoryRecord_t g_histRing[HISTORY_CAPACITY];
static uint16_t g_histHead = 0U;
static uint16_t g_histCount = 0U;
static uint16_t g_histSeq = 0U;

/*
 * 24LC02 parameter block (address 0x00, 10 bytes, little-endian, explicit layout):
 * [0] magic 0xA5 | [1] light_mode | [2] color_temp | [3..4] target_lux
 * [5..6] focus_min | [7..8] break_min | [9] checksum = 8-bit two's-complement sum of [0..8]
 */
#define CFG_LEN 10U

static uint8_t CfgChecksum(const uint8_t *b)
{
    uint8_t s = 0U, i;
    for (i = 0U; i < (CFG_LEN - 1U); i++) { s = (uint8_t)(s + b[i]); }
    return (uint8_t)(0U - s);
}

static uint8_t AppState_LoadConfigEEPROM(void)
{
    uint8_t b[CFG_LEN];
    uint16_t lux, fm, bm;
    if (!BSP_EEPROM_ReadBytes(0x00U, b, CFG_LEN)) { return 0U; }
    if ((b[0] != 0xA5U) || (CfgChecksum(b) != b[9])) { return 0U; }
    lux = (uint16_t)(b[3] | ((uint16_t)b[4] << 8U));
    fm  = (uint16_t)(b[5] | ((uint16_t)b[6] << 8U));
    bm  = (uint16_t)(b[7] | ((uint16_t)b[8] << 8U));
    if ((b[1] > LIGHT_MODE_MANUAL) || (b[2] > CT_REST_2700K) || (lux < 150U) || (lux > 900U) ||
        (fm < 1U) || (fm > 90U) || (bm < 1U) || (bm > 30U)) {
        return 0U; /* range check rejects stale or foreign data */
    }
    g_state.light_mode = b[1];
    g_state.color_temp = b[2];
    g_state.target_lux = lux;
    g_state.focus_cfg_min = fm;
    g_state.break_cfg_min = bm;
    g_state.pomo_total_sec = (uint16_t)(fm * 60U);
    g_state.pomo_rem_sec = g_state.pomo_total_sec;
    return 1U;
}

uint8_t AppState_Init(void)
{
    osMutexAttr_t attr = { "StateMux", osMutexRecursive | osMutexPrioInherit, NULL, 0U };
    g_stateMutex = osMutexNew(&attr);
    g_i2c1Mutex = osMutexNew(NULL);
    if ((g_stateMutex == NULL) || (g_i2c1Mutex == NULL)) { return 0U; }

    g_state.light_mode = LIGHT_MODE_AUTO;
    g_state.color_temp = CT_FOCUS_5500K;
    g_state.target_lux = 500U;
    g_state.ambient_lux = 450U;
    g_state.pot_pct = 50U;
    g_state.ntc_raw = 2048U;
    g_state.thermal_limit = 100U;
    g_state.manual_override_active = 0U;
    g_state.manual_override_pct = 60U;
    g_state.brightness_pct = 40U;
    g_state.saved_brightness_pct = 40U;

    g_state.dist_cm = 0U;
    g_state.dist_valid = 0U;
    g_state.near_thresh_cm = NEAR_EYE_THRESH_CM;
    g_state.seat_present = 1U;
    g_state.seat_away_standby = 0U;
    g_state.near_eye_alarm = 0U;
    g_state.sedentary_alarm = 0U;
    g_state.seated_sec = 0U;
    g_state.away_sec = 0U;
    g_state.posture_compliance_pct = 100U;

    g_state.temp_tenths_c = 254;
    g_state.fan_on_tenths_c = 285;  /* 28.5 C */
    g_state.fan_off_tenths_c = 265; /* 26.5 C */
    g_state.temp_fault = 0U;
    g_state.temp_err_code = 0U;
    g_state.fan_on = 0U;

    g_state.pomo_state = POMO_IDLE;
    g_state.pomo_prev_active_state = POMO_FOCUS;
    g_state.focus_cfg_min = 25U;
    g_state.break_cfg_min = 5U;
    g_state.pomo_rem_sec = 25U * 60U;
    g_state.pomo_total_sec = 25U * 60U;
    g_state.pomodoros_done = 0U;
    g_state.demo_speed = 1U;
    g_state.oled_page = 0U;
    g_state.alarm_muted = 0U;

    /* Before scheduler start there is no competing OLED transfer. */
    g_state.cfg_loaded = AppState_LoadConfigEEPROM();
    return 1U;
}

void AppState_Lock(void)
{
    if (g_stateMutex != NULL) {
        (void)osMutexAcquire(g_stateMutex, osWaitForever);
    }
}

void AppState_Unlock(void)
{
    if (g_stateMutex != NULL) {
        (void)osMutexRelease(g_stateMutex);
    }
}

void AppState_SaveConfigEEPROM(void)
{
    uint8_t b[CFG_LEN];
    /* Serialize the snapshot and both EEPROM pages; never wait for I2C under StateMux. */
    if (osMutexAcquire(g_i2c1Mutex, osWaitForever) != osOK) { return; }
    AppState_Lock();
    b[0] = 0xA5U;
    b[1] = g_state.light_mode;
    b[2] = g_state.color_temp;
    b[3] = (uint8_t)(g_state.target_lux & 0xFFU);
    b[4] = (uint8_t)(g_state.target_lux >> 8U);
    b[5] = (uint8_t)(g_state.focus_cfg_min & 0xFFU);
    b[6] = (uint8_t)(g_state.focus_cfg_min >> 8U);
    b[7] = (uint8_t)(g_state.break_cfg_min & 0xFFU);
    b[8] = (uint8_t)(g_state.break_cfg_min >> 8U);
    AppState_Unlock();
    b[9] = CfgChecksum(b);
    (void)BSP_EEPROM_WriteBytes(0x00U, b, CFG_LEN);
    (void)osMutexRelease(g_i2c1Mutex);
}

void AppState_LogHistory(void)
{
    HistoryRecord_t rec;
    uint8_t flags = 0U;

    AppState_Lock();
    g_histSeq++;
    rec.seq = g_histSeq;
    rec.day_sec = BSP_RTC_GetDaySeconds();
    rec.ambient_lux = g_state.ambient_lux;
    rec.brightness_pct = g_state.brightness_pct;
    rec.dist_cm = g_state.dist_cm;
    rec.temp_tenths_c = g_state.temp_tenths_c;
    rec.fan_on = g_state.fan_on;
    rec.pomo_state = g_state.pomo_state;
    if (g_state.near_eye_alarm)  { flags |= 0x01U; }
    if (g_state.sedentary_alarm) { flags |= 0x02U; }
    if (g_state.temp_fault)      { flags |= 0x04U; }
    if (!g_state.dist_valid)     { flags |= 0x08U; }
    rec.alarm_flags = flags;

    g_histRing[g_histHead] = rec;
    g_histHead = (uint16_t)((g_histHead + 1U) % HISTORY_CAPACITY);
    if (g_histCount < HISTORY_CAPACITY) {
        g_histCount++;
    }
    AppState_Unlock();
}

uint16_t AppState_GetHistoryCount(void)
{
    return g_histCount;
}

uint8_t AppState_GetHistoryItem(uint16_t idx, HistoryRecord_t *out_rec)
{
    uint16_t start, pos;
    if ((idx >= g_histCount) || (out_rec == 0)) {
        return 0U;
    }
    AppState_Lock();
    start = (g_histCount < HISTORY_CAPACITY) ? 0U : g_histHead;
    pos = (uint16_t)((start + idx) % HISTORY_CAPACITY);
    *out_rec = g_histRing[pos];
    AppState_Unlock();
    return 1U;
}

const char *AppState_PomoName(uint8_t st)
{
    switch (st) {
        case POMO_FOCUS:  return "FOCUS";
        case POMO_BREAK:  return "BREAK";
        case POMO_PAUSED: return "PAUSE";
        default:          return "IDLE";
    }
}

const char *AppState_ColorName(uint8_t ct)
{
    switch (ct) {
        case CT_WARM_4000K: return "WARM";
        case CT_REST_2700K: return "REST";
        default:            return "FOCUS";
    }
}
