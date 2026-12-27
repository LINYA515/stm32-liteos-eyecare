# 固件主机回归与数据语义

应用回归直接编译 `App/app_posture.c`、`App/app_pomodoro.c`，用桩替代内核等待和硬件输入。它验证应用状态逻辑，不代表真实传感器、TIM8 波形、电气接线或 Renode 集成已通过。

在 firmware 目录执行：

```powershell
gcc -B C:/mingw64/bin/ -std=c99 -Wall -Wextra -Werror -Itests/stubs -IApp App/app_posture.c App/app_pomodoro.c tests/posture_regression.c -o tests/posture_regression.exe
./tests/posture_regression.exe
```

原有 12 项在座、距离与按键场景均已通过。

覆盖正常近距持续 5 秒、近距不随 SPEED 60 加速、离座 180 秒、60 倍演示离座 3 秒/休息 10 秒、长期无回波、近距/离座失效后重新开始连续计时、内核 tick 回绕、调度延时抖动、近距不自动解除静音、KB4 静音不清久坐记录。

### 专注计时专项

另用同一组桩函数推进 1 kHz 时基，按指定的毫秒数进入实际计时任务。此项检查内核节拍与倒计时的换算，不能量出晶振误差。原有 12 项之外另核对以下 6 个场景。

| 场景 | 本次断言 |
|---|---|
| 首秒与回绕 | 在 32 位计数回绕前启动，999 ms 时剩余 1500 s，1000 ms 时剩余 1499 s。 |
| 暂停与继续 | 保留当前秒内的 733 ms，暂停 3534 ms 后继续，再经过 267 ms 才扣减一秒。 |
| 退出后重新启动 | 暂停时用 KB4 退出，再按 KB2 开始。上一轮的零头不带入新计时。 |
| 常速完整周期 | 主机按不规则时间点调用任务，核对 25 分钟专注、5 分钟休息和返回空闲的边界。 |
| 60 倍跨阶段 | 模拟 2 分钟专注和 1 分钟休息。第 2041 ms 才处理换段时，休息已剩 58 s，到第 3000 ms 回到空闲。 |
| 切换倍率 | 60 倍运行 10 ms，再以常速运行 400 ms，恰好扣减一秒。 |

## 数据语义

- `$TEL` 在 `dist` 后增加 `distok`；1 为本次测距有效，0 为无有效回波。旧字段均保留，发送缓冲从 380 增至 512 字节。
- `distok=0` 时 `dist` 保留最后有效值（启动为 0），`seat` 保留最后状态，二者都不证明当前有人或无人。OLED 距离显示 ERR。
- 无效测距暂停 `seat_s`，不清累计久坐及 `sed`；近距持续窗口和 `near` 清零，离座连续窗口和 `stby` 清零，释放待机调光。
- 恢复有效测距后重新填充中值窗口。近距必须重新持续 5000 ms；有效距离大于 120 cm 才重新开始离座计时。正常有效序列保留 5 点中值滤波，阈值变化因此有约 2 个采样周期的滤波延迟。
- CSV 列顺序不变；`alarm_flags` 新增 bit3（数值 8）代表测距无效，该条 `dist_cm` 是空单元格。原 bit0/1/2 仍为近距/久坐/温度故障。
- `SIM DIST 0` 仍是超时注入；`SIM DIST 155` 仍是有效离座。实际启动不启用超声或温度模拟；一旦注入，需重启退出模拟。本次未新增 `SIM OFF`。
- 未收到 `SIM` 命令时 UART4 约每 500 ms 发送 TEL，不主动传 OLED。收到 SIM 后按原 50 ms 任务循环推送 TEL/显存；物理 115200 波特率不能保证满帧 OLED 的 20 Hz 速率。
- 静音只抑制蜂鸣器和近距 RGB 闪烁；告警标志、OLED/LED 提醒及久坐累计保留。新近距告警不擅自解除用户静音。

## 阈值与验证范围

