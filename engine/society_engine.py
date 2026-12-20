#!/usr/bin/env python3
"""
Society V1 - reference influence engine
========================================

A software implementation of the model in the Society V1 whitepaper, driven by
the real Influence Matrix in data/Influence_Matrix/.  Needs only numpy
(the .xlsx is read with the standard library).

Model (whitepaper section in brackets)
--------------------------------------
* State vector s in [0,1]^42, baseline s0                         [Mathematical Core]
* Influence formula   d s_i = sum_j f_ij(A_ij * d s_j)             [Mathematical Core]
    - A[i][j] = influence of slider j (column) on slider i (row).
    - OFF-diagonal cells are edges, passed through node functions f_ij
      (linear / tanh / sigmoid / relu / power), each normalised so f(+-1)=+-1.
    - DIAGONAL cells are the slider's own 1:1 self-influence (a -> a = +1.0).
      They set how much of a manual move the slider itself receives. They are
      not re-fed through the echoes (that would double-count the move).
* Only sliders that actually have outgoing edges can be used as inputs.
  A slider whose column is entirely zero is inert: moving it does nothing.
  (It can still *respond* to other sliders through its row.)
* Echo cascade        d s(k+1) = alpha * F(A,f) d s(k)             [Echo Function]
    1st-degree responses at full strength, then alpha, alpha^2, ... until the
    ripple falls under a null threshold.
* Stress  100 * (1 - exp(-(1/kappa) * sum w_i (s_i - s0_i)^2))      [Stress Function]
* gain: global multiplier on every edge weight (a tuning knob, default 1).

Usage
-----
    python society_engine.py                        # whitepaper scenario: Crime down 20%
    python society_engine.py -m Crime:-0.2 -m Taxes:+0.1
    python society_engine.py -s "Public Trust=0.8"  # absolute position
    python society_engine.py --repl                 # interactive text session
    python society_engine.py --plot echo.png        # ripple plot (needs matplotlib)
    python society_gui.py                           # sliders + parameter sliders (GUI)
"""
from __future__ import annotations

import argparse
import json
import re
import shlex
import sys
import zipfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

import numpy as np

# --------------------------------------------------------------------------
# Matrix loading (stdlib only - no openpyxl needed)
# --------------------------------------------------------------------------
DEFAULT_MATRIX = (Path(__file__).resolve().parent.parent
                  / "data" / "Influence_Matrix" / "Influence Matrix.xlsx")
_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_RNS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"


def _read_sheet(path: Path, sheet: str) -> Dict[Tuple[int, int], object]:
    """Return {(row, col): value} (1-based) for one worksheet of an .xlsx."""
    with zipfile.ZipFile(path) as z:
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        rid = next((s.get(_RNS + "id") for s in wb.iter(_NS + "sheet")
                    if s.get("name") == sheet), None)
        if rid is None:
            raise ValueError(f"Sheet {sheet!r} not found in {path.name}")
        rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        target = next(r.get("Target") for r in rels if r.get("Id") == rid).lstrip("/")
        if not target.startswith("xl/"):
            target = "xl/" + target
        shared: List[str] = []
        if "xl/sharedStrings.xml" in z.namelist():
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")):
                shared.append("".join(t.text or "" for t in si.iter(_NS + "t")))
        grid = {}
        for c in ET.fromstring(z.read(target)).iter(_NS + "c"):
            m = re.match(r"([A-Z]+)(\d+)", c.get("r"))
            col = 0
            for ch in m.group(1):
                col = col * 26 + ord(ch) - 64
            t, v = c.get("t"), c.find(_NS + "v")
            if t == "inlineStr":
                val = "".join(x.text or "" for x in c.iter(_NS + "t"))
            elif v is None or v.text is None:
                continue
            elif t == "s":
                val = shared[int(v.text)]
            elif t in ("str", "e", "b"):
                val = v.text
            else:
                val = float(v.text)
            grid[(int(m.group(2)), col)] = val
    return grid


def load_matrix(path: Path) -> Tuple[List[str], np.ndarray]:
    """Read the 'Influence Matrix' sheet -> (names, A) with A[i][j] = j -> i."""
    g = _read_sheet(Path(path), "Influence Matrix")
    n = 0
    while (1, n + 2) in g and g[(1, n + 2)] not in (None, ""):
        n += 1
    names = [str(g[(1, j + 2)]) for j in range(n)]
    A = np.zeros((n, n))
    for i in range(n):
        label = g.get((i + 2, 1))
        if label != names[i]:
            raise ValueError(f"Row {i+2} label {label!r} != column label {names[i]!r}")
        for j in range(n):
            v = g.get((i + 2, j + 2))
            A[i, j] = float(v) if isinstance(v, float) else 0.0
    return names, A


