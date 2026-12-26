# STM32F103ZCT6 数字引脚仿真

同一份 Keil 映像有两种测试方式。网页平台通过 UART4 的 SIM 指令快速覆盖业务场景。本目录另建一个独立的 Renode 数字引脚模型，直接驱动按键和超声波端口，仅记录 UART4 发送的数据。两种测试分别启动，不会共用串口或运行状态。

## 运行方法

使用 Python 3.10 或更新版本、Renode 1.17.1 和项目提供的 `EyeCare_LiteOSM.axf`。从工程根目录运行下列命令。若项目已有 `tools/renode/renode_1.17.1-portable/renode.exe` 或系统 PATH 已有 Renode，可省略第一行。否则将示例路径替换成实际安装位置。

```powershell
$env:RENODE_EXE = 'D:\Renode\renode.exe'
python simulation\model\check_model.py
```

运行时，Renode 通过 `include` 加载本地 C# 外设。Python 只使用标准库和工程内的遥测解析函数。复测会重写 `output` 目录下同名的文件。需要保留本次原始记录时，请先复制工程。程序退出码为 0 且报告列出的十项检查均为 `true` 表示通过。固件重编译后，映像摘要、调度时刻和部分状态会发生变化。

要在 Renode Monitor 中逐步操作，可加载本目录的 `pinbench.resc`。在工作目录为本目录时执行以下命令。自动回归脚本另外安装了只读中断观察点，手动模式默认没有这些观察点。

```text
include @pinbench.resc
emulation RunFor "0.8"
sysbus ReadDoubleWord 0x40012C34
gpioPortE.kb1 Press
emulation RunFor "0.06"
gpioPortE.kb1 Release
emulation RunFor "0.8"
sysbus ReadDoubleWord 0x40012C34
gpioPortC.rangefinder DistanceCm 21
emulation RunFor "6.0"
gpioPortC.rangefinder Triggers
gpioPortC.rangefinder MinTriggerUs
gpioPortC.rangefinder MaxTriggerUs
```

## 输入与观测

- **按键。** KB1、KB2 经 PE0、PE1 接入 EXTI0、EXTI1，KB3、KB4 经 PD6、PD7 接入共用的 EXTI9_5。按键按下时驱动低电平。中断入口观察点读取 EXTI_PR 和对应 GPIO 的 IDR，固件负责清除中断和处理消抖。KB1 的两次按下相隔 13 ms，检查是否只产生一次模式变化。
- **超声波。** 固件从 PC0 输出 Trig。模型只接受持续至少 10 µs 的高电平，在下降沿后按设定的 300 µs 延迟发出 Echo，脉宽为距离厘米数乘 58 µs。PC6 将回波连接至 TIM8_CH1。引脚两次翻转分别触发固件的输入捕获处理。距离设为 0 代表不产生回波。触发阈值及距离换算参照 [HC-SR04 模块资料第 1–2 页](https://cdn.sparkfun.com/datasheets/Sensors/Proximity/HCSR04.pdf)。300 µs 是本试验选择的延迟，未做实物标定。
- **输出。** PF0～PF7 连接八个指示灯实例，定时读取端口 ODR 的低字节，同时独立核验 LED0、LED1 的状态。调光读取 TIM1_CCR1、CCR2、CCR3 的比较值，只能验证寄存器设置。实际灯光亮度、电流、极性和电路波形仍需上板测量。
- **时间。** `time_us`、`rise_us`、`fall_us` 采用 Renode 虚拟时钟的微秒值，`time_ms` 为定时快照的虚拟毫秒数。UART4 的 `tick` 采用固件时基。两者起点不同，不宜直接相减。观察点读取的是中断入口的端口状态，两个入口的时差包括中断延迟差。为避免改变固件行为，观察点不读取 TIM8_CCR1，也不清除挂起位。

## 本次运行

- 0.000～3.300 s 设为 55 cm，3.300～9.700 s 设为 21 cm，9.700～10.900 s 暂停回波，10.900～12.100 s 设为 155 cm，最后恢复到 55 cm，13.600 s 结束。
- 固件发出 69 个合格触发，高电平 12～13 µs。共观察到 63 对捕获中断，21、55、155 cm 分别对应 32、25、6 对，入口时差分别为 1,218、3,190、8,990 µs。无回波期间的 6 个触发没有对应中断。
- 五次按键下降沿分别到达 PE0、PE0、PE1、PD6、PD7。两次 PE0 下降沿进入中断时刻相隔 13 ms，最终只切换一次调光模式。0.8 s 和 1.8 s 的 TIM1 比较值分别为 8/7/8 和 50/47/50。
- UART4 记录了 27 帧低速遥测。该模型未接入 DS18B20，原驱动检测到故障，`tfault` 置位。因此 KB4 走静音分支，指示灯交替显示故障图案。此处不能据 LED 图案单独判定距离告警，应读取 `near`。ADC 模型使用原工程的初始缓冲数据，温控和光敏传感器的电气特性没有纳入本试验。

## 文件索引

[外设连接](desk_io.repl) 和 [测距外设源码](DeskUltrasonic.cs) 由 [独立平台脚本](pinbench.resc) 加载。[自动回归](check_model.py) 负责安排按键、设置虚拟目标及记录观测结果。

- [检查结果和 AXF 摘要](output/summary.json)
- [中断时间](output/irq.csv) 和 [回波双沿入口时差](output/echo.csv)
- [150 次寄存器快照](output/registers.csv) 和 [固件遥测](output/telemetry.csv)
- [原始监视器输出](output/monitor.txt) 和 [UART4 原始输出](output/uart4.txt)

该模型运行真实 ARM 固件，模拟数字引脚、外设和中断。没有物理开发板参与，也没有模拟实际声场、声速变化、反射角、引脚电压、负载和功耗。网页串口注入的 14 项业务回归与本目录的 10 项引脚检查口径不同，报告应分列。
