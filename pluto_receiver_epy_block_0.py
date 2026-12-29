import numpy as np, pmt, time
from gnuradio import gr

class blk(gr.basic_block):
    def __init__(self, sequence=[228,228,228,228]*64, win_len=1024, max_lag=128, preview=64, min_period_s=0.25):
        gr.basic_block.__init__(self, name="Error Count",in_sig=[np.uint8], out_sig=None)

        self.W  = int(win_len)
        self.L  = int(max_lag)
        self.P  = int(preview)
        self.Ts = float(min_period_s)
        
        self.sequence = sequence

        base = np.array(self.sequence, dtype=np.uint8)
        self.tx_ref_full = np.unpackbits(base, bitorder='big').astype(np.uint8)

        # Use the first W bits of the pattern as the reference window
        if self.W > len(self.tx_ref_full):
            raise ValueError(f"win_len cannot exceed {len(self.tx_ref_full)} for this fixed pattern")
        self.a = self.tx_ref_full[:self.W].copy()

        # RX buffer
        self.rx = np.empty(0, dtype=np.uint8)

        self._acc_errs = 0
        self._acc_n    = 0
        self._last_t   = time.time()

    def general_work(self, ins, outs):
        # Append new RX bits 
        x = ins[0]
        if len(x):
            self.rx = np.concatenate((self.rx, (x != 0).astype(np.uint8)))
            self.consume(0, len(x))

        while len(self.rx) >= self.W:
            b = self.rx[:self.W]

            # Cross-correlation
            if self.L > 0:
                A = (self.a.astype(np.int16) << 1) - 1
                B = (b.astype(np.int16) << 1) - 1
                best_lag, best_score, best_n = 0, -1 << 60, 0
                for lag in range(-self.L, self.L + 1):
                    if lag >= 0:
                        n = self.W - lag
                        if n <= 0: continue
                        score = int((A[:n] * B[lag:lag+n]).sum())
                    else:
                        n = self.W + lag
                        if n <= 0: continue
                        score = int((A[-lag:-lag+n] * B[:n]).sum())
                    if score > best_score:
                        best_score, best_lag, best_n = score, lag, n
                        
                # Compare over overlap at best lag
                if best_lag >= 0:
                    ref = self.a[:best_n]
                    rx  = b[best_lag:best_lag+best_n]
                else:
                    ref = self.a[-best_lag:-best_lag+best_n]
                    rx  = b[:best_n]
                n = best_n
            else:
                # No alignment search (or user placed a negative lag...)
                ref = self.a
                rx  = b
                n   = self.W
                best_lag = 0

	    # Count Errors
            errs = int(np.count_nonzero(ref ^ rx)) if n > 0 else 0

            # Accumulate
            self._acc_errs += errs
            self._acc_n    += n

            tnow = time.time()
            if (tnow - self._last_t) >= self.Ts:
                sa = "".join("1" if v else "0" for v in self.a[:self.P])
                sb = "".join("1" if v else "0" for v in b[:self.P])
                print(f"TX[{self.W}]: {sa}")
                print(f"RX[{self.W}]: {sb}")

                avg_ber = (self._acc_errs / float(self._acc_n)) if self._acc_n else 1.0
                print(f"Avg over {int(self._acc_n/self.W)} Windows:\n Total number of bits={self._acc_n}\n "
                      f"Errors={self._acc_errs}\n BER={avg_ber:.6g}\n Lag={best_lag}")
                print("-" * max(20, self.P))

                self._acc_errs = 0
                self._acc_n    = 0
                self._last_t   = tnow

            self.rx = self.rx[self.W:]

        return 0