# --------------------------------------------------------------------------
# Node functions (edge shapes). Each maps a delta in [-1,1] -> [-1,1], g(+-1)=+-1
# --------------------------------------------------------------------------
def g_linear(x, **_):
    return x


def g_tanh(x, k=2.0, **_):                       # fast start, tapering off
    return np.tanh(k * x) / np.tanh(k)


def g_sigmoid(x, k=8.0, x0=0.5, **_):            # slow -> rapid -> slow around x0
    s = lambda z: 1.0 / (1.0 + np.exp(-z))
    lo, hi = s(-k * x0), s(k * (1.0 - x0))
    return np.sign(x) * (s(k * (np.abs(x) - x0)) - lo) / (hi - lo)


def g_relu(x, side="pos", **_):                  # one-sided response
    return np.maximum(0.0, x) if side == "pos" else np.minimum(0.0, x)


def g_power(x, p=1.5, **_):                      # p>1 accelerating, p<1 diminishing
    return np.sign(x) * np.abs(x) ** p


SHAPES: Dict[str, Callable] = {
    "linear": g_linear, "tanh": g_tanh, "sigmoid": g_sigmoid,
    "relu": g_relu, "power": g_power,
}

# The matrix doesn't assign shapes to edges yet, so every edge is linear unless
# overridden. These two come from the whitepaper / Prototype.5 GUI and only
# demonstrate non-linear edges. Replace via --shapes file.json.
DEMO_SHAPES = {
    ("Crime", "Corruption"): ("tanh", {"k": 2.0}),           # "strongly, then tapering off"
    ("Corruption", "Public Trust"): ("tanh", {"k": 2.5}),    # Prototype.5 default edge
}


# --------------------------------------------------------------------------
# Engine
# --------------------------------------------------------------------------
@dataclass
class Result:
    before: np.ndarray
    after: np.ndarray
    echoes: List[np.ndarray]                     # realised delta per echo (0 = input)
    skipped: List[str] = field(default_factory=list)   # inputs ignored (inert)


@dataclass
class Engine:
    names: List[str]
    A: np.ndarray
    alpha: float = 0.5
    gain: float = 1.0
    max_echoes: int = 12
    null_threshold: float = 1e-4
    kappa: float = 5.0
    baseline: Optional[np.ndarray] = None
    weights: Optional[np.ndarray] = None
    shapes: Dict[Tuple[str, str], Tuple[str, dict]] = field(default_factory=dict)

    def __post_init__(self):
        self.n = len(self.names)
        self.idx = {n: i for i, n in enumerate(self.names)}
        A = np.asarray(self.A, float)
        self.self_gain = np.diag(A).copy()       # a -> a weights (1:1 = +1.0)
        self.A = A.copy()
        np.fill_diagonal(self.A, 0.0)            # edges only
        self.inert = ~(self.A != 0).any(axis=0)  # no outgoing edge -> can't be an input
        self.rho = float(max(abs(np.linalg.eigvals(self.A)))) if self.n else 0.0
        self.baseline = np.full(self.n, 0.5) if self.baseline is None else self.baseline
        self.state = self.baseline.copy()
        self.build_edges()
        if self.alpha >= self.stable_alpha_limit():
            raise ValueError(f"alpha={self.alpha} >= stability limit "
                             f"{self.stable_alpha_limit():.3f} (gain={self.gain})")

    def stable_alpha_limit(self, gain: Optional[float] = None) -> float:
        """alpha below this keeps the linear echo series convergent."""
        g = self.gain if gain is None else gain
        return float("inf") if g * self.rho == 0 else 1.0 / (g * self.rho)

    def build_edges(self):
        """Split edges into a fast linear matrix and a list of shaped edges."""
        self.A_lin = self.A.copy()
        self.shaped = []                          # (i, j, weight, fn, params)
        for (src, dst), (shape, params) in self.shapes.items():
            i, j = self.idx[dst], self.idx[src]
            if self.A[i, j] != 0 and shape != "linear":
                self.shaped.append((i, j, self.A[i, j], SHAPES[shape], params))
                self.A_lin[i, j] = 0.0

    def influence(self, delta: np.ndarray) -> np.ndarray:
        """F(A,f) d : one hop of the influence formula."""
        out = self.A_lin @ delta
        for i, j, w, fn, p in self.shaped:
            if delta[j] != 0.0:
                out[i] += w * float(fn(np.clip(delta[j], -1, 1), **p))
        return self.gain * out

    def propagate(self, moves: Dict[str, float], absolute: bool = False,
                  lock_inputs: bool = True) -> Result:
        """Apply slider move(s) and run the echo cascade, updating self.state.

        moves        {slider: delta} (or target position if absolute=True)
        lock_inputs  hold the sliders you moved in place (a hand on the slider)
        Sliders with no outgoing edges are skipped (reported in Result.skipped).
        """
        before = self.state.copy()
        s = self.state.copy()
        d0 = np.zeros(self.n)
        skipped = []
        for name, v in moves.items():
            i = self.idx[name]
            if self.inert[i]:
                skipped.append(name)
                continue
            want = np.clip(v if absolute else s[i] + v, 0.0, 1.0) - s[i]
            tgt = np.clip(s[i] + self.self_gain[i] * want, 0.0, 1.0)   # a -> a weight
            d0[i] = tgt - s[i]
            s[i] = tgt
        if not d0.any():
            return Result(before, before.copy(), [d0], skipped)
        locked = (d0 != 0) if lock_inputs else np.zeros(self.n, bool)

        echoes, prev, scale = [d0], d0, 1.0
        for _ in range(int(self.max_echoes)):
            raw = scale * self.influence(prev)            # 1st degree: scale = 1
            raw[locked] = 0.0
            new = np.clip(s + raw, 0.0, 1.0)
            realised = new - s                            # clipping at rails counts
            s = new
            echoes.append(realised)
            if np.max(np.abs(realised)) < self.null_threshold:
                break
            prev, scale = realised, self.alpha            # next hop is alpha-damped
        self.state = s
        return Result(before, s.copy(), echoes, skipped)

    def stress(self, s: Optional[np.ndarray] = None) -> float:
        s = self.state if s is None else s
        w = np.ones(self.n) if self.weights is None else self.weights
        c = float(np.sum(w * (s - self.baseline) ** 2))
        return 100.0 * (1.0 - np.exp(-c / self.kappa))

    def reset(self):
        self.state = self.baseline.copy()


