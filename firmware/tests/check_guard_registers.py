"""Host register tests for guard logic. No physical voltage or CRC engine is simulated."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
intrinsics = """
#define __I volatile
#define __IO volatile
#define __O volatile
#define __get_PRIMASK() 0U
#define __set_PRIMASK(x) ((void)(x))
#define __disable_irq() ((void)0)
"""
body = """
#include <assert.h>
#include <stdio.h>
#include <stdint.h>
#include "target_config.h"
#include "board_pins.h"
uint32_t SystemCoreClock = 72000000U;
"""
for reg in ['RCC', 'PWR', 'BKP', 'CRC', 'IWDG', 'DAC', 'GPIOA', 'GPIOB', 'I2C1']:
    typ = 'GPIO' if reg.startswith('GPIO') else reg.rstrip('1')
    body += f'#undef {reg}\nstatic {typ}_TypeDef r_{reg};\n#define {reg} (&r_{reg})\n'

body += r"""
#include "bsp_guard.c"
#include "bsp_i2c_oled.c"

static unsigned pages, drop_after_first;

void BSP_DelayUs(uint32_t us)
{
    if (us == 5000U) {
        ++pages;
        if (drop_after_first && pages == 1U) { PWR->CSR |= PWR_CSR_PVDO; }
    }
}

static void boot_and_dac(void)
{
    /* CRC->DR is a plain register here. Check storage and reuse, not CRC arithmetic. */
    GPIOA->CRL = 0xFFFFFFFFU;
    BSP_Guard_Init();
    assert(BSP_Guard_Boots() == 1 && BSP_Guard_RecordValid());
    assert((PWR->CR & (PWR_CR_PLS | PWR_CR_PVDE)) == (PWR_CR_PLS_2V9 | PWR_CR_PVDE));
    BSP_Guard_Init();
    assert(BSP_Guard_Boots() == 2 && BSP_Guard_RecordValid());
    PWR->CSR = PWR_CSR_PVDO;
    BSP_Guard_Init();
    assert(BSP_Guard_Boots() == 2 && BSP_Guard_RecordValid());
    PWR->CSR = 0;
    BKP->DR2 ^= 1U;
    assert(!BSP_Guard_RecordValid());
    BSP_Guard_Init();
    assert(BSP_Guard_Boots() == 1 && BSP_Guard_RecordValid());
    assert(GPIOA->CRL == 0xFFF0FFFFU && (DAC->CR & DAC_CR_EN1));
    BSP_Guard_DAC(0);   assert(DAC->DHR12R1 == 0);
    BSP_Guard_DAC(25);  assert(DAC->DHR12R1 == 1024);
    BSP_Guard_DAC(70);  assert(DAC->DHR12R1 == 2867);
    BSP_Guard_DAC(100); assert(DAC->DHR12R1 == 4095);
    puts("PASS BKP: 1 -> 2 -> 2 (PVDO) -> 1 (invalid record)");
    puts("PASS DAC: 0/25/70/100 percent -> 0/1024/2867/4095 register codes");
}

static void page_writes(void)
{
    const uint8_t data[10] = {1,2,3,4,5,6,7,8,9,10};
    I2C1->SR1 = I2C_SR1_SB | I2C_SR1_ADDR | I2C_SR1_TXE | I2C_SR1_BTF;
    I2C1->DR = 0xFF;
    PWR->CSR = PWR_CSR_PVDO;
    assert(!BSP_EEPROM_WriteBytes(0, data, sizeof(data)));
    assert(pages == 0 && I2C1->DR == 0xFF && !(I2C1->CR1 & I2C_CR1_START));
    PWR->CSR = 0;
    drop_after_first = 1;
    assert(!BSP_EEPROM_WriteBytes(0, data, sizeof(data)));
    assert(pages == 1 && I2C1->DR == 8);
    PWR->CSR = 0;
    pages = drop_after_first = 0;
    assert(BSP_EEPROM_WriteBytes(0, data, sizeof(data)));
    assert(pages == 2 && I2C1->DR == 10);
    puts("PASS EEPROM: 0/1/2 pages for PVDO before first/before second/never");
}

static void heartbeats(void)
{
    RCC->CSR = RCC_CSR_LSIRDY;
    BSP_Guard_Poll();
    assert(IWDG->KR == 0xCCCC && BSP_Guard_Feeds() == 0);
    for (unsigned missing = 0; missing < 6; ++missing) {
        IWDG->KR = 0;  /* Sentinel for unexpected reloads after arming. */
        for (unsigned task = 0; task < 6; ++task) {
            if (task != missing) { BSP_Guard_Beat(task); }
        }
        BSP_Guard_Beat((missing + 1) % 6);
        BSP_Guard_Poll();
        assert(IWDG->KR == 0 && BSP_Guard_Feeds() == missing);
        BSP_Guard_Beat(missing);
        BSP_Guard_Poll();
        assert(IWDG->KR == 0xAAAA && BSP_Guard_Feeds() == missing + 1);
        BSP_Guard_Poll();
        assert(BSP_Guard_Feeds() == missing + 1);
    }
    puts("PASS IWDG: all six missing-task cases blocked, six full sets reloaded once each");
    IWDG->KR = 0;
    BSP_Guard_Beat(0);
    BSP_Guard_OmitLight();
    for (unsigned task = 0; task < 6; ++task) { BSP_Guard_Beat(task); }
    BSP_Guard_Poll();
    assert(IWDG->KR == 0 && BSP_Guard_Feeds() == 6);
    puts("PASS IWDG: suppressed light task clears old heartbeat and blocks the next reload");
}

int main(void)
{
    boot_and_dac();
    page_writes();
    heartbeats();
}
"""

gcc = Path(shutil.which('gcc')).resolve()
with TemporaryDirectory(dir=ROOT / 'tests') as work:
    tmp = Path(work)
    (tmp / 'core_cm3.h').write_text(intrinsics, encoding='utf-8')
    src = tmp / 'guard.c'
    src.write_text(body, encoding='utf-8')
    exe = tmp / ('guard.exe' if os.name == 'nt' else 'guard')
    subprocess.run([str(gcc), '-B', gcc.parent.as_posix() + '/', '-std=c99', '-Wall', '-Wextra',
                    '-Werror', '-I' + str(tmp), '-IConfig', '-IBSP',
                    '-IDrivers/CMSIS/Device/ST/STM32F1xx/Include', str(src), '-o', str(exe)],
                   cwd=ROOT, check=True)
    subprocess.run([str(exe)], check=True)
