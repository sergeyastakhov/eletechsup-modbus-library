# N4DAC02 bench probes

These are the raw scripts used for the first live N4DAC02 session on 2026-12-27. They talk
directly to the module on COM6 and use the workspace `lab-bench` drivers for DP832, APPA 109N
and DL3031A. They do not import Home Assistant or the Eletechsup library.

The scripts were run from the workspace against the library's `.scratch` data directory; the
initial values and the results are recorded in [`../RESEARCH-LOG.md`](../RESEARCH-LOG.md). The
main probe groups are:

- `n4dac02_e01.py`, `n4dac02_e02_scan.py` — first contact, register map and function codes;
- `n4dac02_e03_*.py`, `n4dac02_e05_*.py` — output writes, clamping and accuracy;
- `n4dac02_e09_*.py` — coefficient effect and persistence, FC16 checks;
- `n4dac02_e10_*.py`, `n4dac02_e11_speed.py`, `n4dac02_e12_reset.py` — address, speed and reset;
- `n4dac02_e13_*.py`, `n4dac02_e14_long.py` — electronic-load and long-run measurements;
- `n4dac02_e16_*.py` — supply sweeps and boundary measurements.

Before powering the module, check that `VIN`/`GND` are correct and that the default line is
9600 8N1; the raw probes use `COM6`. The load is one channel, so CH1 and CH2 are loaded sequentially.
The APPA must be moved to the measured output channel (`O1` or `O2`); its mode is manual and must be
`V DC`. The scripts write JSON/log files under `.scratch/` with `n4dac02_` names.