# --------------------------------------------------------------------------
# Text presentation / CLI
# --------------------------------------------------------------------------
def bar(delta: float, scale: float = 0.2, width: int = 14) -> str:
    n = min(width, int(round(abs(delta) / scale * width)))
    return "#" * n if delta > 0 else ("=" * n).rjust(width)


def report(eng: Engine, res: Result, top: int = 14):
    if res.skipped:
        print(f"Skipped (no outgoing edges in the matrix yet): {', '.join(res.skipped)}")
    d = res.after - res.before
    if not np.any(np.abs(d) >= 5e-4):
        print("Nothing moved.")
        return
    order = np.argsort(-np.abs(d))
    print(f"\n{'Slider':<20}{'before':>7}{'after':>7}{'change':>8}   (= down | # up)")
    print("-" * 62)
    for i in order[:top]:
        if abs(d[i]) < 5e-4:
            break
        print(f"{eng.names[i]:<20}{res.before[i]:>7.3f}{res.after[i]:>7.3f}{d[i]:>+8.3f}   "
              f"{bar(d[i]) if d[i] < 0 else ' ' * 14 + bar(d[i])}")
    moved = int(np.sum(np.abs(d) >= 5e-4))
    mags = [np.max(np.abs(e)) for e in res.echoes]
    print("-" * 62)
    print(f"{moved} of {eng.n} sliders moved | echoes run: {len(res.echoes)-1} "
          f"(peak change per echo: {', '.join(f'{m:.3f}' for m in mags[:7])}"
          f"{' ...' if len(mags) > 7 else ''})")
    print(f"Stress: {eng.stress(res.before):.1f} -> {eng.stress():.1f}   [alpha={eng.alpha}]")


def parse_move(tok: str) -> Tuple[str, float]:
    sep = ":" if ":" in tok else "="
    name, val = tok.rsplit(sep, 1)
    return name.strip(), float(val)


def check_matrix(names, A):
    """Report matrix completeness and anything outside the 'Extreme' band (|w| <= 0.40)."""
    B = np.asarray(A, float).copy()
    diag = np.diag(B).copy()
    np.fill_diagonal(B, 0)
    inert = [names[j] for j in range(len(names)) if not B[:, j].any()]
    if inert:
        print(f"  note: {len(inert)} sliders have no outgoing edges yet (empty matrix columns); "
              f"they are disabled as inputs:\n        {', '.join(inert)}")
    for j, d in enumerate(diag):
        if d != 1.0:
            print(f"  note: self-influence {names[j]} -> {names[j]} = {d:+.2f} (expected +1.00)")
    for i in range(len(names)):
        for j in range(len(names)):
            if i != j and abs(B[i, j]) > 0.40:
                print(f"  note: {names[j]} -> {names[i]} = {B[i, j]:+.2f} "
                      f"(above the 0.40 'Extreme' band in notes/how strong is the influence.txt)")


