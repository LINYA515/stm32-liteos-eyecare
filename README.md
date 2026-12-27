<p align="center">
  <strong>简体中文</strong> / <a href="README.en.md">English</a> &nbsp; · &nbsp; <a href="#仿真演示">仿真</a> · <a href="#快速运行">运行</a> · <a href="#硬件架构">硬件</a> · <a href="#答辩视频">答辩</a>
</p>

![EyeCare 智能护眼学习桌面伴侣，STM32F103ZCT6 三维装配设计](docs/media/eyecare-zh.png)

**EyeCare** 是一台基于 STM32F103ZCT6 和 OpenHarmony LiteOS-M 的桌面学习辅助原型。它根据环境光调节补光，记录专注和离座时间，提醒使用者与探头保持距离，并根据室温控制风扇。另一路热敏电阻监测灯板，过热时限制各颜色通道的占空比。

翻书时，如果手挡住了超声波探头，固件会将距离标成未知，暂停在位计时。只有连续 **3 分钟** 测到超过 **120 cm** 的有效距离，才把亮度上限降到 10%。

[报告 PDF](交付物/智能嵌入式系统实践S_综合设计报告_智能护眼学习桌面伴侣.pdf) · [三维模型](hardware/layout/StudyBoard.glb) · [Keil](firmware/MDK-ARM/EyeCare_LiteOSM.uvprojx) · [CubeMX](hardware/EyeCare_ZC/EyeCare_ZC.ioc) · [下载 ZIP](https://github.com/LINYA515/stm32-liteos-eyecare/archive/refs/heads/main.zip)

## 仿真演示

![Renode 实录。回波丢失后灯光保持稳定，目标靠近至 21 cm 后触发告警，恢复到 55 cm 后解除](docs/media/renode-demo.gif)

*18 秒实录，使用 ARM 固件。左侧显示固件输出，右侧设置模拟输入。*

留意左侧 OLED 的距离读数。环境光设为 **80 lx** 时，测距从 55 cm 变为无回波，亮度指令保持在 70%。恢复测距后，将目标移到 21 cm，持续约 5 秒触发提醒。回到 55 cm 后提醒解除。

### 同一次遮挡，两版固件的反应

另一次对照试验将环境光设为 **180 lx**，长计时设为 **60 倍**。两版固件各注入一次无回波，按失效与恢复的节拍差计算。

| 观察项 | [原版固件](tests/results/echo_before.json) | [当前固件](tests/results/echo_after.json) |
| --- | --- | --- |
| 失效与恢复的节拍差 | **5.382 秒** | **5.332 秒** |
| 测距失效时 | 用 180 cm 代替失效读数 | 置 `distok=0`，暂停在位累计 |
| 是否进入待机 | 是 | 否 |
| 亮度指令 | 53% → 10% | **53% → 53%** |

[查看对照曲线](docs/工程插图/05_02_compare.png)　·　[测距与计时逻辑](firmware/App/app_posture.c)　·　[复现实验脚本](tests/compare_echo.py)

## 快速运行

在 Windows x64 上安装 Python 3.10 或更高版本和 [Renode 1.17.1](https://github.com/renode/renode/releases/tag/v1.17.1)。将 `renode.exe` 所在目录加入 `PATH`，或将环境变量 `RENODE_EXE` 指向该文件。仓库已附编译好的固件，运行网页演示无需安装 Keil，也无需连接开发板。

```powershell
git clone https://github.com/LINYA515/stm32-liteos-eyecare.git
cd stm32-liteos-eyecare
python simulation\gateway.py
```

1. 打开 [本地控制台](http://127.0.0.1:8765/)，等页面开始更新。也可直接双击 [启动脚本](启动虚拟硬件实验平台.bat)。
2. 点击 **测距无回波 → 恢复**，观察 `distok` 从 1 变为 0，再回到 1。该预设使用 450 lx、正常计时。要重现上方动图，设为 80 lx 后选中 US1，按“切换回波”模拟遮挡和恢复。
3. 点击 **自动答辩演示** 连续运行八个阶段。页面可导出本次遥测和固件历史。结束后在终端按 `Ctrl+C`。

### 直接操作实验板

在 **斜视** 和 **俯视** 中，拖动空白处旋转，滚轮缩放。点击器件或位号查看引脚和回传值，复位视角可恢复标注。小屏上可用下方四键和传感器滑块。选择 **仪表** 放大 OLED 与数码管。浏览器没有 WebGL 2 时，页面自动切到仪表。

| 操作 | 可以观察到的反馈 |
| --- | --- |
| 按 KB1 切到手动，左右拖动 RV1 | 旋钮指针随电位器回读值变化，D9 显示调光结果。再按 KB1 回到自动模式，拖动 R1 改变环境光照。 |
| 按 KB2 开始计时，按 KB3 翻页 | 数码管显示倒计时，OLED 切换页面，D1–D8 显示固件输出的进度灯位。 |
| 拖动 US1 至 21 cm，持续约 5 秒 | 过近提醒触发时可看到 BZ1 频率，开启音效可以试听。告警期间按 KB4 可切换静音。 |
| 拖动 U4 至 29.5 °C，随后注入 CRC 故障 | M1 启动，连续三次错误后停转。选择正常温度可恢复探头。 |
| 选暗光 80 lx，热敏依次点 2048、1350、1100、1350 | 上限依次为 100%、100%、40%、40%。在串口终端发送 `GUARD`，确认 `dac=1638`、`can=1`。 |

网页发送的是模拟输入，显示结果取自 Renode 运行的固件。OLED 读取显存，数码管按段码点亮。风扇仅回传开关，动画转速与灯光颜色仅作示意。遥测中断时保留最后一帧，停止转动和音效。

### 片上扩展外设功能验证（CRC / CAN / IWDG）

![片上扩展外设功能验证（CRC / CAN / IWDG）](docs/figures/ui_validation.png)

**验证工作台**　请先关闭自动演示模式，再执行手动故障注入与闭环核验。IWDG 触发系统复位后会清空运行期积累的历史记录，看门狗故障注入须置于最后执行。

| 操作 | [网页联调](tests/results/validation.json) |
| --- | --- |
| **CRC**　回读并核验 → 改写副本单字节 → 回读并核验 | 设备硬件 CRC 与网页复算值一致且可保存。仅修改网页副本 1 个字节且保持长度不变，提示校验失败并禁止保存。重新读取导出后，页面恢复校验通过与可保存状态。 |
| **CAN**　开启主动上报 → 模拟灯板发热 → 恢复正常工况 → 停用主动上报 | 由独立虚拟接收端解析 0x321 四字节帧，核对告警位、亮度上限 100→40→100、基础占空比与风扇状态。 |
| **IWDG**　注入单次漏报 | 停止喂狗后经 6402 毫秒触发超时复位，系统重启后恢复正常喂狗。 |

[CAN / IWDG · Renode 仿真原始记录](simulation/diagnostics/output/summary.json) · [复现方法](simulation/diagnostics/check_diagnostics.py)

<details>
<summary>端口、计时和 CSV 字段</summary>

- 网关使用本机端口 `8765`。`3451`、`3452`、`3453` 分别映射 USART1、UART4 和 USART3。启动下一轮仿真前先退出上一轮。
- `60×` 加速在位、离座和专注计时。近距提醒始终依据内核节拍，五点中值低于 30 cm 持续 5 秒才触发。有效离座连续 10 分钟后清零久坐记录。
- `distok=0` 时，`dist` 和 `seat` 可能保留上次有效值。固件历史中的 `dist_cm` 留空。`alarm_flags` 的位值 1、2、4、8 分别对应近距、久坐、温度故障和测距失效。
- 网页 CSV 的 `temp` 以 0.1 °C 为单位，`received_at` 是主机接收时间。固件历史保留最近 64 条，`temp_c` 以 °C 为单位，`tick` 记录固件毫秒数。两种 CSV 不能按行号直接对齐。

</details>

## 硬件架构

![STM32F103ZCT6 的传感输入、定时器、显示与执行器、三路串口及 LiteOS-M 任务](docs/media/hardware-zh.svg)

[六个应用任务](firmware/App/main.c)分别负责调光、温控、测距、专注计时、界面和通信。以测距为例，PC0 发出触发脉冲，PC6 通过 TIM8 捕获回波边沿，测距任务再根据有效标志和连续时间决定是否提醒。

<p>
  <a href="docs/工程插图/03_04_placement.png"><img width="48%" alt="器件布局顶视图，标注探头、显示屏、按键和风扇位置" src="docs/工程插图/03_04_placement.png"></a>
  <a href="docs/工程插图/04_01_oled.png"><img width="50%" alt="从 OLED 显存解码的首页、近距提示、专注计时和内核状态" src="docs/工程插图/04_01_oled.png"></a>
</p>

*左图为建议布局，右图来自固件 OLED 显存。下载仓库后，用浏览器打开 [StudyBoard.html](hardware/layout/StudyBoard.html) 可离线旋转和缩放模型。*

| 设计资料 | 用途 |
| --- | --- |
| [芯片近景](docs/工程插图/layout_chip.png) · [LQFP144 封装图](docs/工程插图/03_02_pinout.png) · [引脚清单](hardware/STM32F103ZCT6_pins.csv) | 对照 [board_pins.h](firmware/Config/board_pins.h) 核实管脚与外设复用 |
| [传感器接口图](docs/工程插图/03_05_circuits.png) · [器件坐标](hardware/layout/placements.json) · [标定记录表](docs/实板接线与标定记录.md) | 核对 Echo 电平转换、模块朝向和安装空间 |

**验证范围**　192 mm × 120 mm 为建议板框，模型未走线。当前结果来自软件在环和数字引脚仿真。探头测量的是到反射面的距离，PWM 百分比表示控制指令。实板安装、照度标定和长期测量仍待完成。

## 答辩视频

[![智能护眼学习桌面伴侣的暗色三维仿真答辩，点击下载可视化答辩 MP4](docs/media/defense.png)](https://github.com/LINYA515/stm32-liteos-eyecare/raw/refs/heads/main/交付物/可视化答辩/智能护眼学习桌面伴侣_可视化答辩_9分43秒.mp4)

**[下载完整视频 · 09:43 · 1080p · MP4](https://github.com/LINYA515/stm32-liteos-eyecare/raw/refs/heads/main/交付物/可视化答辩/智能护眼学习桌面伴侣_可视化答辩_9分43秒.mp4)**　·　[中文字幕](交付物/可视化答辩/答辩字幕.srt)　·　[English subtitles](交付物/可视化答辩/EyeCare.en.srt)　·　[分段讲稿](交付物/可视化答辩/答辩讲稿_按时间分段.md)

在 **06:26**，距离保持在 21 cm，按 KB4 后蜂鸣器停止，过近标志仍为 1。进入离座演示后，先让探头失去回波，再提供有效的 155 cm 远距信号。两种情况下，灯光和在座累计有不同的变化。

| 时间 | 章节 | 操作与反馈 |
| --- | --- | --- |
| 00:00 | 系统与场景 | 切换俯视和斜视，定位按键、显示器与传感器 |
| 00:31 | 自动与手动调光 | KB1 切换模式，拖动 RV1，观察 50% → 80% → 34% |
| 01:27 | 专注计时 | KB2 暂停、续计，KB3 翻页。演示完整的专注与休息周期 |
| 02:48 | 温控 | 从两个方向回到 27.5 ℃，风扇转动时注入校验错误，再恢复 |
| 03:33 | 热敏限亮 | 原码两次回到 1350，占空比分别为 70% 和 40% |
| 04:19 | DAC 监测 | 分别在 40% 和 70% 时读取 1638、2867 |
| 04:48 | CAN 回环 | 比较 `0x321` 的四字节载荷和 `can=1` |
| 05:20 | 距离与保护 | 比较短时俯身、30 cm 和 29 cm。观察红光限幅及静音 |
| 06:36 | 久坐与离座 | 无回波时冻结累计，久坐触发提醒，离座 3 分钟待机、10 分钟清零，导出历史 |
| 07:53 | 历史 CRC 校验 | 读取九列 CSV 核对硬件 CRC，改 1 字节校验失败禁存，重导恢复通过 |
| 08:09 | CAN 工位接收 | 切换灯板发热与正常工况，观测 CAN 独立接收节点收帧及限亮响应 |
| 08:31 | IWDG 失联复位 | 停报单任务心跳，观测刷新停滞、看门狗超时复位标志与重启恢复 |
| 08:53 | 独立复核 | 三档 DAC、RTC 跨午夜和停钟回退、ADC 与 DMA 循环搬运、560 lx 参数读回 |

视频含 13 个章节、普通话合成旁白与中文字幕。录制界面将固件显存、段码和遥测放大显示。专注、久坐与离座演示对长计时使用 60 倍速，近距提醒按原时基运行。片中 [7 次串口回读](docs/答辩演讲稿与演示脚本.md) 与独立的 [6 步网页测试](tests/results/ntc_web.json)、[10 步固件试验](tests/results/guard.json) 分别记录。DAC 为寄存器读数。PA4 电压和外部总线仍待实测。

## 测试与复现

| 验证方式 | 已记录的结果 | 证据 |
| --- | --- | --- |
| Keil MDK5 构建 | 0 错误、0 警告 | [构建日志](firmware/MDK-ARM/build.log) · [内存映射](firmware/MDK-ARM/Listings/EyeCare_LiteOSM.map) |
| UART4 注入 | 14 项通过，共 3,969 帧遥测 | [回归摘要](tests/results/sil_verification_summary.json) · [时序数据](tests/results/telemetry_trace.json) |
| 灯板保护与诊断 | 10 组串口测试和 6 步网页操作，核对热敏限亮、DAC 码及 CAN 回环 | [串口诊断](tests/results/guard.json) · [网页记录](tests/results/ntc_web.json) |
| 独立引脚模型 | 10 项通过，69 次触发中捕获 63 对边沿，另有 6 次预设无回波 | [模型说明](simulation/model/README.md) · [结果](simulation/model/output/summary.json) · [回波](simulation/model/output/echo.csv) |
| 网页联调 | 4 个单场景、8 个自动演示阶段 | [场景记录](tests/results/web_verification.json) · [自动演示](tests/results/demo_verification.json) |
| 时钟与总线 | RTC 三组试验和总线十项检查通过 | [复现方法](simulation/peripherals/README.md) · [时钟](simulation/peripherals/output/rtc.json) · [总线](simulation/peripherals/output/bus.json) |

**芯片片上外设利用分**　主控 STM32F103ZCT6 运行 OpenHarmony LiteOS-M，按鸿蒙操作系统（华为基座）计 5 分。GPIO、定时器（基本）、定时器（PWM）、定时器（捕捉）、外部中断、UART、SPI、IIC、RTC、DMA、ADC、DAC 共 12 类每类 1 分（同类不拆）。依“等”申报 CRC 循环冗余校验计算单元、IWDG 独立看门狗、CAN 控制器各 1 分，由教师核定，认可后自评 **20/20**。

**嵌入式实验板资源利用分　20/20**

| 类别 | 评分细则原项 | 自评 |
| --- | --- | ---: |
| A 类资源 | 发光二极管、独立按键、蜂鸣器、风扇 | 4 × 1 = 4 |
| B 类资源 | 传感器（温度、热敏、光敏）、数码管、全彩LED | 5 × 2 = 10 |
| C 类资源 | 超声波测距、OLED | 2 × 3 = 6 |

三种传感器对应三路独立输入。PG11 的 [DS18B20](firmware/BSP/bsp_ds18b20.c)控制风扇，PC1 的 NTC 负责灯板限亮，PA2 的光敏电阻调节补光。实物装配和信号仍需上板核对。

<details>
<summary>编译固件、复跑测试和更新报告</summary>

用 Keil MDK5、Arm Compiler 6.16 和 Keil.STM32F1xx_DFP 2.4.1 打开 [EyeCare_LiteOSM.uvprojx](firmware/MDK-ARM/EyeCare_LiteOSM.uvprojx)。[CubeMX 6.3.0 配置](hardware/EyeCare_ZC/EyeCare_ZC.ioc)用于核查时钟和引脚。DMA 导入提示、独立 HAL 复核及自动生成 MDK 时的路径问题记录在 [CubeMX 核验记录](hardware/核验记录.md)。生成代码时请使用独立目录。

退出网关后在仓库副本中执行，命令会更新同名记录。第一条命令直接驱动按键和超声波端口，全程不发送 `SIM` 指令。运行回归套件需安装 Matplotlib。主机 C 测试见 [固件回归说明](firmware/tests/README.md)。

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

要复测网页，先安装 Node.js、Playwright 和 Microsoft Edge，重新运行网关，在另一终端依次运行 `node tests/check_scenarios.cjs` 与 `node tests/check_demo.cjs`。

用新启动的网关运行 `node tests/check_ntc.cjs` 检查热敏预设。重启网关后运行 `node tests/check_board.cjs`，可复测模型按键、四路拖动、故障反馈、断流和无 WebGL 运行。重启网关后运行 `node tests/check_validation.cjs`。测试会改变仿真状态，之后请重启网关。

重新绘图和生成报告需要 NumPy、Pillow、Matplotlib、python-docx、宋体和 Times New Roman。PDF 导出依赖 Microsoft Word。更新数据后要复核报告正文的数值与图表。

```powershell
python tests\report\plates.py
python tests\report\placement.py
node tests\report\placement.cjs
Copy-Item -LiteralPath docs\figures\ui_noecho.png -Destination docs\工程插图\05_06_web.png
python tests\build_course_report.py
.\tests\export_pdf.ps1
```

调整器件布局时，编辑 [geometry.js](tests/layout/geometry.js)，核对 [三维交互](tests/layout/live-board.js) 中的拾取范围和标注位置。在 `tests/layout` 内运行 `npm install`、`node bundle.cjs` 和 `node bundle.cjs --live`，分别准备依赖、生成离线装配图和网页脚本。回到根目录运行 `node tests/layout/capture.cjs`，再复核 [顶视图引线](tests/report/placement.py)。坐标文件中的 `x`、`z` 对应顶视图的 X、Y，单位为毫米。

</details>

<details>
<summary>固件版本与原始数据</summary>

- 两份 AXF 的调试信息和编译注释已去除本机路径。入口与加载段各自保持不变。对照[摘要清单](tests/results/image_provenance.json)可从报告中的原件 SHA-256 找到公开文件。
- 本轮 `rtcsrc=0` 使用回退时基，`cfg=0` 未验证 EEPROM 掉电恢复。
- [网页会话](tests/results/web_session.csv)和[固件历史](tests/results/exported_history.csv)来自两次独立运行。更多改动见[问题修正记录](docs/defect_log.md)。

</details>

[可编辑报告](交付物/智能嵌入式系统实践S_综合设计报告_智能护眼学习桌面伴侣.docx)　·　[规划表 PDF](交付物/综合性实验设计规划表_智能护眼学习桌面伴侣.pdf)　·　[规划表 Word](交付物/综合性实验设计规划表_智能护眼学习桌面伴侣.docx)

原创部分采用 [Apache-2.0](LICENSE) 许可。内核、CMSIS、安全 C 库和 Three.js 的来源与许可见[第三方声明](THIRD_PARTY_NOTICES.md)。
