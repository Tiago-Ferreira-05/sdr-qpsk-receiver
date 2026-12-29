# QPSK radio receiver

We built a QPSK receiver in GNU Radio and used it to lock onto a signal sent over the air by an ADALM-Pluto radio. We also measured its bit error rate in simulation.

![Three constellations of the received signal: two blurred rings, then one ring, then four separate points](docs/constellations.png)

*The Pluto signal at three points in our receiver. The images are screenshots from our lab session.*

QPSK sends two bits at a time by choosing one of four phases, so a working receiver should show four separate points. The receiver does not know when each symbol starts or the exact frequency and phase of the transmitter, and it has to recover both from the signal:

1. **Timing recovery** (Symbol Sync) finds the right moment to sample each symbol. The two rings become one. It is still a ring because the constellation keeps rotating.
2. **Carrier recovery** (Costas loop) removes the remaining frequency and phase error. The rotation stops and the four points appear.

Course project by André Branco, Ricardo Rocha and Tiago Ferreira (Telecommunications, Instituto Superior Técnico, 2025/26). The full report, in Portuguese, is in [report.pdf](report.pdf).

## Walking away from the transmitter

![Constellations after the Costas loop at three distances: tight points, spread points, and no visible points](docs/distance.png)

We carried the receiver away from the Pluto and looked at the output again. At a medium distance the points spread out but stay separate. Far away, the signal is too weak, the loops lose lock and the four points disappear.

## Bit error rate

![Bit error rate against Eb/N0. With a matched filter the results follow the theoretical curve; without it, the error rate is much higher](docs/ber.png)

The simulation sends a known sequence through a noisy channel and counts the wrong bits. We ran it with and without a matched filter, which is shaped like the transmitted pulse and removes most of the noise. With the filter, the results follow the theoretical QPSK curve. Without it, the receiver needs about 10 dB more signal for the same error rate.

`ber_simulation` runs without the filter, and `measure_ber.py` adds it for the comparison.

Use this plot instead of the one in the report, which converts the noise setting to Eb/N0 with a formula that is missing a square.

## Limits

- We locked onto the Pluto signal but did not decode its message.
- The live receiver has no matched filter either, so its range could probably be improved.
- The error count that `pluto_receiver` prints is only valid if the transmitter sends our test sequence.

## Run it

You need GNU Radio 3.10. The simulations need no radio hardware:

```bash
python3 ber_simulation.py   # live plots, with sliders for the noise and the loops
python3 measure_ber.py      # repeats the bit error rate measurement and its plot
```

| Flowgraph | What it does |
|---|---|
| `pluto_receiver` | Receives the Pluto signal at 145 MHz. Needs an RTL-SDR and the `gr-osmosdr` package |
| `ber_simulation` | Simulates the transmitter, the channel and the receiver, and counts bit errors |
| `symbol_sync` | Simulates timing and carrier recovery on random data |
| `eye_diagram` | Shows the eye diagram before and after the matched filter |

Each flowgraph has a `.grc` file, which opens in GNU Radio Companion, and the Python file generated from it.

The course staff provided the lab guide and a starting flowgraph for the error rate simulation. The error counter in the `*_epy_block_0.py` files is theirs, unchanged.
