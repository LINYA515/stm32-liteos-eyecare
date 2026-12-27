using Antmicro.Renode.Core;
using Antmicro.Renode.Peripherals.Bus;
using Antmicro.Renode.Peripherals.I2C;
using Antmicro.Renode.Peripherals.SPI;

namespace Antmicro.Renode.Peripherals.Sensors
{
    // Narrow DMA1 fixture: only the F1 descriptor layouts used by this project.
    // Models halfword P->M circular capture on channel 1 and byte M->P on ch4.
    // No cycle-accurate timing or interrupts. Never look up application symbols.
    public class BusDma : IDoubleWordPeripheral, IKnownSize, IGPIOReceiver
    {
        public BusDma(IMachine machine) { this.machine = machine; }
        public long Size => 0x400;
        public int UsartBytes { get; private set; }
        public int Scans { get; private set; }
        public void Reset()
        {
            regs = new uint[256];
            UsartBytes = Scans = 0;
            startCount = 0;
        }
        public uint ReadDoubleWord(long offset) => regs[offset / 4];
        public void WriteDoubleWord(long offset, uint value)
        {
            regs[offset / 4] = value;
            if(offset == 0x0C) startCount = value;
            if(offset != 0x44 || (value & 0xD1) != 0x91) return;
            var bus = machine.GetSystemBus(this);
            var src = regs[0x50/4];
            var dst = regs[0x4C/4];
            if(dst != 0x40013804 || regs[0x48/4] > 256) return;
            while(regs[0x48/4] != 0)
            {
                bus.WriteDoubleWord(dst, bus.ReadByte(src++));
                --regs[0x48/4];
                UsartBytes++;
            }
        }
        public void OnGPIO(int number, bool value)
        {
            if(!value || number != 1 || startCount == 0 || regs[3] == 0) return;
            if((regs[2] & 0xCFF1) != 0x05A1) return;
            var bus = machine.GetSystemBus(this);
            var data = bus.ReadWord(regs[4]);
            bus.WriteWord(regs[5] + 2*(startCount-regs[3]), data);
            if(--regs[3] == 0)
            {
                regs[3] = startCount;
                Scans++;
            }
        }
        private readonly IMachine machine;
        private uint[] regs = new uint[256];
        private uint startCount;
    }

    public class ScanAdc : IDoubleWordPeripheral, IWordPeripheral, IKnownSize
    {
        public long Size => 0x50;
        private uint[] regs = new uint[20];
        public GPIO Request { get; } = new GPIO();
        public int DataReads { get; private set; }
        public uint Sequence => regs[0x34/4];
        public void Reset() { regs = new uint[20]; DataReads = 0; }
        public uint ReadDoubleWord(long offset)
        {
            if(offset == 0x4C) DataReads++;
            return regs[offset / 4];
        }
        public void WriteDoubleWord(long offset, uint data)
        {
            if(offset == 8) data &= ~12U;  // Complete ADC calibration immediately.
            regs[offset / 4] = data;
        }
        public ushort ReadWord(long offset) => (ushort)ReadDoubleWord(offset);
        public void WriteWord(long offset, ushort value) => WriteDoubleWord(offset, value);
        public void Convert(uint ldr, uint knob, uint lamp)
        {
            var inputs = new uint[18];
            inputs[2] = ldr;
            inputs[3] = knob;
            inputs[11] = lamp;
            if((regs[8/4] & 0x103) != 0x103) return;
            for(int i=0; i<=((regs[0x2C/4] >> 20) & 15); ++i)
            {
                regs[0x4C/4] = inputs[(Sequence >> (i*5)) & 31];
                Request.Blink();
            }
        }
    }

    public class SegCapture : ISPIPeripheral
    {
        private readonly byte[] recent = new byte[40];
        public int Count { get; private set; }
        public string Stream => System.BitConverter.ToString(recent).Replace("-", "");
        public byte Transmit(byte b)
        {
            recent[Count++ % recent.Length] = b;
            return 0;
        }
        public void FinishTransmission() { }
        public void Reset() { Count = 0; }
    }

    public class DisplayCapture : II2CPeripheral
    {
        public int Commands { get; private set; }
        public int Pages { get; private set; }
        public int Other { get; private set; }
        public void Reset() { Commands = Pages = Other = 0; }
        public byte[] Read(int count) => new byte[count];
        public void Write(byte[] data)
        {
            if(data.Length == 2 && data[0] == 0) Commands++;
            else if(data.Length == 129 && data[0] == 0x40) Pages++;
            else Other++;
        }
        public void FinishTransmission() { }
    }

    public class ConfigMemory : II2CPeripheral
    {
        private readonly byte[] contents = new byte[256];
        private byte address;
        public string Layout { get; private set; } = "";
        public int Pages { get; private set; }
        public int BytesRead { get; private set; }
        public string Memory => System.BitConverter.ToString(contents,0,10).Replace("-", "");
        public void Reset() { address = 0; Pages = BytesRead = 0; Layout = ""; }
        public byte[] Read(int count)
        {
            BytesRead += count;
            var answer = new byte[count];
            for(var i=0; i<count; i++) answer[i] = contents[address++];
            return answer;
        }
        public void Write(byte[] data)
        {
            if(data.Length==0) return;
            address=data[0];
            if(data.Length>1) { Pages++; Layout += address + "+" + (data.Length-1) + ","; }
            for(var i=1; i<data.Length; ++i) contents[address++] = data[i];
        }
        public void FinishTransmission() { }
    }
}
