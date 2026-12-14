"""One local session owns one remote supervisor. Commands are data on stdin."""

from threading import Lock, Thread
import json
import subprocess as sp
import time

COMMANDS = {
    'road',
    '-road',
    'peer',
    '-peer',
    'lidar',
    '-lidar',
    'load',
    '-load',
    'short',
    'wide',
    'normal',
    'conflict',
    'skew',
}


class Session:
    def __init__(self, command):
        self.command = command
        self.lock = Lock()
        self.process = None
        self.latest = None
        self.last = 0
        self.record = None

    def start(self):
        with self.lock:
            if self.process is not None:
                if self.process.poll() is None or self.reader.is_alive():
                    return
                self.process.stdin.close()
                self.process.stdout.close()
                self.latest = None
                self.last = 0
            self.process = sp.Popen(
                self.command, text=True, bufsize=1, stdout=sp.PIPE, stdin=sp.PIPE
            )
            self.reader = Thread(target=self.read, daemon=True)
            self.reader.start()

    def read(self):
        for line in self.process.stdout:
            sample = json.loads(line)
            with self.lock:
                self.latest, self.last = sample, time.monotonic()
                if self.record is not None:
                    self.record.append(sample)

    def state(self):
        with self.lock:
            if (
                not self.process
                or self.process.poll() is not None
                or time.monotonic() - self.last > 0.8
            ):
                return None
            return self.latest

    def send(self, command):
        if command not in COMMANDS or self.state() is None:
            return False
        try:
            with self.lock:
                self.process.stdin.write(command + '\n')
                self.process.stdin.flush()
            return True
        except OSError:
            return False

    def close(self):
        p = self.process
        if p is None or p.stdin.closed:
            return
        try:
            p.stdin.write('quit\n')
            p.stdin.close()
        except OSError:
            pass
        try:
            p.wait(5)
        except sp.TimeoutExpired:
            p.kill()
            p.wait()
        self.reader.join(2)
        p.stdout.close()
