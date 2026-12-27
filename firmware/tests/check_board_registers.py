"""Run selected unmodified BSP functions on simulated register structs, without a board."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import shutil
import os

ROOT = Path(__file__).resolve().parents[1]


def fragment(file, start, end):
    source = (ROOT / 'BSP' / file).read_text(encoding='utf-8')
    begin = source.index(start)
    return source[begin:source.index(end, begin)]


# Use the project's own ST register types and bit definitions. Only the ARM
# intrinsics, NVIC calls and physical register addresses need host replacements.
intrinsics = """
#define __I volatile
#define __IO volatile
#define __O volatile
#define __NOP() ((void)0)
#define __get_PRIMASK() 0U
#define __set_PRIMASK(x) ((void)(x))
#define __disable_irq() ((void)0)
#define NVIC_SetPriority(i,n) ((void)0)
#define NVIC_EnableIRQ(i) ((void)0)
"""
body = """
#include <stdio.h>
#include <stdint.h>
#include <assert.h>
#include "target_config.h"
#include "board_pins.h"
uint32_t SystemCoreClock;
void BSP_DelayUs(uint32_t us) { (void)us; }
"""
for reg in ['RCC', 'FLASH', 'I2C1', 'GPIOA', 'GPIOB', 'GPIOC', 'GPIOG',
            'USART1', 'USART3', 'UART4', 'TIM1', 'TIM4', 'TIM6', 'TIM8']:
    typ = 'USART' if reg == 'UART4' else reg.rstrip('12345678')
    if reg.startswith('GPIO'):
        typ = 'GPIO'
    body += f'#undef {reg}\nstatic {typ}_TypeDef r_{reg};\n#define {reg} (&r_{reg})\n'

body += fragment('bsp_sys.c', 'static void ConfigureClock', 'void BSP_SystemInit')
body += fragment('bsp_uart_dma.c', 'void BSP_UART_DMA_Init', 'void USART1_IRQHandler')
body += fragment('bsp_pwm_capture.c', 'void BSP_PWM_Capture_Init', 'void TIM8_CC_IRQHandler')
body += r"""
#include "bsp_i2c_oled.c"
uint8_t BSP_Guard_LowSupply(void) { return 0U; }
#include "bsp_ds18b20.c"

static void clocks(uint32_t flags, uint32_t sws, uint32_t hz,
                   unsigned br1, unsigned br3, unsigned ccr, unsigned trise)
{
    RCC->CR = flags;
    RCC->CFGR = sws;
    ConfigureClock();
    TIM6_BasicTimebaseInit();
    BSP_PWM_Capture_Init();
    BSP_UART_DMA_Init();
    BSP_I2C_OLED_Init();
    assert(OS_SYS_CLOCK == hz && APB1_CLK_HZ == hz/2);
    assert((RCC->CFGR & RCC_CFGR_PPRE1) == RCC_CFGR_PPRE1_DIV2);
    assert((RCC->CFGR & RCC_CFGR_ADCPRE) == RCC_CFGR_ADCPRE_DIV6);
    if (hz == 72000000) assert((RCC->CFGR & (RCC_CFGR_PLLSRC|RCC_CFGR_PLLMULL)) == (RCC_CFGR_PLLSRC|RCC_CFGR_PLLMULL9));
    if (hz == 64000000) assert((RCC->CFGR & (RCC_CFGR_PLLSRC|RCC_CFGR_PLLMULL)) == RCC_CFGR_PLLMULL16);
    if (hz == 8000000) assert(!(RCC->CR & RCC_CR_PLLON));
    assert(hz/(TIM6->PSC+1) == 1000000 && TIM6->ARR == 999);
    assert(TIM1->PSC == TIM6->PSC && TIM4->PSC == TIM6->PSC && TIM8->PSC == TIM6->PSC);
    assert(USART1->BRR == br1 && USART3->BRR == br3 && UART4->BRR == br3);
    assert(I2C1->CCR == ccr && I2C1->TRISE == trise && I2C1->CR2 == hz/2000000);
    printf("clock=%lu PSC=%lu BRR=%u/%u CCR=%u TRISE=%u OK\n",
        (unsigned long)hz, (unsigned long)TIM6->PSC, br1, br3, ccr, trise);
}

int main(void)
{
    clocks(RCC_CR_HSERDY | RCC_CR_PLLRDY, RCC_CFGR_SWS_PLL, 72000000, 625, 313, I2C_CCR_FS | 30, 11);
    clocks(RCC_CR_PLLRDY, RCC_CFGR_SWS_PLL, 64000000, 556, 278, I2C_CCR_FS | 27, 10);
    clocks(0, 0, 8000000, 69, 35, 20, 5);
    clocks(RCC_CR_HSERDY | RCC_CR_PLLRDY, 0, 8000000, 69, 35, 20, 5);
    uint8_t frame[9] = {0};
    I2C1->SR1 = I2C_SR1_SB | I2C_SR1_ADDR | I2C_SR1_TXE;
    assert(!I2C1_WriteReg(EEPROM_I2C_ADDR, 0, frame, 1));
    I2C1->SR1 |= I2C_SR1_BTF;
    assert(I2C1_WriteReg(EEPROM_I2C_ADDR, 0, frame, 1));
    assert(!I2C1_ReadRegByte(EEPROM_I2C_ADDR, 0, frame));
    assert(I2C1->CR1 & I2C_CR1_ACK);
    int16_t out = 1234;
    assert(ValidateScratchpad(frame, &out) == DS18B20_ERR_PRESENCE);
    frame[1] = 8;
    frame[8] = BSP_DS18B20_CalcCRC8(frame, 8);
    assert(ValidateScratchpad(frame, &out) == DS18B20_ERR_RANGE && out == 1234);
    frame[8] ^= 1;
    assert(ValidateScratchpad(frame, &out) == DS18B20_ERR_CRC);
    BSP_DS18B20_SimSetTemp(-550);
    assert(BSP_DS18B20_ReadTempTenths(&out) == DS18B20_OK && out == -550);
    BSP_DS18B20_SimSetTemp(1250);
    assert(BSP_DS18B20_ReadTempTenths(&out) == DS18B20_OK && out == 1250);
    puts("PASS: 4 clock paths, 3 I2C conditions, 5 temperature cases");
}
"""

gcc = Path(shutil.which('gcc')).resolve()
with TemporaryDirectory(dir=ROOT/'tests') as work:
    tmp = Path(work)
    (tmp/'core_cm3.h').write_text(intrinsics, encoding='utf-8')
    src = tmp/'regs.c'
    src.write_text(body, encoding='utf-8')
    exe = tmp/('regs.exe' if os.name == 'nt' else 'regs')
    subprocess.run([str(gcc), '-B', gcc.parent.as_posix()+'/', '-std=c99', '-Wall', '-Wextra',
                    '-Werror', '-I'+str(tmp), '-IConfig', '-IBSP',
                    '-IDrivers/CMSIS/Device/ST/STM32F1xx/Include', str(src), '-o', str(exe)],
                   cwd=ROOT, check=True)
    subprocess.run([str(exe)], check=True)
