"""Figures for the module facts: voltage range, current behaviour, supply dependence.

The numbers are the measured ones, copied from the logs by experiment id:
  * voltage range - E09 (one unit up to 35 V) and E45 second pass (both units, settled);
  * current - E12 recheck (resistor, 2-12 mA), E46 (DMM in the loop) and E11 (staircase);
  * supply dependence - E45 first part: a fixed 25 V input, supply swept down.

Nothing is smoothed or fitted away; the fitted line on the current plot is the one from
E46 and is drawn only to show what it implies at both ends of the scale.

Usage: python probe_facts_plots.py
"""

from __future__ import annotations

from pathlib import Path

IMAGES = Path(__file__).resolve().parent.parent / "images"

# (applied V, unit 1 V, unit 2 V) - E45 second pass only: both units, one session, settled
# references. E09 covers 31-35 V on one unit separately and agrees with these points.
VOLTAGE = (
    (12.00, 12.01, 11.99),
    (20.00, 20.04, 20.01),
    (30.00, 30.07, 30.00),
    (34.00, 34.08, 34.01),
    (36.00, 36.10, 36.02),
    (37.00, 37.10, 37.02),
    (38.00, 37.32, 37.73),
    (40.00, 37.32, 37.73),
    (60.00, 37.30, 37.73),
)

# (reference mA, module mA) - resistor series, then the DMM in the loop, then the staircase.
CURRENT = (
    (2.00, 0),
    (3.00, 7),
    (4.00, 8),
    (5.00, 9),
    (6.00, 10),
    (8.00, 13),
    (10.00, 14),
    (12.00, 16),
    (98.45, 103),
    (199.00, 202),
    (499.00, 498),
    (499.50, 500),
    (600.00, 598),
    (798.90, 794),
    (998.50, 990),
)

# (supply V, reading with 25 V applied) - E45 first part.
# (supply V, reading) with 25 V applied - E45 first part, and with 30 V applied - E47.
SUPPLY25 = (
    (12.0, 25.03),
    (9.0, 25.04),
    (8.0, 25.05),
    (7.0, 25.05),
    (6.5, 25.06),
    (6.0, 25.09),
    (5.5, 20.96),
    (5.2, 18.03),
    (5.0, 16.07),
)
SUPPLY30 = (
    (12.0, 30.05),
    (10.0, 30.05),
    (9.0, 30.06),
    (8.0, 30.04),
    (7.0, 30.07),
    (6.5, 30.08),
    (6.0, 25.89),
    (5.8, 23.96),
    (5.6, 22.01),
    (5.4, 20.07),
    (5.2, 18.12),
    (5.0, 16.17),
)

MODEL_SLOPE = 0.986
MODEL_OFFSET_MA = 5.8


def voltage_figure() -> Path:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    applied_one = [row[0] for row in VOLTAGE if row[1] is not None]
    read_one = [row[1] for row in VOLTAGE if row[1] is not None]
    applied_two = [row[0] for row in VOLTAGE if row[2] is not None]
    read_two = [row[2] for row in VOLTAGE if row[2] is not None]

    figure, (top, bottom) = plt.subplots(1, 2, figsize=(12, 5), constrained_layout=True)

    top.plot(applied_one, read_one, "o-", label="unit 1 (calibrated at 12 V)", linewidth=1.2, markersize=4)
    top.plot(applied_two, read_two, "s-", label="unit 2 (uncalibrated)", linewidth=1.2, markersize=4)
    top.plot((0, 60), (0, 60), "--", color="#888888", linewidth=0.9, label="ideal")
    top.axvline(30, color="#c00000", linestyle=":", linewidth=1.0)
    top.text(30.5, 5, "spec 30 V", color="#c00000", fontsize=9)
    top.axhline(37.30, color="#1f4e79", linestyle=":", linewidth=0.8)
    top.axhline(37.73, color="#a05000", linestyle=":", linewidth=0.8)
    top.set_title("Voltage: reading against the applied input")
    top.set_xlabel("applied, V")
    top.set_ylabel("module reading, V")
    top.grid(True, alpha=0.3)
    top.legend(fontsize=8, loc="upper left")

    # The deviation is shown only below the ceiling: above it the scale is irrelevant.
    linear_one = [(applied, value) for applied, value in zip(applied_one, read_one, strict=True) if applied <= 37]
    linear_two = [(applied, value) for applied, value in zip(applied_two, read_two, strict=True) if applied <= 37]
    bottom.plot(
        [point[0] for point in linear_one],
        [(value - applied) * 1000 for applied, value in linear_one],
        "o-", linewidth=1.2, markersize=4, color="#1f4e79", label="unit 1",
    )
    bottom.plot(
        [point[0] for point in linear_two],
        [(value - applied) * 1000 for applied, value in linear_two],
        "s-", linewidth=1.2, markersize=4, color="#a05000", label="unit 2",
    )
    bottom.axhspan(-10, 10, color="#999999", alpha=0.2, label="one count (±10 mV)")
    bottom.axhline(0, color="#555555", linewidth=0.8)
    bottom.axvline(30, color="#c00000", linestyle=":", linewidth=1.0)
    bottom.set_title("deviation below the ceiling: no early bend")
    bottom.set_xlabel("applied, V (linear part only)")
    bottom.set_ylabel("reading minus input, mV")
    bottom.grid(True, alpha=0.3)
    bottom.legend(fontsize=8, loc="upper left")

    path = IMAGES / "n4via02-voltage-range.png"
    figure.savefig(path, dpi=150)
    plt.close(figure)
    return path


