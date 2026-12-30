import json
import sys
from pathlib import Path

import numpy as np
from PySide6.QtCore import QObject, QProcess, QProcessEnvironment, Signal

from .live_worker import MODEL_ARRAYS, PREFIX

# of Coil.to_dict, what the field depends on
COIL_KEYS = ("type", "params", "template", "com", "rot", "dIdt")


def coil_dict(coil):
    return {key: value for key, value in coil.to_dict().items() if key in COIL_KEYS}


class LiveField(QObject):
    """
    Total E-field of coils that move. A child process keeps what the solver
    can use again, it is asked for a new position with show and sends back
    fields that get better until info["done"]
    """

    field = Signal(object, dict)  # magnitude on every facet of the model, info
    failed = Signal(str)

    def __init__(self, folder, parent=None):
        super().__init__(parent)
        self.model_path = Path(folder) / "live-model.npz"
        self.field_path = Path(folder) / "live-field.npy"
        self.process = None
        self.model = None  # what the process was started with
        self.asked = None  # coils and precision last sent
        self.last = None  # field and info last received
        self.id = 0
        self.output = ""

    def show(self, model, coils, precision):
        if self.process is None or self.model is not model:
            self.start(model)
        asked = {"coils": [coil_dict(coil) for coil in coils], "precision": precision}
        if asked == self.asked:
            # nothing moved, but what is visible may have changed
            if self.last is not None and self.last[1]["id"] == self.id:
                self.field.emit(*self.last)
            return
        self.asked = asked
        self.id += 1
        self.send({"id": self.id, **asked})

    def send(self, message):
        self.process.write((json.dumps(message) + "\n").encode())

    def start(self, model):
        self.stop()
        np.savez(
            self.model_path, **{name: getattr(model, name) for name in MODEL_ARRAYS}
        )
        self.model = model
        process = QProcess(self)
        # openmp threads that spin between two loops take the cores from the 3D
        # view, which draws at the same time
        env = QProcessEnvironment.systemEnvironment()
        env.insert("OMP_WAIT_POLICY", "passive")
        process.setProcessEnvironment(env)
        process.readyReadStandardOutput.connect(self.read)
        process.finished.connect(self.exited)
        process.errorOccurred.connect(self.error)
        self.process = process
        process.start(
            sys.executable,
            [
                "-m",
                "bemfmm.gui.live_worker",
                str(self.model_path),
                str(self.field_path),
            ],
        )

    def stop(self):
        process, self.process = self.process, None
        self.model = self.asked = self.last = None
        self.output = ""
        if process is None:
            return
        # a killed process must not report back
        process.blockSignals(True)
        process.kill()
        process.waitForFinished()
        process.deleteLater()

    def read(self):
        self.output += bytes(self.process.readAllStandardOutput()).decode(
            errors="replace"
        )
        *lines, self.output = self.output.split("\n")
        for line in lines:
            if line.startswith(PREFIX):
                info = json.loads(line[len(PREFIX) :])
                self.last = np.load(self.field_path), info
                self.field.emit(*self.last)
                if self.process is not None:
                    self.send({"drawn": info["id"]})

    def exited(self, code, status):
        # only a process that died on its own gets here
        text = bytes(self.process.readAllStandardError()).decode(errors="replace")
        self.stop()
        self.failed.emit(text.strip() or f"The live solver exited with code {code}")

    def error(self, error):
        if error == QProcess.FailedToStart:
            text = self.process.errorString()
            self.stop()
            self.failed.emit(text)
