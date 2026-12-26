# 智能护眼学习桌面伴侣 · STM32F103ZCT6 与 OpenHarmony LiteOS-M

面向固定书桌的学习辅助原型。六个任务负责调光、测温、测距、专注计时、显示和通信。演示中，Renode 执行与 Keil 工程相同的 ARM 固件，网页负责注入输入、显示返回状态和导出数据。现阶段已完成软件在环验证（SIL），实板安装、光学标定和长期测量留在实板记录中单独验收。

## 从这里开始

探头被手挡住，桌灯要不要变暗？原先的固件把回波丢失当成离座，亮度从 53% 降到了 10%。修正后，相同遮挡下的亮度保持在 53%。[对照曲线](docs/工程插图/05_02_compare.png)来自同一场景下两版 ARM 固件的输出。

![桌面伴侣的三维装配方案](docs/工程插图/layout_view.png)

| 想查看的内容 | 入口 |
| --- | --- |
| 固件与引脚 | [Keil 工程](firmware/MDK-ARM/EyeCare_LiteOSM.uvprojx) · [CubeMX 配置](hardware/EyeCare_ZC/EyeCare_ZC.ioc) · [引脚表](hardware/STM32F103ZCT6_pins.csv) |
| 运行与接线 | [Renode 数字模型](simulation/model/README.md) · [接线与标定工作表](docs/实板接线与标定记录.md) |
| 图纸与模型 | [器件分布图](docs/工程插图/03_04_placement.png) · [三维模型](hardware/layout/StudyBoard.glb) · [芯片封装](docs/工程插图/03_02_pinout.png) |
| 项目报告 | [报告 PDF](交付物/智能嵌入式系统实践S_综合设计报告_智能护眼学习桌面伴侣.pdf) · [可编辑报告](交付物/智能嵌入式系统实践S_综合设计报告_智能护眼学习桌面伴侣.docx) · [规划表 PDF](交付物/综合性实验设计规划表_智能护眼学习桌面伴侣.pdf) · [可编辑规划表](交付物/综合性实验设计规划表_智能护眼学习桌面伴侣.docx) |
| 九分钟答辩 | [下载视频](交付物/9分钟答辩/智能护眼学习桌面伴侣_工程定稿版_9分钟答辩.mp4) · [字幕](交付物/9分钟答辩/答辩字幕.srt) · [分段讲稿](交付物/9分钟答辩/答辩讲稿_按时间分段.md) |

下载完整仓库后，在本地打开硬件目录中的 StudyBoard.html 即可旋转模型。运行仿真时需要 Python 和 Renode，已有编译结果可直接加载。重新编译使用 Keil MDK5、Arm Compiler 6.16 和 Keil.STM32F1xx_DFP 2.4.1。仿真结果与视频都不代表实板测量。

```sh
git clone https://github.com/LINYA515/stm32-liteos-eyecare.git
cd stm32-liteos-eyecare
```

## 先看硬件设计

- [交互式装配图](hardware/layout/StudyBoard.html) 可离线旋转和缩放，也可打开 [三维模型](hardware/layout/StudyBoard.glb)。[顶视图](docs/工程插图/03_04_placement.png)、[器件中心坐标](hardware/layout/placements.json) 和 [接口图](docs/工程插图/03_05_circuits.png) 使用同一套位号。192 mm × 120 mm 为建议板框。模块尺寸和孔距需对照实物确认，模型不含铜线和制造文件。
- 用 STM32CubeMX 6.3.0 打开 [引脚与时钟配置](hardware/EyeCare_ZC/EyeCare_ZC.ioc)，逐脚查 [LQFP144 管脚表](hardware/STM32F103ZCT6_pins.csv) 和 [封装顶视图](docs/工程插图/03_02_pinout.png)。时钟和引脚检查通过。16 条 DMA 可选参数提示已通过独立生成的 HAL 源码核对，自动创建完整 MDK 工程时另有路径异常。详见 [CubeMX 核验记录](hardware/核验记录.md)。编译应用请用下列独立 Keil 工程，避免将 CubeMX 输出写进原固件目录。
- [数字引脚模型](simulation/model/README.md) 驱动 GPIO、EXTI 和 TIM8 捕获路径，测试时不发 SIM 指令。13.6 秒虚拟时间内产生 69 次触发、63 对回波边沿及 6 次无回波，10 项检查通过。可对读 [回波时序](simulation/model/output/echo.csv)、[寄存器采样](simulation/model/output/registers.csv) 和 [固件遥测](simulation/model/output/telemetry.csv)。模型没有测量声场、模拟电压或实际温度。

