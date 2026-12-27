<p align="center">
  <a href="README.md">简体中文</a> / <strong>English</strong> &nbsp; · &nbsp; <a href="#simulation">Demo</a> · <a href="#quick-start">Run</a> · <a href="#hardware">Board</a> · <a href="#project-defense">Video</a>
</p>

![EyeCare Study Desk Companion, proposed STM32F103ZCT6 assembly](docs/media/eyecare-en.png)

**EyeCare** is a study desk prototype built around an STM32F103ZCT6 running OpenHarmony LiteOS-M. It adjusts the light, tracks focus sessions and time away from the desk, warns when a reader gets too close to the sensor, and controls a fan.

A hand turning a page can briefly block the ultrasonic sensor. When the echo disappears, the firmware marks the distance as unknown and pauses the seated-time counter. It caps brightness at 10% only after **three continuous minutes** of valid readings **above 120 cm**.

[Report (ZH)](交付物/智能嵌入式系统实践S_综合设计报告_智能护眼学习桌面伴侣.pdf) · [3D model](hardware/layout/StudyBoard.glb) · [Keil](firmware/MDK-ARM/EyeCare_LiteOSM.uvprojx) · [CubeMX](hardware/EyeCare_ZC/EyeCare_ZC.ioc) · [ZIP](https://github.com/LINYA515/stm32-liteos-eyecare/archive/refs/heads/main.zip)

## Simulation

![Renode recording showing a missing echo, recovery, a proximity alert at 21 cm, and a return to 55 cm](docs/media/renode-demo.gif)

*18 seconds of the published ARM firmware running in Renode. The left pane shows firmware output. The right pane controls the simulated inputs.*

Watch the distance on the OLED. With ambient light set to **80 lx**, the echo disappears at 55 cm and the brightness command holds at 70%. Once the echo returns, the target moves to 21 cm. The alert appears after about five seconds and clears when the target returns to 55 cm.

### Two builds under the same signal loss

A separate experiment ran both builds at **180 lx** with long timers accelerated **60×**. The sensor returned no echo for **5.33 seconds** in each run.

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

The browser injects simulated inputs. Renode runs the firmware and returns the OLED framebuffer, segment masks and actuator states. The fan reports on/off only. Animation speed and lamp color are illustrative. When telemetry stops, the last readings remain visible and motion and audio stop.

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

[![EyeCare on the dark 3D simulator. Download the nine-minute presentation](docs/media/defense.png)](https://github.com/LINYA515/stm32-liteos-eyecare/raw/refs/heads/main/交付物/9分钟答辩/智能护眼学习桌面伴侣_工程定稿版_9分钟答辩.mp4)

**[Download video · 09:00 · 1080p · MP4](https://github.com/LINYA515/stm32-liteos-eyecare/raw/refs/heads/main/交付物/9分钟答辩/智能护眼学习桌面伴侣_工程定稿版_9分钟答辩.mp4)**　·　[English subtitles](交付物/9分钟答辩/EyeCare.en.srt)　·　[Chinese subtitles](交付物/9分钟答辩/答辩字幕.srt)　·　[Chinese transcript](交付物/9分钟答辩/答辩讲稿_按时间分段.md)

At **03:16**, five seconds at close range trigger the buzzer. The display reads 21 cm. Pressing KB4 at **03:26** silences the buzzer while the distance warning stays on.

At **05:15**, the fan test asks a question that a single reading can’t answer. At 27.5 °C, should the fan be running? Watch what happens when the probe reaches that temperature first from above, then from below.

This recording follows a live Renode session on the dark 3D dashboard. The firmware drives both displays, the LEDs and the fan state. The demonstration switches to 60× for the long timers. The video includes 11 chapters, synthesized Mandarin narration, Chinese captions and the dashboard’s proximity alert. Load `EyeCare.en.srt` for English subtitles.

| Time | Demonstration | Time | Demonstration |
| --- | --- | --- | --- |
| 00:00 | Block the ultrasonic sensor and rotate the board | 05:15 | Compare fan states at 27.5 °C |
| 00:40 | Change ambient light with R1 | 06:03 | Inject a CRC error and disconnect U4 |
| 01:16 | Turn RV1 and compare RGB duty cycles | 06:33 | Run a focus session and a break at 60× |
| 02:01 | Pause the clock and page through the OLED | 07:35 | Inspect tasks, send `PAGE 3` and export CSV |
| 02:50 | Trigger and mute the proximity alert | 08:35 | Recheck the blocked sensor with an active sitting alert |
| 03:46 | Compare missing echoes with a vacant seat | | |

## Tests and reproduction

| Method | Recorded result | Evidence |
| --- | --- | --- |
| Keil MDK5 build | 0 errors, 0 warnings | [Build log](firmware/MDK-ARM/build.log) · [Memory map](firmware/MDK-ARM/Listings/EyeCare_LiteOSM.map) |
| UART4 injection | 14 tests passed across 3,954 telemetry frames | [Summary](tests/results/sil_verification_summary.json) · [Trace](tests/results/telemetry_trace.json) |
| Independent pin model | 10 checks passed. 69 triggers produced 63 echo pairs and 6 intentional timeouts | [Model](simulation/model/README.md) · [Results](simulation/model/output/summary.json) · [Echo log](simulation/model/output/echo.csv) |
| Browser tests | 4 scenarios and 8 automatic demo stages | [Scenarios](tests/results/web_verification.json) · [Automatic demo](tests/results/demo_verification.json) |

<details>
<summary>Build the firmware, rerun tests and regenerate the report</summary>

Open [EyeCare_LiteOSM.uvprojx](firmware/MDK-ARM/EyeCare_LiteOSM.uvprojx) in Keil MDK5 with Arm Compiler 6.16 and Keil.STM32F1xx_DFP 2.4.1. The [CubeMX 6.3.0 project](hardware/EyeCare_ZC/EyeCare_ZC.ioc) documents the pins and clocks. The [configuration log](hardware/核验记录.md) covers DMA import warnings, the separate HAL check and a path error during automatic MDK generation. Generate code in a separate directory.

Stop the gateway and work in a copy of the repository. These commands overwrite existing records. The first drives the button and ultrasonic pins directly without sending `SIM` commands. Install Matplotlib for the regression suite. See the [host-side C tests](firmware/tests/README.md) for additional checks.

```powershell
python simulation\model\check_model.py
python tests\verify_all.py
python tests\compare_echo.py before tests\baseline\original.axf
python tests\compare_echo.py after firmware\MDK-ARM\Objects\EyeCare_LiteOSM.axf
```

For the browser tests, install Node.js, Playwright and Microsoft Edge. Restart the gateway, then run `node tests/check_scenarios.cjs` and `node tests/check_demo.cjs` in a second terminal.

Run `node tests/check_board.cjs` against a fresh gateway to test the four keys, sensor drags, fault responses, telemetry loss and fallback without WebGL. Restart the gateway afterwards to clear the test state.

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
- Rerunning the pin test with the public build produced byte-identical echo, interrupt, register and serial logs. Other results come from the original runs. The recorded `rtcsrc=0` indicates the fallback timebase. With `cfg=0`, EEPROM persistence remains unverified.
- The [dashboard session](tests/results/web_session.csv) and [firmware history](tests/results/exported_history.csv) come from separate runs. See the [change log](docs/defect_log.md) for details.

</details>

[Editable report](交付物/智能嵌入式系统实践S_综合设计报告_智能护眼学习桌面伴侣.docx)　·　[Project plan · PDF](交付物/综合性实验设计规划表_智能护眼学习桌面伴侣.pdf)　·　[Project plan · Word](交付物/综合性实验设计规划表_智能护眼学习桌面伴侣.docx)

Original work is licensed under [Apache-2.0](LICENSE). See [third-party notices](THIRD_PARTY_NOTICES.md) for kernel, CMSIS, C library and Three.js licenses.