def load_shapes(path: Path) -> Dict[Tuple[str, str], Tuple[str, dict]]:
    return {(e["src"], e["dst"]): (e["shape"], e.get("params", {}))
            for e in json.loads(Path(path).read_text())}


def plot_echoes(eng: Engine, res: Result, path: str, top: int = 8):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    H = np.cumsum(np.array(res.echoes), axis=0) + res.before
    d = res.after - res.before
    order = np.argsort(-np.abs(d))[:top]
    fig, ax = plt.subplots(figsize=(8, 4.5))
    for i in order:
        ax.plot(range(len(H)), H[:, i] - res.before[i], marker="o", ms=3, label=eng.names[i])
    ax.axhline(0, color="gray", lw=0.6)
    ax.set_xlabel("echo"); ax.set_ylabel("change from start")
    ax.set_title("Society V1 - ripple settling after slider move")
    ax.legend(fontsize=7, ncol=2); ax.grid(alpha=0.3); fig.tight_layout()
    fig.savefig(path, dpi=140)
    print(f"Saved plot -> {path}")


def repl(eng: Engine):
    print("Commands: move <slider> <delta> | set <slider> <0..1> | top <n> | state | reset | list | quit")
    print('Quote names with spaces:  move "Public Trust" 0.1')
    last = None
    while True:
        try:
            parts = shlex.split(input("\nsociety> "))
        except (EOFError, KeyboardInterrupt):
            break
        if not parts:
            continue
        cmd, args = parts[0].lower(), parts[1:]
        try:
            if cmd in ("quit", "exit", "q"):
                break
            elif cmd == "list":
                print(", ".join(n + ("*" if eng.inert[i] else "") for i, n in enumerate(eng.names)))
                print("(* = no outgoing edges yet, can't be moved)")
            elif cmd == "reset":
                eng.reset(); print("Reset to baseline.")
            elif cmd == "state":
                print(f"Stress {eng.stress():.1f}")
                for i in np.argsort(-np.abs(eng.state - eng.baseline))[:12]:
                    print(f"  {eng.names[i]:<20}{eng.state[i]:.3f}  ({eng.state[i]-eng.baseline[i]:+.3f})")
            elif cmd in ("move", "set"):
                last = eng.propagate({args[0]: float(args[1])}, absolute=(cmd == "set"))
                report(eng, last)
            elif cmd == "top" and last:
                report(eng, last, top=int(args[0]))
            else:
                print("?")
        except KeyError as e:
            print(f"Unknown slider {e}. Type 'list'.")
        except (IndexError, ValueError) as e:
            print(f"Bad input: {e}")


def main():
    ap = argparse.ArgumentParser(description="Society V1 reference engine")
    ap.add_argument("--matrix", type=Path, default=DEFAULT_MATRIX)
    ap.add_argument("-m", "--move", action="append", default=[], metavar="SLIDER:DELTA")
    ap.add_argument("-s", "--set", action="append", default=[], metavar="SLIDER=VALUE")
    ap.add_argument("--alpha", type=float, default=0.5, help="echo damping, 0<a<1 (default 0.5)")
    ap.add_argument("--gain", type=float, default=1.0, help="global edge-weight multiplier")
    ap.add_argument("--echoes", type=int, default=12, help="max echoes (default 12)")
    ap.add_argument("--shapes", type=Path, help="JSON: [{src,dst,shape,params}, ...]")
    ap.add_argument("--linear", action="store_true", help="ignore demo non-linear edges")
    ap.add_argument("--repl", action="store_true")
    ap.add_argument("--plot", metavar="PNG")
    a = ap.parse_args()

    if not a.matrix.exists():
        sys.exit(f"Matrix not found: {a.matrix}\nPass --matrix 'path/to/Influence Matrix.xlsx'")
    names, A = load_matrix(a.matrix)
    print(f"Loaded {len(names)} sliders, {int(np.count_nonzero(A) - len(names))} directed edges "
          f"from {a.matrix.name}")
    check_matrix(names, A)

    shapes = {} if a.linear else dict(DEMO_SHAPES)
    if a.shapes:
        shapes.update(load_shapes(a.shapes))
    eng = Engine(names, A, alpha=a.alpha, gain=a.gain, max_echoes=a.echoes, shapes=shapes)

    if a.repl:
        return repl(eng)

    res = None
    if a.move:
        res = eng.propagate(dict(parse_move(t) for t in a.move))
    if a.set:
        res = eng.propagate(dict(parse_move(t) for t in a.set), absolute=True)
    if res is None:                                   # whitepaper "Example Scenario"
        print('\nScenario (whitepaper): the "Crime" slider is moved down by 20%')
        res = eng.propagate({"Crime": -0.20})
    report(eng, res)
    if a.plot:
        plot_echoes(eng, res, a.plot)


if __name__ == "__main__":
    main()