## 第一次演示

1. 在 Windows x64 上准备可通过 `python` 启动的 Python 3.10 或更高版本。网关只依赖标准库。本项目验证使用 Renode 1.17.1。请下载 [Renode 官方发行包](https://github.com/renode/renode/releases)，解压后把 `renode.exe` 加入 PATH，或设置环境变量 `RENODE_EXE` 指向该文件的完整路径。
2. 双击根目录的 `启动虚拟硬件实验平台.bat`。若浏览器没有自动打开，访问 <http://127.0.0.1:8765/>。等待连接状态变为实时，确认计时在变化。网页文件不能直接以本地文件方式打开。
3. 点击“开始专注学习”，观察计时转入 FOCUS。依次运行“过近提醒 → 恢复”“测距无回波 → 恢复”“温升 / 故障 → 恢复”。每个场景等到事件区出现匹配遥测后再继续。完整自动演示包含八个阶段，长时间行为有倍速展示。
4. 下载本次遥测 CSV，再请求固件历史 CSV。前者记录当前页面收到的帧，后者读取固件内存中的最近 64 条历史。结束时在启动窗口按 Ctrl+C。独立仿真回归会占用三个串口端口，执行前先退出交互演示。

本机使用 3451、3452、3453 和 8765 端口。端口冲突时先退出此前启动的同一项目，避免两套固件混用。若使用其他路径下的 Renode，可在 PowerShell 中执行以下命令，将示例路径改到实际位置。

```powershell
$env:RENODE_EXE = 'D:\Renode\renode.exe'
python simulation\gateway.py
```

## 答辩时值得展示的三个细节

| 动作 | 可观察结果 | 本次材料 |
|---|---|---|
| 让目标短暂靠近，再保持近距 | 有效距离小于 30 cm 持续 5 秒才触发。5 次持续靠近均触发，命令到告警耗时 5.480～5.684 秒，包含采样和滤波。5 次短暂靠近、10 次尖峰均未触发 | [TC-04 与 TC-14](tests/results/sil_verification_summary.json) |
| 让探头丢失回波，再给出有效远距 | 失效期间冻结在位累计。对照试验中旧固件将失效换算成 180 cm 并将亮度从 53% 限到 10%，新版保持 53%。有效距离大于 120 cm 持续 180 秒才限亮，连续 600 秒才清久坐记录 | [前后对照图](docs/工程插图/05_02_compare.png) · [休息时间线](docs/工程插图/05_03_rest.png) |
| 近距或久坐时按 KB4，再注入温度故障 | 静音抑制蜂鸣和近距闪烁，保留已有久坐记录。温控连续三次报错关停演示风扇，收到有效值后恢复判断 | [网页事件](tests/results/web_verification.json) · [历史记录](tests/results/exported_history.csv) |

60× 演示加速在位、离座和番茄计时。近距 5 秒窗口仍按固件时间判定。距离是探头到反射面的代理量。光敏换算和 RGB 补光是模型与控制指令，不能用于判定真实照度、色温或护眼效果。

## 工程与实验记录

- [Keil 工程](firmware/MDK-ARM/EyeCare_LiteOSM.uvprojx) 使用 MDK5 / Arm Compiler 6.16。查看 [编译记录](firmware/MDK-ARM/build.log) 和 [内存映射](firmware/MDK-ARM/Listings/EyeCare_LiteOSM.map)。工程包含 LiteOS-M 内核、板级驱动和业务源代码。目标片上存储为 256 KiB Flash、48 KiB SRAM。
- 仿真载入 `firmware/MDK-ARM/Objects/EyeCare_LiteOSM.axf`。本次 [14 项回归](tests/results/sil_verification_summary.json) 均通过，[原始时序](tests/results/telemetry_trace.json) 共 3,954 帧。构建结果为 0 错误、0 警告。二进制摘要见回归结果的 `axf_sha256`。
- [网页联调](tests/results/web_verification.json) 记录 4 个场景和两种视口宽度，[自动演示](tests/results/demo_verification.json) 记录八个阶段及结束状态。[网页会话](tests/results/web_session.csv) 共 585 帧，[固件历史摘录来源](tests/results/exported_history.csv) 共 38 条。两份记录来自不同运行，不可直接按行拼接。
- [答辩演讲稿与演示脚本](docs/答辩演讲稿与演示脚本.md) 对应九分钟视频，区分本次试验图表和五段前版交互录像。[问题修正记录](docs/defect_log.md) 区分早期设计和本轮复核。[实板接线与标定记录](docs/实板接线与标定记录.md) 用于现场填写。

### 读懂数据

- `distok=0` 时，`dist` 和 `seat` 仅保留上次有效信息。此时不能根据旧数值推断当前距离和是否有人。固件历史中 `dist_cm` 留空，`alarm_flags` 的 1、2、4、8 分别标识近距、久坐、温度故障、无有效距离，可按位组合。
- 网页 CSV 的 `temp` 单位为 0.1 ℃，固件历史的 `temp_c` 单位为 ℃。温度故障期间保留的读数不作为新测量。网页 `received_at` 是主机接收时间，`tick` 是固件毫秒计数。本轮 `rtcsrc=0` 使用回退时基，`cfg=0` 没有证明 EEPROM 参数恢复。
- 实物启动不发 SIM 命令时，UART4 默认低速发送状态，约每 500 ms 一帧。仿真输入开启后进入快速遥测，退出注入请复位。上板前先核对主控、跳线、传感器电平和供电，再决定是否借用或购买模块。

## 复现实验

**建议在独立副本中执行。** 回归会重新写入同名 JSON、CSV 和图表。已有记录与当次固件绑定，新构建的摘要和时间可能变化。

1. 主机 C 回归共 12 个业务场景和 12 项底层检查，命令与覆盖范围见 [firmware/tests/README.md](firmware/tests/README.md)。
2. 在 Windows 环境准备 Python 包 `matplotlib` 和 `Pillow`、NumPy、宋体、Times New Roman 和 Renode。退出交互网页的网关后，在项目根目录依次运行以下命令。`tests/baseline/original.axf` 只在旧版对照时使用。
   
```powershell
python simulation\model\check_model.py
python tests\verify_all.py
python tests\compare_echo.py before tests\baseline\original.axf
python tests\compare_echo.py after firmware\MDK-ARM\Objects\EyeCare_LiteOSM.axf
python tests\report\plates.py
```

3. 网页联调需另行准备 Microsoft Edge、Node.js 与 Playwright。在启动网关并等到页面连接后，在另一终端依次运行 `node tests/check_scenarios.cjs` 与 `node tests/check_demo.cjs`。
4. 上板先从按键、LED、数码管、串口和风扇接口开始。按库存核实光敏、旋钮、温度、超声波、OLED、蓝牙及 EEPROM。USB 串口可代替蓝牙调试指令，不能作为无线模块验收证据。LiteOS-M 是否符合课程“华为基座”的加分条件由教师认定。

## 更新插图与文档

在项目根目录执行。Word 生成脚本依赖 python-docx，PDF 导出需安装 Microsoft Word。图 3-4 的 SVG 内嵌模型正投影图，PNG 由 Edge 截取。网页联调完成后可用最新的 ui_noecho.png 替换图 5-6。固件参数、时序、投影或布局改变后，同步复核文中分析、位号和尺寸。

```powershell
python tests\report\placement.py
node tests\report\placement.cjs
Copy-Item -LiteralPath docs\figures\ui_noecho.png -Destination docs\工程插图\05_06_web.png
python tests\build_course_report.py
.\tests\export_pdf.ps1
```

### 调整装配图

只查看模型时，打开 hardware/layout/StudyBoard.html 即可。需要改动时，在 tests/layout/board.js 中修改部件坐标，根目录提供 Playwright、Microsoft Edge，进入 tests/layout 运行 npm install 和 node bundle.cjs，再回到根目录运行 node tests/layout/capture.cjs。它会导出 GLB、坐标和三个视角。坐标文件的 x、z 对应顶视图的 X、Y，均以毫米计。最后复核 tests/report/placement.py 的引线端点并重绘图 3-4。

## 公开版本与许可

- 为便于复现，保留了当前固件和对照固件。两份 AXF 仅对未加载的调试与编译注释节做等长路径脱敏。原始记录中的完整文件摘要对应测试原件，[摘要对照表](tests/results/image_provenance.json)列出了原件、公开文件及加载段的 SHA-256。两份映像各自的入口和可加载段都与对应测试原件一致。
- 发布前使用脱敏后的当前映像复跑[数字引脚试验](simulation/model/output/summary.json)，十项检查全部通过。与初次试验相比，回波、按键中断、寄存器、遥测和串口输出记录逐字节一致。其余测试保留初测数据。
- 原创部分使用 [Apache-2.0](LICENSE) 许可。内核、设备头文件、安全 C 库和三维依赖的来源与许可见[第三方声明](THIRD_PARTY_NOTICES.md)。
