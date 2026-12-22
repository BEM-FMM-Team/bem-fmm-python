"""
Samples the memory of another process, paper_benchmark.py starts it next to
every case

    python scripts/sample_memory.py PID

For every line on stdin it prints the highest memory since the line before and
the memory now, in bytes. Stops when stdin closes
"""

import queue
import sys
import threading

import psutil

INTERVAL = 0.01


def read_lines(lines):
    for line in sys.stdin:
        lines.put(line)
    lines.put(None)


def main(pid):
    process = psutil.Process(pid)
    lines = queue.Queue()
    # windows cannot wait on a pipe with a timeout, a queue can
    threading.Thread(target=read_lines, args=(lines,), daemon=True).start()

    peak = 0
    while True:
        try:
            asked = lines.get(timeout=INTERVAL)
        except queue.Empty:
            asked = ""
        if asked is None:
            return
        try:
            now = process.memory_info().rss
        except psutil.NoSuchProcess:
            return
        peak = max(peak, now)
        if asked:
            print(peak, now, flush=True)
            peak = now


if __name__ == "__main__":
    main(int(sys.argv[1]))