沿用项目阈值：近距小于 30 cm、连续 5 秒确认；离座大于 120 cm、连续 180 秒待机；连续有效离座 600 秒清除累计久坐；久坐 2400 秒提醒。30/120 cm、5/180 秒是需按安装位置标定的工程规则，不能把超声探头距离直接当作眼睛到书本的医学测量。40/10 分钟是本项目参照既有报告中读写/休息建议采用的规则。5 秒仅用真实 1 kHz 内核 tick；其他长时计数保持 SPEED 1/60 的演示约定。

## Keil 重编译与寄存器回归

在固件根目录执行 `python tests/check_board_registers.py`。脚本使用 GCC、工程内的 ST 器件头文件和实际驱动代码，给时钟就绪位与总线状态位预置测试条件。寄存器存放在本机内存中，运行时不连接开发板。测试用临时文件自动清理。

[本次主机测试输出](host_checks.txt) 含原有 12 个应用场景、6 个计时专项场景和 12 个底层用例。三组主机结果与 Renode 整机测试分开统计。

- 4 种启动条件覆盖外部晶振与 PLL 正常、内部时钟经 PLL 倍频、PLL 未就绪、PLL 就绪但时钟没有切换。程序按当前时钟更新内核、定时器、USART1、USART3、UART4 和 I²C1 的配置。Keil 工程晶振项为 8 MHz。正常情况下 AHB 为 72 MHz，APB1 为 36 MHz，APB2 为 72 MHz。时钟树依据 [ST RM0008 的 RCC 章节](https://www.st.com/resource/en/reference_manual/rm0008-stm32f101xx-stm32f102xx-stm32f103xx-stm32f105xx-and-stm32f107xx-advanced-arm-based-32-bit-mcus-stmicroelectronics.pdf#page=93)。
- 3 个 I²C 条件覆盖末字节超时、写入完成、读取超时恢复 ACK。SSD1306 改为页寻址，对应现有的逐页刷新。启动读取 EEPROM 在调度前完成。运行时，界面刷新和参数跨页写入共用独立的 I²C1 互斥锁。写入前在状态锁内取得快照，释放状态锁后再操作总线。实际并发传输仍需上板观察。
- 5 个温度用例覆盖全零帧、CRC 正确但温度越界、CRC 错误、−55 ℃ 和 +125 ℃ 两端有效读数。新增的越界检查使用 [DS18B20 数据手册规定的温度范围](https://www.analog.com/media/en/technical-documentation/data-sheets/ds18b20.pdf)。出错时不写入新温度。连续三次失败才进入既有的故障停止逻辑。

Keil MDK5 使用 Arm Compiler 6.16 [全量重编译](../MDK-ARM/build.log)，结果为 0 个错误和 0 个警告。[链接映射](../MDK-ARM/Listings/EyeCare_LiteOSM.map) 对应 Code 29,604 B、RO-data 2,608 B、RW-data 112 B、ZI-data 36,088 B。包含 RW 初值的 ROM 为 32,324 B，运行内存为 36,200 B。已生成 AXF 和 HEX，AXF 摘要见[应用回归记录](../../tests/results/sil_verification_summary.json)。

## 实物核对项

按实板晶振和跳线检查上电时钟，在 PC6 前将超声波回波转换到 3.3 V 逻辑电平。核实 DS18B20 的上拉与供电方式，再检查 I²C1 总线波形、同时刷新显示和保存参数、实际重启恢复、光敏标定及计时误差。寄存器检查无法证明这些实物项目已经通过。

## 灯板保护和自检

在 firmware 目录下执行 `python tests/check_guard_registers.py`，用 GCC 编译板级驱动与寄存器桩，核对低压前后 EEPROM 写页数、六任务心跳缺失、DAC 数字码和启动记录分支。主机桩不产生真实电压或复位，其输出与硬件校验路径的仿真记录分别保存。

- [主机回归结果](host_checks.txt)
- [十步热敏回归及串口自检读数](../../tests/results/guard.json)
- [网页热敏操作记录](../../tests/results/ntc_web.json)
