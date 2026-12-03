# Instrument drivers

Thin Python wrappers around the lab instruments, imported by the acquisition scripts as `from devices.<module> import <Class>`.

| Module | Instrument | Interface |
|---|---|---|
| `RTP164.py` | Rohde & Schwarz oscilloscope | `RsInstrument` over TCP/IP (VISA resource string set in the constructor) |
| `DiodeMeasurement.py` | SiPM bias supply (diode measurement control) | JSON over network socket |
| `PILAS.py` | PiLAS picosecond laser | TCP socket (port 6340) |
| `Corvus.py`, `Corvus_VENUS.py` | Corvus XYZ stage controller | Serial (VENUS command language) |
| `PM100.py` | Thorlabs PM100 power meter | `pyvisa` / `ThorlabsPM100` |

These only work on the lab network. IP addresses and file paths on the oscilloscope are hard-coded for the MBI setup and have to be adapted for another setup.
