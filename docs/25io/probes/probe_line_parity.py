"""Robust parity test: restore from odd, then test codes above 2."""

from __future__ import annotations

import sys
import time

sys.path.insert(0, r"D:\AI\HomeAssistantDev\.scratch")
sys.path.insert(0, r"D:\AI\HomeAssistantDev\.agents\skills\lab-bench\scripts")

import io25_lib as io25  # noqa: E402
from drivers.dp800 import Dp800  # noqa: E402

PSU = "TCPIP0::192.168.1.90::5555::SOCKET"
CHANNEL = 2
PARITY = 0x00FF


def power_cycle() -> None:
    """Off 3 s, on and settle."""
    with Dp800(PSU, "DP832") as psu:
        psu.clear_protection(CHANNEL)
        psu.set_ocp(CHANNEL, 1.0)
        psu.output(CHANNEL, False)
        time.sleep(3.0)
        try:
            psu.output(CHANNEL, True)
        except Exception as exc:  # noqa: BLE001 - retried after clearing
            print("  power on failed:", exc)
            psu.clear_protection(CHANNEL)
            psu.output(CHANNEL, True)
        time.sleep(2.5)


def restore_zero() -> None:
    """Write parity 0 with whatever parity answers, then power-cycle."""
    hits = io25.probe_parity()
    print("  current parities:", hits)
    if not hits:
        return
    port = io25.Port(9600, hits[0][0], int(hits[0][1]))
    print("  write 0:", port.write_register(PARITY, 0))
    port.close()
    power_cycle()


def main() -> int:
    hits = io25.probe_parity()
    print("initial parities:", hits)
    if hits and hits[0] != "N1":
        restore_zero()
        print("  after restore:", io25.probe_parity())

    for code in (3, 10, 255):
        port = io25.Port(9600, "N")
        print(f"write {code} from N:", port.write_register(PARITY, code))
        port.close()
        power_cycle()
        print(f"  code {code} -> parities:", io25.probe_parity())
        restore_zero()
        print("  parities:", io25.probe_parity())
    return 0


if __name__ == "__main__":
    sys.exit(main())
