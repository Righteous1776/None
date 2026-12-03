# Kettle controller — specification

A toy document set, used by `examples/bank.json` to show what a bank looks like.
Nothing here is real hardware.

1. The target temperature is **92 °C**, not 100. Tea, not pasta.
2. Heating stops when the probe reads 92 °C for **two consecutive samples**.
3. A boil-dry cutoff trips at **110 °C** and must **latch** until power is cycled.
4. The status LED blinks at **2 Hz** while heating, and is steady while holding.
5. The UI has exactly **one button**: short press starts, long press (**1.5 s**) cancels.
6. No network access. Firmware must fit in **32 KiB**.
