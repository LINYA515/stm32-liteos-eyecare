#ifndef APP_STATE_H
#define APP_STATE_H

#include <stdint.h>
#include "cmsis_os2.h"

/* Dimming Modes */
#define LIGHT_MODE_AUTO     0U
#define LIGHT_MODE_MANUAL   1U

/* Color Temperature Presets */
#define CT_FOCUS_5500K      0U
#define CT_WARM_4000K       1U
#define CT_REST_2700K       2U

/* Pomodoro States */
#define POMO_IDLE           0U
#define POMO_FOCUS          1U
#define POMO_BREAK          2U
#define POMO_PAUSED         3U

/* Buzzer Sound Cues */
#define SOUND_NONE          0U
#define SOUND_CLICK         1U
#define SOUND_ALARM_BEEP    2U
#define SOUND_VICTORY       3U
#define SOUND_FAULT         4U

#define HISTORY_CAPACITY    64U

/* Ergonomic thresholds (see report section 2.2 for the evidence behind each value) */
#define NEAR_EYE_THRESH_CM      30U   /* below the 33 cm ("one chi") reading distance guideline */
#define NEAR_EYE_HOLD_MS        5000U /* persistence window to reject transient leaning */
#define SEAT_AWAY_CM            120U
#define AWAY_STANDBY_SEC        180U
#define REST_RESET_SEC          600U  /* project rule: 10 min of confirmed absence */
#define SEDENTARY_LIMIT_SEC     (40UL * 60UL) /* NHC guideline: continuous near work <= 40 min */

typedef struct {
    uint16_t seq;
    uint32_t day_sec;
    uint16_t ambient_lux;
    uint8_t  brightness_pct;
    uint16_t dist_cm;
    int16_t  temp_tenths_c;
    uint8_t  fan_on;
    uint8_t  pomo_state;
    uint8_t  alarm_flags; /* bit0: near, bit1: sedentary, bit2: temp_fault, bit3: distance invalid */
} HistoryRecord_t;

typedef struct {
    /* Lighting */
    uint8_t  light_mode;
    uint8_t  color_temp;
    uint16_t target_lux;
    uint16_t ambient_lux;
    uint8_t  pot_pct;
    uint8_t  thermal_limit;
    uint16_t ntc_raw;
    uint8_t  manual_override_active;
    uint8_t  manual_override_pct;
    uint8_t  brightness_pct;
    uint8_t  saved_brightness_pct;
    uint8_t  rgb_r;
    uint8_t  rgb_g;
    uint8_t  rgb_b;

    /* Posture & Ultrasonic */
    uint16_t dist_cm;
    uint8_t  dist_valid; /* 0: unknown; dist_cm retains the last valid measurement */
    uint16_t near_thresh_cm;
    uint8_t  seat_present;
    uint8_t  seat_away_standby;
    uint8_t  near_eye_alarm;
    uint8_t  sedentary_alarm;
    uint32_t seated_sec;
    uint32_t away_sec;
    uint8_t  posture_compliance_pct;

    /* Temperature & Fan */
    int16_t  temp_tenths_c;
    int16_t  fan_on_tenths_c;
    int16_t  fan_off_tenths_c;
    uint8_t  temp_fault;
    uint8_t  temp_err_code;
    uint8_t  fan_on;

    /* Pomodoro & UI */
    uint8_t  pomo_state;
    uint8_t  pomo_prev_active_state;
    uint16_t focus_cfg_min;
    uint16_t break_cfg_min;
    uint16_t pomo_rem_sec;
    uint16_t pomo_total_sec;
    uint16_t pomodoros_done;
    uint8_t  demo_speed; /* 1 or 60 */
    uint8_t  oled_page;  /* 0, 1, 2 */
    uint8_t  alarm_muted;
    uint8_t  cfg_loaded;   /* 1 if parameters were restored from 24LC02 at boot */
} AppState_t;

extern AppState_t g_state;
extern osMutexId_t g_stateMutex;

uint8_t AppState_Init(void);
extern osMutexId_t g_i2c1Mutex;
void AppState_Lock(void);
void AppState_Unlock(void);
void AppState_SaveConfigEEPROM(void);
void AppState_LogHistory(void);
uint16_t AppState_GetHistoryCount(void);
uint8_t  AppState_GetHistoryItem(uint16_t idx, HistoryRecord_t *out_rec);

/* Caller must hold the state mutex. */
void AppPomo_ResetLocked(uint8_t start);
uint8_t AppPomo_AdvanceLocked(void);

void AppUI_RequestSound(uint8_t sound_id);
const char *AppState_PomoName(uint8_t st);
const char *AppState_ColorName(uint8_t ct);

/* 6 Application Task Entry Prototypes */
void Task_LightCtrl(void *arg);
void Task_EnvTemp(void *arg);
void Task_Posture(void *arg);
void Task_Pomodoro(void *arg);
void Task_UI(void *arg);
void Task_Comm(void *arg);

#endif /* APP_STATE_H */
