"""Generate N4DAC02 CH2 startup-dip plots for 2.5, 5 and 10 V."""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

SCRATCH = Path(r"D:\AI\HomeAssistantDev\.scratch")
OUT = Path(r"D:\AI\HomeAssistantDev\libraries\eletechsup-modbus-library\docs\n4dac02\images")

no_load_all = json.loads((SCRATCH / "n4dac02_e07_dip_plot_data.json").read_text(encoding="utf-8"))
load_all = json.loads((SCRATCH / "n4dac02_e07_dip_plot_load_5ms.json").read_text(encoding="utf-8"))


def find(entries: list[dict], setpoint: float, load: str, cycle: int | None = None):
    found = [e for e in entries if e["setpoint_v"] == setpoint and e["load"] == load]
    if cycle is not None:
        found = [e for e in found if e.get("cycle", 0) == cycle]
    return found[0]


def arrays(entry: dict):
    v = np.asarray(entry["voltage"], dtype=float)
    t = (entry["time_start"] + np.arange(len(v)) * entry["x_increment"]) * 1000.0
    return t, v


def plot_setpoint(setpoint: float, filename: str) -> None:
    no_load = find(no_load_all, setpoint, "no-load")
    loaded_candidates = [e for e in load_all if e["setpoint_v"] == setpoint and e["load"] == "20mA"]
    def deepest_dip(entry: dict) -> float:
        t, v = arrays(entry)
        reached = np.where(v > 0.8 * setpoint)[0]
        return float(v[reached[0]:].min()) if len(reached) else 999.0
    loaded = min(loaded_candidates, key=deepest_dip)
    t_nl, v_nl = arrays(no_load)
    t_ld, v_ld = arrays(loaded)

    fig, axes = plt.subplots(2, 1, figsize=(9.2, 6.2), sharey=True)
    fig.suptitle(f"N4DAC02, CH2: просадка при включении, уставка {setpoint:.1f} В (питание 24 В)", fontsize=13)
    for ax, t, v, label, color, xlim in (
        (axes[0], t_nl, v_nl, "Без нагрузки", "#1f77b4", (-5, 100)),
        (axes[1], t_ld, v_ld, "DL3031A, CC 20 мА", "#d62728", (-5, 20)),
    ):
        ax.plot(t, v, color=color, linewidth=1.6)
        ax.axhline(setpoint, color="#555555", linewidth=0.8, linestyle="--", label="уставка")
        ax.axvline(0, color="#888888", linewidth=0.7, linestyle=":")
        ax.set_xlim(*xlim)
        ax.set_ylim(0, max(1.12 * setpoint, 1.05 * float(max(v_nl.max(), v_ld.max()))))
        ax.set_xlabel("время от триггера 1 В, мс")
        ax.set_ylabel("напряжение на O2, В")
        ax.grid(True, color="#dddddd", linewidth=0.6)
        ax.set_title(label, loc="left", fontsize=11)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    target = OUT / filename
    fig.savefig(target, dpi=180)
    plt.close(fig)
    print(target)


OUT.mkdir(parents=True, exist_ok=True)
plot_setpoint(2.5, "n4dac02_e07_dip_2v5.png")
plot_setpoint(5.0, "n4dac02_e07_dip_5v.png")
plot_setpoint(10.0, "n4dac02_e07_dip_10v.png")
