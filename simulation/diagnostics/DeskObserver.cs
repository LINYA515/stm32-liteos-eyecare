using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Antmicro.Renode.Core;
using Antmicro.Renode.Core.CAN;
using Antmicro.Renode.Peripherals.Bus;
using Antmicro.Renode.Peripherals.CAN;
using Antmicro.Renode.Peripherals.Timers;

namespace Antmicro.Renode.Peripherals.Sensors
{
    internal static class Trace
    {
        private static readonly string Path = Environment.GetEnvironmentVariable("EYECARE_EVENTS");
        public static void Write(IMachine machine, string line)
        {
            if(string.IsNullOrEmpty(Path)) return;
            var ms = (ulong)machine.ElapsedVirtualTime.TimeElapsed.TotalMicroseconds / 1000;
            File.AppendAllText(Path, line + " ms=" + ms + "\n");
        }
    }

    // Tie the actual Renode IWDG counter's expiry to RCC_CSR.IWDGRSTF.
    // This observer does not advance time, stop the kernel or trigger a reset.
    public class DeskObserver : IDoubleWordPeripheral, IKnownSize, ICAN
    {
        public DeskObserver(IMachine machine, STM32_IndependentWatchdog watchdog)
        {
            this.machine = machine;
            var entry = machine.ClockSource.GetAllClockEntries().Single(e => e.Owner == watchdog);
            var timer = (LimitTimer)entry.Handler.Target;
            timer.LimitReached += () => {
                expired = true;
                Trace.Write(machine, "[TIMEOUT] iwdg=1");
            };
            machine.SystemBus.SetHookBeforePeripheralWrite<uint>(watchdog, ObserveKey, null);
        }

        // Independent CANHub endpoint. Payload comes only from the received frame.
        public void OnFrameReceived(CANMessageFrame frame)
        {
            if(frame.Id != 0x321 || frame.ExtendedFormat || frame.RemoteFrame ||
               frame.FDFormat || frame.Data.Length != 4) return;
            var data = frame.Data;
            var payload = (uint)(data[0] | data[1] << 8 | data[2] << 16 | data[3] << 24);
            Received++;
            Trace.Write(machine, $"[RX] seq={Received} id={frame.Id} dlc={data.Length} event={payload}");
        }

        public event Action<CANMessageFrame> FrameSent { add {} remove {} }
        public uint Received { get; private set; }

        public long Size => 4;
        public uint ReadDoubleWord(long offset) => flags | 3U; // LSI on and ready
        public void WriteDoubleWord(long offset, uint value)
        {
            if((value & (1U << 24)) != 0) flags = 0; // RMVF
        }

        public void Reset()
        {
            flags = expired ? (1U << 29) : 0;
            Trace.Write(machine, "[REBOOT] iwdg=" + (expired ? 1 : 0));
            armed = expired = false;
            feeds = Received = 0;
        }

        private uint ObserveKey(uint key, long offset)
        {
            if(offset != 0) return key;
            if(key == 0xCCCC)
            {
                armed = true;
                // C startup has initialized RAM by this point. Authorize the
                // one-shot test only inside this simulation platform.
                IEnumerable<ulong> addresses;
                if(machine.SystemBus.TryGetAllSymbolAddresses("g_testMode", out addresses, null))
                    machine.SystemBus.WriteDoubleWord(addresses.Single(), 0x45435453);
            }
            if(key == 0xAAAA && armed)
            {
                feeds++;
                Trace.Write(machine, $"[FEED] n={feeds}");
            }
            return key;
        }

        private readonly IMachine machine;
        private bool expired, armed;
        private uint flags, feeds;
    }
}
