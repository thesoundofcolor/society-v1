#!/usr/bin/env python3
"""
Society V1 - interactive GUI
============================
Drag any of the society sliders and watch the influence network ripple.
Parameter sliders on the left (echo damping, echo count, ...) re-run your most
recent move live, so you can feel what each parameter does.

* Greyed-out sliders have no outgoing edges in the matrix yet: they can't be
  used as inputs (they still respond to the others).
* Drag a slider, release the mouse (or use the arrow keys) to apply the move.
* Bars to the right of each slider show change from the baseline.

Run:   python society_gui.py            (needs numpy + tkinter only)
       python society_gui.py --matrix "path/to/Influence Matrix.xlsx"
"""
import argparse
import tkinter as tk
from pathlib import Path
from tkinter import ttk, messagebox

import numpy as np

from society_engine import DEFAULT_MATRIX, DEMO_SHAPES, Engine, load_matrix

BAR_W, BAR_H, BAR_FULL = 90, 12, 0.25       # change bar canvas; +-0.25 fills a half
UP, DOWN = "#2f7fd1", "#e0832d"


class App:
    def __init__(self, root: tk.Tk, matrix: Path):
        self.root = root
        names, A = load_matrix(matrix)
        self.eng = Engine(names, A, alpha=0.5, shapes=dict(DEMO_SHAPES))
        self.n = self.eng.n
        self.pre_state = None          # state before the latest move (for live replay)
        self.last_move = None          # (moves, absolute)
        self._updating = False
        self._ready = False
        self._anim = None
        self._replay_job = None

        root.title("Society V1 - Social Calculator")
        left = ttk.Frame(root, padding=8)
        left.grid(row=0, column=0, sticky="ns")
        right = ttk.Frame(root, padding=8)
        right.grid(row=0, column=1, sticky="nsew")
        root.columnconfigure(1, weight=1)
        root.rowconfigure(0, weight=1)

        self._build_params(left)
        self._build_sliders(right)
        self.status = tk.StringVar(value="Drag a slider to move society.")
        ttk.Label(root, textvariable=self.status, relief="sunken", anchor="w",
                  padding=4).grid(row=1, column=0, columnspan=2, sticky="ew")
        self._show_state(self.eng.state)
        self._ready = True

    # ------------------------------------------------------------ parameters
    def _build_params(self, parent):
        ttk.Label(parent, text="Parameters", font=("", 11, "bold")).pack(anchor="w")
        self.pvars = {}
        # key, label, lo, hi, init, formatter
        specs = [
            ("alpha", "Echo damping  alpha", 0.05, 0.95, self.eng.alpha, lambda v: f"{v:.2f}"),
            ("gain", "Influence gain (all edges)", 0.25, 3.0, 1.0, lambda v: f"{v:.2f}x"),
            ("max_echoes", "Max echoes", 1, 20, self.eng.max_echoes, lambda v: f"{int(round(v))}"),
            ("null_exp", "Null threshold (10^x)", -6, -2, -4, lambda v: f"1e{int(round(v))}"),
            ("kappa", "Stress sensitivity  kappa", 1, 20, self.eng.kappa, lambda v: f"{v:.1f}"),
            ("anim_ms", "Echo animation (ms/step)", 0, 600, 180, lambda v: f"{int(v)}"),
        ]
        self.pfmt = {}
        for key, label, lo, hi, init, fmt in specs:
            row = ttk.Frame(parent)
            row.pack(fill="x", pady=(8, 0))
            ttk.Label(row, text=label).pack(side="left")
            val = ttk.Label(row, text=fmt(init), width=7, anchor="e")
            val.pack(side="right")
            sc = ttk.Scale(parent, from_=lo, to=hi, orient="horizontal", length=240,
                           command=lambda v, k=key: self._on_param(k, float(v)))
            sc.set(init)
            sc.pack(fill="x")
            self.pvars[key] = (sc, val)
            self.pfmt[key] = fmt
        self.alpha_note = ttk.Label(parent, foreground="#666", wraplength=250)
        self.alpha_note.pack(anchor="w", pady=(2, 0))
        self._refresh_alpha_limit()

        self.lock = tk.BooleanVar(value=True)
        self.nonlin = tk.BooleanVar(value=True)
        for var, text in ((self.lock, "Hold the slider I moved in place"),
                          (self.nonlin, "Use demo non-linear edges (tanh)")):
            ttk.Checkbutton(parent, text=text, variable=var,
                            command=self._on_toggle).pack(anchor="w", pady=(8, 0))

        btns = ttk.Frame(parent)
        btns.pack(fill="x", pady=12)
        ttk.Button(btns, text="Reset", command=self.reset).pack(side="left")
        ttk.Button(btns, text="Whitepaper: Crime -20%",
                   command=lambda: self.apply({"Crime": -0.20}, False)).pack(side="left", padx=6)

        ttk.Separator(parent).pack(fill="x", pady=4)
        ttk.Label(parent, text="Stress", font=("", 10, "bold")).pack(anchor="w")
        self.stress_bar = ttk.Progressbar(parent, maximum=100, length=240)
        self.stress_bar.pack(fill="x")
        self.stress_lbl = ttk.Label(parent, text="0.0")
        self.stress_lbl.pack(anchor="w")
        ttk.Label(parent, text="Top movers (last move)", font=("", 10, "bold")).pack(anchor="w", pady=(10, 0))
        self.movers = ttk.Label(parent, text="-", font=("Consolas", 9), justify="left")
        self.movers.pack(anchor="w")

    def _refresh_alpha_limit(self):
        limit = self.eng.stable_alpha_limit()
        hi = min(0.95, limit * 0.98)
        sc, _ = self.pvars["alpha"]
        sc.configure(to=hi)
        if self.eng.alpha > hi:
            self.eng.alpha = hi
            sc.set(hi)
            self.pvars["alpha"][1].config(text=f"{hi:.2f}")
        self.alpha_note.config(text=f"Stability: alpha must stay below {limit:.2f} "
                                    f"(matrix spectral radius {self.eng.rho:.2f} x gain).")

    def _on_param(self, key, v):
        if not self._ready:
            return
        sc, lbl = self.pvars[key]
        lbl.config(text=self.pfmt[key](v))
        e = self.eng
        if key == "alpha":
            e.alpha = v
        elif key == "gain":
            e.gain = v
            self._refresh_alpha_limit()
        elif key == "max_echoes":
            e.max_echoes = int(round(v))
        elif key == "null_exp":
            e.null_threshold = 10 ** int(round(v))
        elif key == "kappa":
            e.kappa = v
        if key != "anim_ms":
            self._schedule_replay()

    def _on_toggle(self):
        self.eng.shapes = dict(DEMO_SHAPES) if self.nonlin.get() else {}
        self.eng.build_edges()
        self._schedule_replay()

    # ----------------------------------------------------------- slider grid
    def _build_sliders(self, parent):
        ttk.Label(parent, text="Society  (grey = no outgoing edges yet, can't be moved)",
                  font=("", 11, "bold")).grid(row=0, column=0, columnspan=2, sticky="w")
        per_col = (self.n + 1) // 2
        self.scales, self.vlabels, self.bars = [], [], []
        for i, name in enumerate(self.eng.names):
            cell = ttk.Frame(parent)
            cell.grid(row=1 + i % per_col, column=i // per_col, sticky="w", padx=(0, 14), pady=1)
            inert = bool(self.eng.inert[i])
            ttk.Label(cell, text=name, width=17, foreground="#999" if inert else "").pack(side="left")
            sc = ttk.Scale(cell, from_=0.0, to=1.0, orient="horizontal", length=140,
                           command=lambda v, k=i: self._on_drag(k, float(v)))
            sc.pack(side="left")
            if inert:
                sc.state(["disabled"])
            else:
                sc.bind("<ButtonRelease-1>", lambda ev, k=i: self._on_release(k))
                sc.bind("<KeyRelease-Left>", lambda ev, k=i: self._on_release(k))
                sc.bind("<KeyRelease-Right>", lambda ev, k=i: self._on_release(k))
            vl = ttk.Label(cell, text="0.500", width=6, foreground="#999" if inert else "")
            vl.pack(side="left", padx=(4, 4))
            cv = tk.Canvas(cell, width=BAR_W, height=BAR_H, highlightthickness=0, bg="#f0f0f0")
            cv.pack(side="left")
            self.scales.append(sc); self.vlabels.append(vl); self.bars.append(cv)

    def _on_drag(self, i, v):
        if not self._updating:
            self.vlabels[i].config(text=f"{v:.3f}")

    def _on_release(self, i):
        self.apply({self.eng.names[i]: float(self.scales[i].get())}, absolute=True)

    # --------------------------------------------------------------- actions
    def apply(self, moves, absolute):
        self._cancel_anim()
        self.pre_state = self.eng.state.copy()
        self.last_move = (moves, absolute)
        res = self.eng.propagate(moves, absolute, lock_inputs=self.lock.get())
        self._summarise(res)
        steps = np.cumsum(np.array(res.echoes), axis=0) + res.before
        delay = int(self.pvars["anim_ms"][0].get())
        if delay <= 0 or len(steps) <= 1:
            self._show_state(self.eng.state)
        else:
            self._play(steps, 0, delay)

    def _play(self, steps, k, delay):
        self._show_state(steps[k])
        if k + 1 < len(steps):
            self._anim = self.root.after(delay, self._play, steps, k + 1, delay)
        else:
            self._anim = None
            self._show_state(self.eng.state)

    def _cancel_anim(self):
        if self._anim:
            self.root.after_cancel(self._anim)
            self._anim = None

    def _schedule_replay(self):
        if self._replay_job:
            self.root.after_cancel(self._replay_job)
        self._replay_job = self.root.after(120, self._replay)

    def _replay(self):
        """Re-run the latest move from its starting state with current parameters."""
        self._replay_job = None
        self._cancel_anim()
        if self.last_move is None:
            self._show_state(self.eng.state)        # kappa etc. still refresh stress
            return
        self.eng.state = self.pre_state.copy()
        res = self.eng.propagate(*self.last_move, lock_inputs=self.lock.get())
        self._summarise(res)
        self._show_state(self.eng.state)

    def reset(self):
        self._cancel_anim()
        self.eng.reset()
        self.last_move = self.pre_state = None
        self.movers.config(text="-")
        self.status.set("Reset to baseline.")
        self._show_state(self.eng.state)

    # --------------------------------------------------------------- display
    def _show_state(self, s):
        self._updating = True
        for i in range(self.n):
            sc = self.scales[i]
            if self.eng.inert[i]:                 # ttk ignores set() while disabled
                sc.state(["!disabled"]); sc.set(float(s[i])); sc.state(["disabled"])
            else:
                sc.set(float(s[i]))
            self.vlabels[i].config(text=f"{s[i]:.3f}")
            d = float(s[i] - self.eng.baseline[i])
            cv = self.bars[i]
            cv.delete("all")
            mid = BAR_W // 2
            w = int(min(1.0, abs(d) / BAR_FULL) * mid)
            if w:
                cv.create_rectangle(mid, 1, mid + w, BAR_H - 1, fill=UP, width=0) if d > 0 else \
                    cv.create_rectangle(mid - w, 1, mid, BAR_H - 1, fill=DOWN, width=0)
            cv.create_line(mid, 0, mid, BAR_H, fill="#888")
        self._updating = False
        st = self.eng.stress(s)
        self.stress_bar["value"] = st
        self.stress_lbl.config(text=f"{st:.1f} / 100")

    def _summarise(self, res):
        d = res.after - res.before
        moved = int(np.sum(np.abs(d) >= 5e-4))
        order = np.argsort(-np.abs(d))[:8]
        self.movers.config(text="\n".join(
            f"{self.eng.names[i][:17]:<18}{d[i]:+.3f}" for i in order if abs(d[i]) >= 5e-4) or "-")
        names = ", ".join(self.last_move[0]) if self.last_move else ""
        skip = f"  (skipped, no outgoing edges: {', '.join(res.skipped)})" if res.skipped else ""
        self.status.set(f"Moved {names}: {moved} sliders changed, {len(res.echoes)-1} echoes, "
                        f"alpha={self.eng.alpha:.2f}{skip}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--matrix", type=Path, default=DEFAULT_MATRIX)
    a = ap.parse_args()
    root = tk.Tk()
    if not a.matrix.exists():
        messagebox.showerror("Matrix not found", f"Couldn't find:\n{a.matrix}\n\n"
                             "Run with --matrix 'path/to/Influence Matrix.xlsx'")
        return
    App(root, a.matrix)
    root.mainloop()


if __name__ == "__main__":
    main()
