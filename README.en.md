<p align="center">
  <a href="README.md">简体中文</a> / <strong>English</strong> &nbsp; · &nbsp; <a href="#simulation">Demo</a> · <a href="#quick-start">Run</a> · <a href="#hardware">Board</a> · <a href="#project-defense">Video</a>
</p>

![EyeCare Study Desk Companion, proposed STM32F103ZCT6 assembly](docs/media/eyecare-en.png)

**EyeCare** is a study desk prototype built around an STM32F103ZCT6 running OpenHarmony LiteOS-M. It adjusts the light, tracks focus sessions and time away from the desk, warns when a reader gets too close to the sensor, and controls a fan from the room temperature. A separate thermistor limits each color channel when the lamp board gets hot.

A hand turning a page can briefly block the ultrasonic sensor. When the echo disappears, the firmware marks the distance as unknown and pauses the seated-time counter. It caps brightness at 10% only after **three continuous minutes** of valid readings **above 120 cm**.

[Report (ZH)](交付物/智能嵌入式系统实践S_综合设计报告_智能护眼学习桌面伴侣.pdf) · [3D model](hardware/layout/StudyBoard.glb) · [Keil](firmware/MDK-ARM/EyeCare_LiteOSM.uvprojx) · [CubeMX](hardware/EyeCare_ZC/EyeCare_ZC.ioc) · [ZIP](https://github.com/LINYA515/stm32-liteos-eyecare/archive/refs/heads/main.zip)

## Simulation

![Renode recording showing a missing echo, recovery, a proximity alert at 21 cm, and a return to 55 cm](docs/media/renode-demo.gif)

*18 seconds of ARM firmware running in Renode. The left pane shows firmware output. The right pane controls the simulated inputs.*

Watch the distance on the OLED. With ambient light set to **80 lx**, the echo disappears at 55 cm and the brightness command holds at 70%. Once the echo returns, the target moves to 21 cm. The alert appears after about five seconds and clears when the target returns to 55 cm.

### Two builds under the same signal loss

In a separate test at **180 lx** with long timers set to **60×**, the elapsed time between echo loss and recovery was **5.382 s** ([Original build](tests/results/echo_before.json)) and **5.332 s** ([Current build](tests/results/echo_after.json)).

| Observation | [Original build](tests/results/echo_before.json) | [Current build](tests/results/echo_after.json) |
| --- | --- | --- |
| Handling the missing reading | Substitutes 180 cm | Sets `distok=0` and pauses seated time |
| Enters standby | Yes | No |
| Brightness command | 53% → 10% | **53% → 53%** |

[Comparison plot](docs/工程插图/05_02_compare.png)　·　[Distance and timing logic](firmware/App/app_posture.c)　·　[Reproduction script](tests/compare_echo.py)

## Quick start

On Windows x64, install Python 3.10+ and [Renode 1.17.1](https://github.com/renode/renode/releases/tag/v1.17.1). Add the folder containing `renode.exe` to `PATH` or set `RENODE_EXE` to its full file path. The included firmware image runs without Keil or a physical board.

```powershell
git clone https://github.com/LINYA515/stm32-liteos-eyecare.git
cd stm32-liteos-eyecare
python simulation\gateway.py
```

1. Open the [local dashboard](http://127.0.0.1:8765/) and wait for live updates. You can also start the gateway with the [Windows launcher](启动虚拟硬件实验平台.bat).
2. Choose **测距无回波 → 恢复** (lose and restore the echo). Watch `distok` change from 1 to 0 and back to 1. This preset runs at 450 lx and normal speed. To match the recording, set ambient light to 80 lx, select US1 and use **切换回波** to interrupt and restore the echo.
3. Choose **自动答辩演示** (automatic demo) to run all eight stages. Export the session telemetry and firmware history from the dashboard. Press `Ctrl+C` in the terminal to stop.

### Operate the board

Choose **斜视** (angled) or **俯视** (top). Drag an empty area to orbit, scroll to zoom, and select a component or label to see its pins and current reading. Reset the view to restore labels. The keys and sliders also work on small screens. **仪表** enlarges both displays and opens automatically if WebGL 2 is unavailable.

| Action | Firmware feedback |
| --- | --- |
| Press KB1 for manual mode and drag RV1 horizontally | The pointer follows the reported potentiometer percentage and D9 shows the dimming response. Press KB1 again for automatic mode and drag R1 to change ambient light. |
| Start the timer with KB2 and turn the page with KB3 | Watch the countdown, OLED page and D1–D8 progress bits. |
| Drag US1 to 21 cm for about five seconds | BZ1 shows the alert frequency. Enable audio to hear it and use KB4 to toggle mute during an alert. |
| Drag U4 to 29.5 °C, then inject a CRC fault | M1 starts, then stops after three consecutive errors. Select the normal temperature preset to restore the probe. |
| Set 80 lx, then select NTC codes 2048, 1350, 1100 and 1350 | The cap reads 100%, 100%, 40% and 40%. Send `GUARD` in the terminal to check `dac=1638` and `can=1`. |

The browser injects simulated inputs. Renode runs the firmware and returns the OLED framebuffer, segment masks and actuator states. The fan reports on/off only. Animation speed and lamp color are illustrative. When telemetry stops, the last readings remain visible and motion and audio stop.

### Extended On-Chip Peripheral Verification (CRC / CAN / IWDG)

![Extended On-Chip Peripheral Verification (CRC / CAN / IWDG)](docs/figures/ui_validation.png)

**验证工作台**　An IWDG reset clears accumulated runtime history. Run the watchdog fault injection only after completing the CSV export and CAN tests.

| Action | Firmware feedback |
| --- | --- |
| **CRC**　回读并核验 → 改写副本单字节 → 回读并核验 | Verify that the device hardware CRC matches the independent browser recalculation and saving is enabled. Modify a single byte in the browser copy while keeping the payload length unchanged. Confirm that verification fails and saving is disabled. Re-export the CSV from the device to confirm that verification passes again. |
| **CAN**　开启主动上报 → 模拟灯板发热 → 恢复正常工况 → 停用主动上报 | Check the 4-byte frames with ID 0x321 received from the CAN controller in the independent virtual receiver to verify the alert bit, brightness cap transition (100 to 40 to 100), base duty cycle, and fan state. |
| **IWDG**　注入单次漏报 | Observe that the watchdog reload counter stops advancing, the IWDG hardware model triggers a timeout reset, the reboot status output reports the watchdog reset register flag, and reload counter updates resume after restart. |

[Browser tests](tests/results/validation.json) · [Diagnostics](simulation/diagnostics/output/summary.json) · [Reproduction](simulation/diagnostics/check_diagnostics.py)

<details>
<summary>Ports, timing and CSV fields</summary>

- The gateway listens on local port `8765`. Ports `3451`, `3452` and `3453` map to USART1, UART4 and USART3 respectively. Stop the previous instance before starting another.
- The `60×` mode accelerates the seated, away and focus timers. The proximity alert still uses kernel ticks. The five-sample median must stay below 30 cm for five seconds. Ten continuous minutes of valid absence reset the seated-time counter.
- When `distok=0`, `dist` and `seat` can retain their last valid values. The history leaves `dist_cm` blank. Bit values 1, 2, 4 and 8 in `alarm_flags` indicate proximity, prolonged sitting, temperature failure and invalid distance.
- In the dashboard CSV, `temp` is in tenths of a degree Celsius. The host records `received_at`. Firmware history holds the last 64 entries, with `temp_c` in °C and `tick` in firmware milliseconds. Row numbers do not align across exports.

</details>

## Hardware

![Hardware architecture showing sensor inputs, STM32 timers, displays, actuators and serial interfaces](docs/media/hardware-en.svg)

[Six application tasks](firmware/App/main.c) handle lighting, temperature, ranging, focus timing, the display and communications. For ranging, PC0 sends a trigger pulse and TIM8 captures echo edges on PC6. The ranging task checks validity and elapsed time before raising an alert.

<p>
  <a href="docs/工程插图/03_04_placement.png"><img width="48%" alt="Proposed positions of the ultrasonic module, display, buttons and fan" src="docs/工程插图/03_04_placement.png"></a>
  <a href="docs/工程插图/04_01_oled.png"><img width="50%" alt="Four decoded OLED frames showing the home screen, a proximity alert, a focus session and kernel status" src="docs/工程插图/04_01_oled.png"></a>
</p>

*Left, proposed component layout. Right, frames decoded from OLED memory. Open [StudyBoard.html](hardware/layout/StudyBoard.html) locally after downloading the repository to rotate and zoom the model.*

| Design files | What to check |
| --- | --- |
| [MCU close-up](docs/工程插图/layout_chip.png) · [LQFP144 pinout](docs/工程插图/03_02_pinout.png) · [Pin list](hardware/STM32F103ZCT6_pins.csv) | Pin assignments and peripheral functions in [board_pins.h](firmware/Config/board_pins.h) |
| [Sensor circuits](docs/工程插图/03_05_circuits.png) · [Coordinates](hardware/layout/placements.json) · [Calibration worksheet](docs/实板接线与标定记录.md) | Echo level shifting, sensor orientation and mechanical clearance |

**Validation scope**　The proposed 192 mm × 120 mm layout has no PCB routing. Results come from software-in-the-loop and digital pin simulations. The sensor reports the distance to a reflecting surface. PWM percentages are control commands. Board assembly, illuminance calibration and long-term measurements remain open.

## Project defense

[![EyeCare on the dark 3D simulator. Download the visual walkthrough](docs/media/defense.png)](https://github.com/LINYA515/stm32-liteos-eyecare/raw/refs/heads/main/交付物/可视化答辩/智能护眼学习桌面伴侣_可视化答辩_9分43秒.mp4)

**[Download video · 09:43 · 1080p · MP4](https://github.com/LINYA515/stm32-liteos-eyecare/raw/refs/heads/main/交付物/可视化答辩/智能护眼学习桌面伴侣_可视化答辩_9分43秒.mp4)**　·　[English subtitles](交付物/可视化答辩/EyeCare.en.srt)　·　[Chinese subtitles](交付物/可视化答辩/答辩字幕.srt)　·　[Chinese transcript](交付物/可视化答辩/答辩讲稿_按时间分段.md)

At **06:26**, pressing KB4 silences the buzzer while the distance stays at 21 cm and the alert flag stays set. The next chapter compares a missing echo with a valid 155 cm return.

| Time | Chapter | Action and feedback |
| --- | --- | --- |
| 00:00 | Board overview | Locate the keys, displays and sensors in both views |
| 00:31 | Lighting | Press KB1 and turn RV1. Duty follows 50% → 80% → 34% |
| 01:27 | Focus timer | Pause, resume and turn the OLED pages. Follow one full work and break cycle |
| 02:48 | Fan control | Approach 27.5 °C from both sides. Inject a sensor error while the fan runs, then recover |
| 03:33 | NTC limit | Return to 1350 from each side and compare 70% with 40% duty |
| 04:19 | DAC readback | Check codes 1638 and 2867 at 40% and 70% duty |
| 04:48 | CAN loopback | Compare the four bytes of frame `0x321` and check `can=1` |
| 05:20 | Distance and alerts | Compare a short lean with sustained 30 cm and 29 cm. Check the red limit and mute |
| 06:36 | Seated time | Lose the echo, trigger and mute the seated alert, then leave for 3 and 10 minutes. Export history |
| 07:53 | CRC | Export the nine-column CSV to pass hardware CRC, modify one byte to block saving, and re-export to recover |
| 08:09 | CAN | Enable CAN alerts, switch NTC between 1100 and 2048, verify 0x321 brightness cap transitions, and disable reporting |
| 08:31 | IWDG | Stop one task heartbeat to observe reload halt, IWDG timeout reset flag on reboot, and resumed counting |
| 08:53 | Cross-checks | Review DAC codes, RTC rollover and fallback, ADC with circular DMA and the 560 lx readback |

The video has 13 chapters, synthesized Mandarin narration and Chinese captions. The recording enlarges the framebuffer, segment data and telemetry. The 60× setting accelerates long timers only. The [seven recorded queries](docs/答辩演讲稿与演示脚本.md) are separate from the [six browser steps](tests/results/ntc_web.json) and [ten firmware checks](tests/results/guard.json). The DAC value comes from a register. PA4 voltage and external bus operation still need bench tests.

## Tests and reproduction

| Method | Recorded result | Evidence |
| --- | --- | --- |
| Keil MDK5 build | 0 errors, 0 warnings | [Build log](firmware/MDK-ARM/build.log) · [Memory map](firmware/MDK-ARM/Listings/EyeCare_LiteOSM.map) |
| UART4 injection | 14 tests passed across 3,969 telemetry frames | [Summary](tests/results/sil_verification_summary.json) · [Trace](tests/results/telemetry_trace.json) |
| Lamp protection | 10 serial checks and 6 browser steps covering NTC limits, DAC codes and CAN loopback | [Diagnostics](tests/results/guard.json) · [Browser](tests/results/ntc_web.json) |
| Independent pin model | 10 checks passed. 69 triggers produced 63 echo pairs and 6 intentional timeouts | [Model](simulation/model/README.md) · [Results](simulation/model/output/summary.json) · [Echo log](simulation/model/output/echo.csv) |
| Browser tests | 4 scenarios and 8 automatic demo stages | [Scenarios](tests/results/web_verification.json) · [Automatic demo](tests/results/demo_verification.json) |
| Clock and buses | Three RTC cases and ten bus checks passed | [Reproduction](simulation/peripherals/README.md) · [RTC](simulation/peripherals/output/rtc.json) · [Buses](simulation/peripherals/output/bus.json) |

**Course self-assessment**　For the on-chip peripheral utilization score, the 12 explicitly listed categories—GPIO, Timer (Basic), Timer (PWM), Timer (Capture), External Interrupt, UART, SPI, IIC, RTC, DMA, ADC, and DAC—account for 12 points with identical peripheral types counted once. Under the rubric's "etc." provision, CRC (Cyclic Redundancy Check calculation unit), IWDG (Independent Watchdog), and CAN Controller are submitted for instructor verification at 1 point each. Combined with 5 non-cumulative points for HarmonyOS / OpenHarmony LiteOS-M (Huawei base), the design self-assessment is **20/20**. BKP and PVD are excluded from scoring. The design covers four A, five B and two C resources for **20/20**, pending physical checks. Three separate B resources carry two points each. The photoresistor on PA2 sets fill light, the [DS18B20 temperature sensor](firmware/BSP/bsp_ds18b20.c) on PG11 controls the fan, and the NTC thermistor on PC1 limits lamp output.

<details>
<summary>Original course terms · 评分细则原项</summary>

| 评分项目 | 名称 | 自评 |
| --- | --- | ---: |
| 芯片片上外设利用分 | GPIO、定时器（基本）、定时器（PWM）、定时器（捕捉）、外部中断、UART、SPI、IIC、RTC、DMA、ADC、DAC | 12 |
| 3 项申报外设仿真核验 | CRC 循环冗余校验计算单元、IWDG 独立看门狗、CAN 控制器 | 3 |
| 操作系统 | 鸿蒙操作系统（华为基座） | 5 |
| 芯片片上外设利用分 | 合计 | 20/20 |
| A 类资源 | 发光二极管、独立按键、蜂鸣器、风扇 | 4 |
| B 类资源 | 传感器（温度、热敏、光敏）、数码管、全彩LED | 10 |
| C 类资源 | 超声波测距、OLED | 6 |
| 嵌入式实验板资源利用分 | 合计 | 20/20 |

</details>

<details>
<summary>Build the firmware, rerun tests and regenerate the report</summary>

Open [EyeCare_LiteOSM.uvprojx](firmware/MDK-ARM/EyeCare_LiteOSM.uvprojx) in Keil MDK5 with Arm Compiler 6.16 and Keil.STM32F1xx_DFP 2.4.1. The [CubeMX 6.3.0 project](hardware/EyeCare_ZC/EyeCare_ZC.ioc) documents the pins and clocks. The [configuration log](hardware/核验记录.md) covers DMA import warnings, the separate HAL check and a path error during automatic MDK generation. Generate code in a separate directory.

Stop the gateway and work in a copy of the repository. These commands overwrite existing records. The first drives the button and ultrasonic pins directly without sending `SIM` commands. Install Matplotlib for the regression suite. See the [host-side C tests](firmware/tests/README.md) for additional checks.

```powershell
python simulation\model\check_model.py
python simulation\peripherals\check_rtc.py
python simulation\peripherals\check_bus.py
python simulation\diagnostics\check_diagnostics.py
python tests\verify_all.py
python tests\check_guard.py
python tests\compare_echo.py before tests\baseline\original.axf
python tests\compare_echo.py after firmware\MDK-ARM\Objects\EyeCare_LiteOSM.axf
```

For the browser tests, install Node.js, Playwright and Microsoft Edge. Restart the gateway, then run `node tests/check_scenarios.cjs` and `node tests/check_demo.cjs` in a second terminal.

Run `node tests/check_ntc.cjs` to check the NTC presets. Restart the gateway and run `node tests/check_board.cjs` to test the four keys, sensor drags, fault responses, telemetry loss and fallback without WebGL. Restart the gateway and run `node tests/check_validation.cjs`. Restart the gateway afterwards to clear the test state.

To rebuild the figures and report, install NumPy, Pillow, Matplotlib, python-docx, SimSun and Times New Roman. PDF export requires Microsoft Word. Recheck numerical statements against the figures after refreshing the data.

```powershell
python tests\report\plates.py
python tests\report\placement.py
node tests\report\placement.cjs
Copy-Item -LiteralPath docs\figures\ui_noecho.png -Destination docs\工程插图\05_06_web.png
python tests\build_course_report.py
.\tests\export_pdf.ps1
```

Edit [geometry.js](tests/layout/geometry.js) to change placement. Check the pick boxes and callouts in [live-board.js](tests/layout/live-board.js). Run `npm install`, `node bundle.cjs` and `node bundle.cjs --live` inside `tests/layout` to build the standalone viewer and dashboard, then `node tests/layout/capture.cjs` at the repository root. Check the [leader lines](tests/report/placement.py) after moving parts. The `x` and `z` coordinates correspond to X and Y in the top view, in millimeters.

</details>

<details>
<summary>Firmware provenance and raw data</summary>

- Local paths were redacted from debug information and compiler comments in both AXF images. Each retains its original entry point and loadable segment. The [hash manifest](tests/results/image_provenance.json) maps the original SHA-256 values in the report to the published images.
- The recorded `rtcsrc=0` indicates the fallback timebase. With `cfg=0`, EEPROM persistence remains unverified.
- The [dashboard session](tests/results/web_session.csv) and [firmware history](tests/results/exported_history.csv) come from separate runs. See the [change log](docs/defect_log.md) for details.

</details>

[Editable report](交付物/智能嵌入式系统实践S_综合设计报告_智能护眼学习桌面伴侣.docx)　·　[Project plan · PDF](交付物/综合性实验设计规划表_智能护眼学习桌面伴侣.pdf)　·　[Project plan · Word](交付物/综合性实验设计规划表_智能护眼学习桌面伴侣.docx)

Original work is licensed under [Apache-2.0](LICENSE). See [third-party notices](THIRD_PARTY_NOTICES.md) for kernel, CMSIS, C library and Three.js licenses.
