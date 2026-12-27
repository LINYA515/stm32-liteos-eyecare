# 测试发现的问题与修正记录

## 前期工程记录（D-01～D-07）

以下来自原工程记录，表示当时的修改动机。实板总线、时钟和掉电恢复尚待复核。

| 编号 | 发现途径 | 现象 | 根因 | 修正 |
|---|---|---|---|---|
| D-01 | TC-05 回差测试 | 注入 26.6 ℃ 时风扇提前关闭（期望保持开启） | DS18B20 原始值 raw×10/16 截断取整，26.6 ℃ 经 0.0625 ℃ 量化后读成 26.5 ℃，恰好落到关闭阈值 | 读数换算到 0.1 ℃ 时按符号四舍五入，用 TC-05 的风扇状态序列验证回差，探头误差另行标定 |
| D-02 | 代码审查 | 全 0x00 暂存器帧可通过 CRC-8 校验（CRC(0…0)=0） | 总线被拉低（短路/无上拉）时读到全 0，被误判为 0.0 ℃ 有效读数 | 全 0x00/全 0xFF 帧判为总线故障 |
| D-03 | 代码审查 | 实物 DS18B20 读温路径缺少 1-Wire 字节收发 | 早期驱动只有复位脉冲，读数恒来自仿真暂存器 | 实现 Skip ROM/Convert T/Read Scratchpad 完整时序，转换与读取分两拍（≥800 ms 间隔） |
| D-04 | 代码审查 | RTC 只写不读 | 日历时间由毫秒计数推算 | 优先 LSE、回退 LSI。运行时检测 RTC_CNT 是否递增，未递增才回退毫秒时基 |
| D-05 | 代码审查 | 24LC02 读接口返回 RAM 镜像 | 参数“掉电保存”未真正读回 | 实现单字节随机读、8 字节页写+5 ms 写周期，上电带校验和与范围检查加载参数 |
| D-06 | 提醒策略 | 原版按课时设为 45 min | 需要区分用户静音和连续休息 | 项目采用在位 40 min 提醒、有效离座满 10 min 清零的工程设定，不作为医学判断 |
| D-07 | 代码审查 | 任务栈统计失败时返回虚构百分比 | 兜底分支填入常数 | 改为返回 0 并在界面显示为无效 |

## 测距、计时与接口修正（D-08～D-17）

| 编号 | 现象 | 改动 | 可复查依据 |
|---|---|---|---|
| D-08 | 测距超时被置为 180 cm，触发错误待机 | 增加 distok，未知期间暂停累计、重置连续判定窗口，历史距离留空 | [原版故障时序](../tests/results/echo_before.json) 与 [新版故障时序](../tests/results/echo_after.json) |
| D-09 | 静音可以清掉久坐记录 | 分开管理告警条件与声音，KB4 不清除累计 | [主机回归](../firmware/tests/README.md) 及 [SIL 记录](../tests/results/sil_verification_summary.json) |
| D-10 | 近距窗口可能受倍速和任务抖动影响 | 按实际内核节拍差累计近距时间。失效后重新开始计时 | 主机回绕、抖动、恢复用例及 TC-04、TC-14 |
| D-11 | 原仿真器给出 64 KiB RAM，超出目标片上容量 | 将 SRAM 模型调整为 48 KiB，与链接配置一致 | [平台模型](../simulation/stm32f103zc_eyecare.repl) 与 [链接配置](../firmware/MDK-ARM/stm32f103zc_los.sct) |
| D-12 | 高频传送 OLED 显存在物理串口上存在带宽风险 | 上电默认只低速发状态。启用仿真注入后再推送屏幕 | [固件通信](../firmware/App/app_comm.c)，实板吞吐仍待测 |
| D-13 | 网页发出命令后无法判断固件是否响应 | 每步等待匹配的状态帧，事件区独立保留请求与反馈 | [四个场景](../tests/results/web_verification.json) 与 [自动演示](../tests/results/demo_verification.json) |
| D-14 | 失去外部时钟后串口与定时器仍可能按 72 MHz 计算 | 根据实际时钟路径设置内核节拍、定时器、I²C 和串口 | [主机回归](../firmware/tests/host_checks.txt) |
| D-15 | EEPROM 和 OLED 共用 I²C1，事务可能交错 | 加入总线互斥，检查发送完成和超时，匹配显示页寻址 | [底层检查](../firmware/tests/README.md)，实物波形待测 |
| D-16 | 温度数据越界时可能错误触发风扇 | 校验温度范围，保留故障关停逻辑 | [温度用例](../firmware/tests/host_checks.txt) |
| D-17 | 串口注入绕过按键与测距的引脚路径 | 同一 AXF 增加独立数字引脚试验 | [检查结果](../simulation/model/output/summary.json) |