def current_figure() -> Path:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    references = [row[0] for row in CURRENT]
    readings = [row[1] for row in CURRENT]
    errors = [(read - ref) / ref * 100.0 for ref, read in CURRENT]
    model = [MODEL_SLOPE * ref + MODEL_OFFSET_MA for ref in references]

    figure, (top, bottom) = plt.subplots(1, 2, figsize=(12, 5), constrained_layout=True)

    top.plot(references, readings, "o", label="measured", markersize=5)
    top.plot(references, [ref for ref in references], "--", color="#888888", linewidth=0.9, label="ideal")
    top.plot(references, model, "-", color="#a05000", linewidth=1.1,
             label=f"fit {MODEL_SLOPE:g}·I + {MODEL_OFFSET_MA:g} mA")
    top.axvspan(0, 2.2, color="#c00000", alpha=0.15, label="dead zone (reads 0)")
    top.set_xscale("log")
    top.set_xscale("log")
    top.set_yscale("symlog", linthresh=1)
    top.set_title("Current: reading against the reference")
    top.set_xlabel("reference current, mA (log)")
    top.set_ylabel("module reading, mA")
    top.grid(True, alpha=0.3, which="both")
    top.legend(fontsize=8, loc="upper left")

    absolute = [read - ref for ref, read in CURRENT]
    bottom.plot(references, absolute, "o-", linewidth=1.2, markersize=4, color="#1f4e79")
    bottom.axhline(0, color="#555555", linewidth=0.8)
    bottom.axvspan(0, 2.2, color="#c00000", alpha=0.15, label="dead zone (reads 0)")
    bottom.axhspan(-1, 1, color="#2e7d32", alpha=0.15, label="±1 % at 0,1 A")
    bottom.set_xscale("log")
    bottom.set_title("the same, as absolute error")
    bottom.set_xlabel("reference current, mA (log)")
    bottom.set_ylabel("reading minus reference, mA")
    bottom.grid(True, alpha=0.3, which="both")
    bottom.legend(fontsize=8, loc="lower left")

    path = IMAGES / "n4via02-current-error.png"
    figure.savefig(path, dpi=150)
    plt.close(figure)
    return path


def supply_figure() -> Path:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    figure, axes = plt.subplots(figsize=(8.5, 4.8), constrained_layout=True)
    axes.plot(
        [row[0] for row in SUPPLY25], [row[1] for row in SUPPLY25],
        "o-", linewidth=1.3, markersize=5, color="#1f4e79", label="input 25 V",
    )
    axes.plot(
        [row[0] for row in SUPPLY30], [row[1] for row in SUPPLY30],
        "s-", linewidth=1.3, markersize=5, color="#a05000", label="input 30 V",
    )
    axes.axhline(25.0, color="#1f4e79", linestyle="--", linewidth=0.8, alpha=0.6)
    axes.axhline(30.0, color="#a05000", linestyle="--", linewidth=0.8, alpha=0.6)
    axes.annotate(
        "knee moves up with the input\n(6.0 V for 25 V, 6.5 V for 30 V)",
        xy=(6.25, 27.5), xytext=(7.6, 17.0),
        arrowprops={"arrowstyle": "->", "color": "#333333"}, fontsize=9,
    )
    axes.annotate(
        "ceiling ~9.75 x (supply - 3.3)",
        xy=(5.2, 18.1), xytext=(6.6, 9.0),
        arrowprops={"arrowstyle": "->", "color": "#333333"}, fontsize=9,
    )
    axes.axvspan(8, 13, color="#2e7d32", alpha=0.08)
    axes.text(9.6, 13.0, "spec \u2265 8 V", color="#2e7d32", fontsize=9)
    axes.axvline(4.9, color="#c00000", linestyle=":", linewidth=1.1)
    axes.text(4.55, 24.0, "4.9 V:\nno answer", color="#c00000", fontsize=9)
    axes.set_title("Supply dependence: the same supply sweep for two input voltages")
    axes.set_xlabel("module supply, V")
    axes.set_ylabel("module reading, V")
    axes.set_xlim(4.4, 13.0)
    axes.set_ylim(0, 33)
    axes.grid(True, alpha=0.3)
    axes.legend(fontsize=8, loc="lower right")

    path = IMAGES / "n4via02-supply-dependence.png"
    figure.savefig(path, dpi=150)
    plt.close(figure)
    return path


def main() -> None:
    IMAGES.mkdir(exist_ok=True)
    for build in (voltage_figure, current_figure, supply_figure):
        print(build())


if __name__ == "__main__":
    main()
