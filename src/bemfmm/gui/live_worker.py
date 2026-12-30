"""
Process behind the live E-field, see live_field.py for the other end. Every
line on stdin is json: a move with the coils and the precision, or word that
the last field was drawn, which is when the next one may overwrite its file.
Lines on stdout that start with PREFIX are for the gui
"""

import json
import sys
from threading import Condition, Thread
from time import perf_counter

import numpy as np

from bemfmm.coils import Coil
from bemfmm.solvers.live import PRECISIONS, LiveTMS
from bemfmm.solvers.tms import TMSOptions

PREFIX = "@live "
MODEL_ARRAYS = ("P", "t", "normals", "condin", "condout")

# a coil on the move gets its next position once the field of this one is about
# this good, more waits until no move came for PAUSE seconds
MOVING_RESIDUAL = 0.1
PAUSE = 0.1
# the same before the facet averages, which take long and cannot be stopped
REST = 0.5
# for one position, as in the full solve
MAX_STEPS = TMSOptions.iter


class Inbox:
    """The newest move not started yet, read on a thread of its own"""

    def __init__(self, lines):
        self.changed = Condition()
        self.move = None
        self.drawn = True
        self.closed = False
        Thread(target=self.read, args=(lines,), daemon=True).start()

    def read(self, lines):
        for line in lines:
            message = json.loads(line)
            with self.changed:
                if "drawn" in message:
                    self.drawn = True
                else:
                    self.move = message
                self.changed.notify()
        with self.changed:
            self.closed = True
            self.changed.notify()

    def interrupted(self):
        return self.move is not None or self.closed

    def wait_interrupted(self, seconds=None):
        with self.changed:
            return self.changed.wait_for(self.interrupted, seconds)

    def wait_drawn(self):
        # False when another move came first
        with self.changed:
            self.changed.wait_for(lambda: self.drawn or self.interrupted())
            return self.drawn and not self.interrupted()

    def take(self):
        # None when the gui is gone
        self.wait_interrupted()
        with self.changed:
            move, self.move = self.move, None
            return None if self.closed else move


class Coils:
    """Coils from their dictionaries, the wire of each kind is made once"""

    def __init__(self):
        self.kinds = {}

    def __call__(self, stored):
        out = []
        for i, d in enumerate(stored):
            kind = json.dumps([i, d["type"], d.get("params"), d.get("template")])
            if kind not in self.kinds:
                self.kinds[kind] = Coil.from_dict(d)
            coil = self.kinds[kind]
            coil.place(d["com"], d["rot"])
            coil.dIdt = d["dIdt"]
            out.append(coil)
        return out


def say(**message):
    print(PREFIX + json.dumps(message), flush=True)


def follow(live, inbox, path):
    coils = Coils()
    while (move := inbox.take()) is not None:
        start = perf_counter()
        tolerance, averaged = PRECISIONS[move["precision"]]
        steps = 0
        shown = None  # steps of the field last shown

        def show(done, averaged=False):
            nonlocal shown
            shown = steps
            np.save(path, live.magnitude(averaged))
            inbox.drawn = False
            say(
                id=move["id"],
                residual=live.residual,
                steps=steps,
                seconds=perf_counter() - start,
                averaged=averaged,
                done=done,
            )

        live.move(coils(move["coils"]))
        while live.residual > tolerance:
            if inbox.drawn:
                show(done=False)
            if live.residual < MOVING_RESIDUAL and inbox.wait_interrupted(
                0 if steps else PAUSE
            ):
                break
            if steps == MAX_STEPS or not live.step():
                break
            steps += 1
        if not inbox.wait_drawn():
            if inbox.drawn and shown != steps:
                show(done=False)
            continue
        show(done=not averaged)
        if averaged and not inbox.wait_interrupted(REST) and inbox.wait_drawn():
            show(done=True, averaged=True)


def main():
    model_path, field_path = sys.argv[1:]
    # the moves sent while the model is prepared are read right away
    inbox = Inbox(sys.stdin)
    with np.load(model_path) as model:
        live = LiveTMS(*(model[name] for name in MODEL_ARRAYS))
    follow(live, inbox, field_path)


if __name__ == "__main__":
    main()