## 灯板限亮与运行诊断

| 编号 | 需要处理的情况 | 设计与处理 | 可复查依据 |
|---|---|---|---|
| D-18 | 室温稳定时，灯板可能局部升温 | PC1 独立采样热敏分压，有效发热区占空比上限 40%，回差区保留此前限亮状态，接近量程两端时限至 10% | [ADC 与回差](../firmware/BSP/bsp_adc_dma.c)、[网页两次 1350 的对照](../tests/results/ntc_web.json) |
| D-19 | 近距提醒会在调光计算之后重写 RGB | 写 PWM 前再次限制三路占空比，由 PA4 的 DAC 输出限亮后的基础亮度指令 | [调光任务](../firmware/App/app_light.c)、[常规限亮及 DAC 码值](../tests/results/guard.json)。近距与发热叠加时的三通道波形留待上板记录 |
| D-20 | 电源异常可能发生在两页配置写入之间 | 每页写入前检查 PVD，检测到低压即停止后续写入。已写页面可能保留新内容，重启时仍核对配置校验和与范围 | [页写逻辑](../firmware/BSP/bsp_i2c_oled.c)、[主机检查两种低压时点和正常写入](../firmware/tests/host_checks.txt) |
| D-21 | 复位后需判断已有启动记录是否有效 | BKP 保存计数与硬件 CRC。正常供电下，记录有效则计数递增，无效则从 1 开始，低压时跳过更新 | [启动记录与校验](../firmware/BSP/bsp_guard.c)、[主机计数序列](../firmware/tests/host_checks.txt)、[仿真 valid 字段](../tests/results/guard.json) |
| D-22 | 单个通信任务运行时，其他任务可能已停止 | 收齐六个不同任务的心跳后才刷新 IWDG，随即清除本轮标志 | [六种缺席检查](../firmware/tests/check_guard_registers.py)、[仿真 feeds 计数](../tests/results/guard.json)。[停止喂狗后经 6398 毫秒触发超时复位](../simulation/diagnostics/output/summary.json)，系统重启后恢复正常喂狗。硬件复位时延待测 |
| D-23 | 现场需核对告警、上限、亮度和风扇状态是否按约定打包 | `GUARD` 触发 CAN1 静默环回，比对标准 ID、帧类型、长度与四字节数据 | [CAN1 实现](../firmware/BSP/bsp_can_test.c)、[十组诊断帧](../tests/results/guard.json)。独立虚拟节点按事件顺序先后收到固件主动发出的告警帧与解除帧，接收正常。 |
| D-24 | 从空闲进入专注时可能沿用空闲时间 | 进入计时阶段时重置基准，按前后两次内核节拍差计时，暂停保留余量 | [计时实现](../firmware/App/app_pomodoro.c)、[计时专项](../firmware/tests/README.md) |
| D-25 | 七段数码管无法完整显示原温度故障文本 | 故障短码改为 `Err-t`，其余三位留空，OLED 提供详细原因 | [显存与段码](../firmware/App/app_ui.c)、[字符编码](../firmware/BSP/bsp_spi_seg.c) |
| D-26 | 网页回退到备用时基，无法分辨两个 RTC 源的驱动路径 | 另建计数器模型，检查两种输入和启动停钟对照的时间序列 | [三组跨日读数](../simulation/peripherals/output/rtc.json) |

## 记录校验、看门狗复位与 CAN 告警仿真

固件导出的历史 CSV 与网页导出的遥测 CSV 分属 2 个来源，片上硬件 CRC 仅校验固件历史 CSV，网页遥测不套用该记录校验。

[3 项仿真试验的输入、观察结果与证据](../tests/results/validation.json) · [CAN / IWDG · Renode 仿真原始记录](../simulation/diagnostics/output/summary.json)

上述 Renode 仿真用于验证同版固件的控制逻辑与外设模型交互。后续上板需另行核实时钟误差、复位延时，以及 CAN 收发器与终端匹配。

本轮 Keil 编译 0 错误、0 警告。[主回归](../tests/results/sil_verification_summary.json)通过 14 项，共记录 3,969 帧，[数字引脚试验](../simulation/model/output/summary.json)通过 10 项。主机桩仅模拟寄存器条件，实板标定使用[独立记录表](实板接线与标定记录.md)。
