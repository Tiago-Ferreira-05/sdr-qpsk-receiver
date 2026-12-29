"""Measure the bit error rate of ber_simulation.py and compare it with theory.

Each noise level runs twice: with the flowgraph as it is, and with a matched filter
(root-raised-cosine) added in front of the receiver. Run `python3 measure_ber.py`. It takes
a minute or two and writes docs/ber.png.
"""

import dataclasses
import math
import multiprocessing
import os
import pathlib
import time

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
from gnuradio import filter as gr_filter
from gnuradio.filter import firdes
from PyQt5 import Qt

import ber_simulation

OUTPUT_PATH = pathlib.Path(__file__).parent / "docs" / "ber.png"
NOISE_WITHOUT_FILTER = [0.15, 0.2, 0.3, 0.4, 0.5, 0.75, 1.0]
NOISE_WITH_FILTER = [0.4, 0.45, 0.5, 0.6, 0.75, 1.0]

BITS_PER_RUN = 1_500_000
MAX_RUN_S = 40
LOCK_S = 4      # time for the loops to lock before the noise is added
SETTLE_S = 1.5  # time to empty the buffers after the noise changes

BITS_PER_SYMBOL = 2
FILTER_SPAN_SYMBOLS = 11


@dataclasses.dataclass(frozen=True)
class Measurement:
    noise: float
    has_filter: bool
    eb_n0_db: float
    bits: int
    errors: int

    @property
    def ber(self) -> float:
        return self.errors / self.bits


def theoretical_ber(eb_n0_db: float) -> float:
    return 0.5 * math.erfc(math.sqrt(10 ** (eb_n0_db / 10)))


def add_matched_filter(flowgraph) -> None:
    """Insert the filter that matches the transmitted pulse, ahead of the gain control."""
    sps = flowgraph.get_sps()
    taps = firdes.root_raised_cosine(1, sps, 1, flowgraph.get_alpha(),
                                     FILTER_SPAN_SYMBOLS * sps)
    flowgraph.matched_filter = gr_filter.fir_filter_ccf(1, taps)
    flowgraph.disconnect(flowgraph.blocks_multiply_xx_0, flowgraph.analog_agc_xx_0)
    flowgraph.connect(flowgraph.blocks_multiply_xx_0, flowgraph.matched_filter,
                      flowgraph.analog_agc_xx_0)


def measure(noise: float, has_filter: bool) -> Measurement:
    """Run the flowgraph without a window and count bit errors at one noise level.

    A run stops after BITS_PER_RUN bits or MAX_RUN_S seconds, whichever comes first.
    """
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    app = Qt.QApplication(["measure_ber"])  # Qt needs this object to stay alive

    flowgraph = ber_simulation.ber_simulation()
    if has_filter:
        add_matched_filter(flowgraph)

    # The counter clears its totals after each printed report, so postpone the reports
    counter = flowgraph.epy_block_0
    counter.Ts = math.inf

    flowgraph.set_noise(0)
    flowgraph.start()
    time.sleep(LOCK_S)
    flowgraph.set_noise(noise)
    time.sleep(SETTLE_S)
    counter._acc_errs = counter._acc_n = 0

    deadline = time.monotonic() + MAX_RUN_S
    while counter._acc_n < BITS_PER_RUN and time.monotonic() < deadline:
        time.sleep(0.1)
    bits, errors = counter._acc_n, counter._acc_errs
    flowgraph.stop()
    flowgraph.wait()

    # The modulator output has unit power before it is scaled
    signal_power = abs(flowgraph.blocks_multiply_const_vxx_0.k()) ** 2
    energy_per_bit = signal_power * flowgraph.get_sps() / BITS_PER_SYMBOL
    eb_n0_db = 10 * math.log10(energy_per_bit / noise**2)
    del app
    return Measurement(noise, has_filter, eb_n0_db, bits, errors)


def plot(measurements: list[Measurement]) -> None:
    fig, ax = plt.subplots(figsize=(7.2, 4.4))
    eb_n0_db = np.linspace(0, 10.5, 200)
    ax.semilogy(eb_n0_db, [theoretical_ber(x) for x in eb_n0_db], color="#1c2530", lw=1.5,
                label="Theory")
    for has_filter, colour, marker, label in [
            (True, "#0b6e8f", "o", "With a matched filter"),
            (False, "#7a8794", "s", "Without a matched filter")]:
        points = sorted((m.eb_n0_db, m.ber) for m in measurements
                        if m.has_filter == has_filter and m.errors > 0)
        ax.plot(*zip(*points), marker, color=colour, ms=7, label=label)
    ax.set_xlim(0, 18.5)
    ax.set_ylim(1e-5, 1)
    ax.set_xlabel("Eb/N0 (dB)")
    ax.set_ylabel("Bit error rate")
    ax.grid(color="#dfe3e8", lw=0.7)
    ax.set_axisbelow(True)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, loc="lower right")
    fig.tight_layout()
    fig.savefig(OUTPUT_PATH, dpi=160)


def main() -> None:
    matplotlib.use("Agg")
    runs = ([(noise, False) for noise in NOISE_WITHOUT_FILTER]
            + [(noise, True) for noise in NOISE_WITH_FILTER])
    workers = max(1, min(len(runs), (os.cpu_count() or 2) // 2))

    # Qt allows one application per process, so every run gets a new one
    context = multiprocessing.get_context("spawn")
    with context.Pool(workers, maxtasksperchild=1) as pool:
        measurements = pool.starmap(measure, runs, chunksize=1)

    print("filter  noise  Eb/N0 (dB)  bits      errors   measured   theory")
    for m in measurements:
        print(f"{'yes' if m.has_filter else 'no':6}  {m.noise:<5}  {m.eb_n0_db:10.1f}  "
              f"{m.bits:<8}  {m.errors:<7}  {m.ber:.2e}   {theoretical_ber(m.eb_n0_db):.2e}")
    plot(measurements)
    print(f"Plot saved to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
