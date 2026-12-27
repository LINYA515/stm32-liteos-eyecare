# 第三方代码与授权范围

本仓库的原创固件、模型、脚本和原创图文按根目录 [Apache License 2.0](LICENSE) 发布。第三方代码、品牌标识及引用文献保留原权利和各自条款。项目为独立课程实践，学校和上游项目的名称仅用于说明背景与来源。

| 组件 | 来源和使用范围 | 对应声明 |
| --- | --- | --- |
| OpenHarmony LiteOS-M | [kernel_liteos_m](https://github.com/openharmony/kernel_liteos_m/tree/bca80e0bc4b4925ac3c14819bcf3ba7ae04c590c) 的 Cortex-M3、内核及 CMSIS 适配等子集。工程对 los_arch_interrupt.h、cmsis_os2.h 做了头文件引用适配 | [内核 BSD 许可](firmware/LiteOS-M/LICENSE)及各文件原有声明 |
| bounds_checking_function | [riscv-mcu/kernel_liteos_m](https://github.com/riscv-mcu/kernel_liteos_m/tree/275357fc54cde4d7016456a6f8b928c113654fd4/components/bounds_checking_function) 中的安全 C 库 | [MulanPSL-2.0](firmware/LiteOS-M/bounds_checking_function/LICENSE) |
| Arm CMSIS 与 ST 设备支持 | [STM32CubeF1](https://github.com/STMicroelectronics/STM32CubeF1) V1.8.7 所带 CMSIS 和 STM32F1xx Device 子集 | [CMSIS 许可](firmware/Drivers/CMSIS/LICENSE.txt) 和 [Device 说明](firmware/Drivers/CMSIS/Device/ST/STM32F1xx/LICENSE.txt) |
| Three.js | [three](https://github.com/mrdoob/three.js) 0.160.1，用于离线装配图、实时仿真台和 GLB 导出。HTML 与 board.min.js 已内嵌许可文本 | [MIT](hardware/layout/THREE-LICENSE.txt) |

再分发 AXF、HEX 等编译结果时请一并保留以上适用的许可与版权声明。仓库不提供 Keil、芯片支持包安装程序、STM32CubeMX、Renode、Office 或系统字体。请自行安装所需工具。报告的公开版封面由脚本独立生成，引用资料列在报告末尾。
