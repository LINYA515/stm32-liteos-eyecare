#include "app_state.h"
#include "bsp_adc_dma.h"
#include "bsp_guard.h"
#include "bsp_pwm_capture.h"

/*
 * Member B: Task_LightCtrl
 * Ambient-feedforward constant-illuminance dimming + manual knob + 3 colour temperatures.
 *
 * Control law (desk illuminance model E_desk = E_amb + k * D):
 *   D_req = clamp((E_target - E_amb) / k, 0, 100 %), k = LAMP_GAIN_LX_PER_PCT
 * The LDR is assumed to face away from the lamp so that it measures ambient light only;
 * k must be calibrated on the real lamp (desk lux at 100 % duty minus ambient, divided by 100).
 * A +/-3 % deadband and an 8 %/80 ms slew limit suppress visible brightness steps.
 */
#define LAMP_GAIN_LX_PER_PCT   6U    /* assumed: 600 lx added at 100 % duty */
#define DIM_DEADBAND_PCT       3U
#define DIM_SLEW_PCT_PER_STEP  8U    /* per 80 ms control period = 100 %/s max slew */
void Task_LightCtrl(void *arg)
{
    uint8_t last_pot = BSP_ADC_GetPotPercent();
    uint8_t current_bright = 40U;
    uint8_t blink_phase = 0U;
    (void)arg;

    for (;;) {
        BSP_Guard_Beat(0U);
        uint16_t amb_lux = BSP_ADC_GetAmbientLux();
        uint8_t  pot_pct = BSP_ADC_GetPotPercent();
        uint16_t ntc = BSP_ADC_GetRawNTC();
        uint8_t  thermal_limit = BSP_NTC_GetLimit(ntc);
        uint8_t  mode, ct, away_stby, near_alm, muted;
        uint16_t target_lux;
        uint8_t  desired_bright;
        uint8_t  r_mul = 100U, g_mul = 95U, b_mul = 100U;
        uint8_t  r_out, g_out, b_out;

        /* Detect physical knob rotation (>2% change cancels remote manual override) */
        if ((pot_pct > (uint8_t)(last_pot + 2U)) || ((pot_pct + 2U) < last_pot)) {
            AppState_Lock();
            g_state.manual_override_active = 0U;
            AppState_Unlock();
            last_pot = pot_pct;
        }

        AppState_Lock();
        g_state.ambient_lux = amb_lux;
        g_state.pot_pct = pot_pct;
        mode = g_state.light_mode;
        ct = g_state.color_temp;
        target_lux = g_state.target_lux;
        away_stby = g_state.seat_away_standby;
        near_alm = g_state.near_eye_alarm;
        muted = g_state.alarm_muted;

        if (mode == LIGHT_MODE_MANUAL) {
            desired_bright = g_state.manual_override_active ? g_state.manual_override_pct : pot_pct;
        } else {
            /* Lamp contributes up to 600 lux at 100% duty (6 lux per 1%) */
            if (amb_lux >= target_lux) {
                desired_bright = 0U;
            } else {
                uint32_t deficit = (uint32_t)(target_lux - amb_lux);
                uint32_t calc = deficit / LAMP_GAIN_LX_PER_PCT;
                if (calc > 100UL) { calc = 100UL; }
                desired_bright = (uint8_t)calc;
            }
            /* Deadband +/- 3% to prevent micro-flicker */
            if ((desired_bright > current_bright) && ((desired_bright - current_bright) <= DIM_DEADBAND_PCT)) {
                desired_bright = current_bright;
            } else if ((current_bright > desired_bright) && ((current_bright - desired_bright) <= DIM_DEADBAND_PCT)) {
                desired_bright = current_bright;
            }
        }

        g_state.saved_brightness_pct = desired_bright;
        if (away_stby) {
            /* Energy-saving 10% standby while user is away >= 3 min */
            desired_bright = (desired_bright > 10U) ? 10U : desired_bright;
        }
        AppState_Unlock();

        /* Smooth ramp limiter: max +/- 8% per 80 ms step */
        if (desired_bright > current_bright) {
            uint8_t step = (uint8_t)(desired_bright - current_bright);
            current_bright = (uint8_t)(current_bright + ((step > DIM_SLEW_PCT_PER_STEP) ? DIM_SLEW_PCT_PER_STEP : step));
        } else if (current_bright > desired_bright) {
            uint8_t step = (uint8_t)(current_bright - desired_bright);
            current_bright = (uint8_t)(current_bright - ((step > DIM_SLEW_PCT_PER_STEP) ? DIM_SLEW_PCT_PER_STEP : step));
        }

        /* Limit immediately. Recovery then starts at this level through the same slew limiter. */
        if (current_bright > thermal_limit) { current_bright = thermal_limit; }

        /* Apply color temperature spectral weights */
        if (ct == CT_WARM_4000K) {
            r_mul = 100U; g_mul = 78U; b_mul = 42U;
        } else if (ct == CT_REST_2700K) {
            r_mul = 100U; g_mul = 55U; b_mul = 18U;
        } else {
            r_mul = 100U; g_mul = 95U; b_mul = 100U;
        }

        r_out = (uint8_t)(((uint16_t)current_bright * r_mul) / 100U);
        g_out = (uint8_t)(((uint16_t)current_bright * g_mul) / 100U);
        b_out = (uint8_t)(((uint16_t)current_bright * b_mul) / 100U);

        /* Soft red breathing warning when posture is too close */
        blink_phase = (uint8_t)((blink_phase + 1U) & 0x07U);
        if (near_alm && (!muted) && (blink_phase < 4U)) {
            r_out = 90U;
            g_out = 8U;
            b_out = 8U;
        }

        /* A posture warning must not bypass the lamp protection. */
        if (r_out > thermal_limit) { r_out = thermal_limit; }
        if (g_out > thermal_limit) { g_out = thermal_limit; }
        if (b_out > thermal_limit) { b_out = thermal_limit; }
        BSP_RGB_SetDuty(r_out, g_out, b_out);
        BSP_Guard_DAC(current_bright);

        AppState_Lock();
        g_state.ntc_raw = ntc;
        g_state.thermal_limit = thermal_limit;
        g_state.brightness_pct = current_bright;
        g_state.rgb_r = r_out;
        g_state.rgb_g = g_out;
        g_state.rgb_b = b_out;
        AppState_Unlock();

        osDelay(80U);
    }
}
