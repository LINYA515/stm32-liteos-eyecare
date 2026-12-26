@echo off
chcp 65001 >nul
title 智能护眼学习桌面伴侣 - STM32F103 + OpenHarmony LiteOS-M 虚拟硬件实验平台
cd /d "%~dp0"
echo ======================================================================
echo   基于 STM32F103ZCT6 与 OpenHarmony LiteOS-M 的智能护眼学习桌面伴侣
echo   正在启动 Renode ARM Cortex-M3 硬件仿真器与数字孪生交互面板...
echo ======================================================================
python simulation\gateway.py
pause
