// Digital timing fixture. No analog, acoustic, temperature or power model.
using Antmicro.Renode.Core;
using Antmicro.Renode.Time;


namespace Antmicro.Renode.Peripherals.Sensors
{
    public class DeskUltrasonic : IGPIOReceiver, IPeripheral
    {
        public DeskUltrasonic(IMachine machine)
        {
            this.machine = machine;
            Echo = new GPIO();
        }

        public void Reset()
        {
            Echo.Unset();
            armed = false;
            Triggers = 0;
            ShortTriggers = 0;
            MinTriggerUs = uint.MaxValue;
            MaxTriggerUs = 0;
        }

        public void OnGPIO(int number, bool value)
        {
            if(value)
            {
                startUs = (ulong)machine.ElapsedVirtualTime.TimeElapsed.TotalMicroseconds;
                armed = true;
                return;
            }
            if(!armed) return;
            armed = false;
            var highUs = (uint)((ulong)machine.ElapsedVirtualTime.TimeElapsed.TotalMicroseconds - startUs);
            MinTriggerUs = System.Math.Min(MinTriggerUs, highUs);
            MaxTriggerUs = System.Math.Max(MaxTriggerUs, highUs);
            if(highUs < 10)
            {
                ++ShortTriggers;
                return;
            }
            ++Triggers;
            if(DistanceCm == 0) return;
            // Snapshot the commanded round-trip time at the falling trigger edge.
            // 300 us is the bench response delay, not a measured device parameter.
            var width = 58UL * DistanceCm;
            machine.ScheduleAction(TimeInterval.FromMicroseconds(300), _ => Echo.Set());
            machine.ScheduleAction(TimeInterval.FromMicroseconds(300 + width), _ => Echo.Unset());
        }

        public uint DistanceCm { get; set; } = 55;
        public int Triggers { get; private set; }
        public GPIO Echo { get; private set; }
        public int ShortTriggers { get; private set; }
        public uint MinTriggerUs { get; private set; } = uint.MaxValue;
        public uint MaxTriggerUs { get; private set; }
        private ulong startUs;
        private bool armed;
        private readonly IMachine machine;
    }
}