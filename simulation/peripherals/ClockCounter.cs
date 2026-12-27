// Focused STM32F1 RTC test double for PRL, CNT and configuration handshakes.
// Tick count derives from Renode virtual time, never from the host wall clock.
using Antmicro.Renode.Core;
using Antmicro.Renode.Peripherals.Bus;

namespace Antmicro.Renode.Peripherals.Timers
{
    public class ClockCounter : IWordPeripheral, IDoubleWordPeripheral, IKnownSize
    {
        public ClockCounter(IMachine machine)
        {
            this.machine = machine;
        }

        public long Size => 0x400;
        public uint Frequency { get; set; } = 32768;
        public uint Divider => reload + 1;
        public uint Counter => origin + (uint)((Now - epoch) * Frequency / (1000000UL * Divider));
        public uint Writes { get; private set; }

        public void Reset()
        {
            origin = reload = Writes = 0;
            config = false;
            epoch = Now;
        }

        public ushort ReadWord(long offset)
        {
            switch(offset)
            {
                case 0x04: return (ushort)(0x28 | (config ? 0x10 : 0)); // RSF and RTOFF ready
                case 0x08: return (ushort)(reload >> 16);
                case 0x0C: return (ushort)reload;
                case 0x18: return (ushort)(Counter >> 16);
                case 0x1C: return (ushort)Counter;
                default: return 0;
            }
        }

        public void WriteWord(long offset, ushort value)
        {
            if(offset == 4)
            {
                config = (value & 0x10) != 0;
                return;
            }
            if(!config) return;
            switch(offset)
            {
                case 0x08: reload = (reload & 0xFFFF) | ((uint)(value & 0xF) << 16); break;
                case 0x0C: reload = (reload & 0xF0000) | value; break;
                case 0x18: high = value; break;
                case 0x1C:
                    origin = ((uint)high << 16) | value;
                    epoch = Now;
                    Writes++;
                    break;
            }
        }

        public uint ReadDoubleWord(long offset) => ReadWord(offset);
        public void WriteDoubleWord(long offset, uint value) => WriteWord(offset, (ushort)value);
        private ulong Now => (ulong)machine.ElapsedVirtualTime.TimeElapsed.TotalMicroseconds;
        private readonly IMachine machine;
        private bool config;
        private uint origin, reload;
        private ushort high;
        private ulong epoch;
    }
}
