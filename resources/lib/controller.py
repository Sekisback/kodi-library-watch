"""
Ties it together: inotify wakes up, after a quiet time the files get compared,
and the scans and cleans that are due run one after another once Kodi is idle.
"""

import os
import time
from typing import Dict, List, Optional, Tuple

from resources.lib.decider import SourceState, decide
from resources.lib.inotify import Inotify
from resources.lib.mounts import getMountId
from resources.lib.snapshot import take


class Controller:
    def __init__(self, kodi, settle: float, interval: float, clean: bool, cooldown: float = 5, log=None):
        """
        kodi: sources(), extensions(), isBusy(), scan(path), clean(path).
        settle: quiet time in seconds, interval: seconds between looks anyway,
        cooldown: seconds Kodi gets to start a scan before it counts as idle.
        """

        self.kodi = kodi
        self.settle = settle
        self.interval = interval
        self.cleanEnabled = clean
        self.cooldown = cooldown
        self.log = log or (lambda message: None)
        self.inotify = Inotify()
        self.states: Dict[str, SourceState] = {}
        self.pending: List[Tuple[str, str]] = []  # (action, source path)
        self.quietDue: Optional[float] = None
        self.recheckDue: Optional[float] = None
        self.intervalDue = 0.0
        self.idleFrom = 0.0

    def start(self):
        self.look()

    def close(self):
        self.inotify.close()

    def step(self, timeout: float):
        """Waits up to timeout seconds for something to do and does it."""

        now = time.monotonic()
        dues = [d for d in (self.quietDue, self.recheckDue, self.intervalDue) if d is not None]
        wait = max(0.0, min([timeout] + [d - now for d in dues]))
        events = self.inotify.read(wait)

        now = time.monotonic()
        if events:
            self.quietDue = now + self.settle
        if any(e.needsResync for e in events):
            self.quietDue = now  # Watches may be off, look right away

        if any(d is not None and now >= d for d in (self.quietDue, self.recheckDue, self.intervalDue)):
            self.look()

        self._runPending()

    def look(self):
        """Compares every media source with how it looked the last time."""

        now = time.monotonic()
        self.quietDue = None
        self.recheckDue = None
        self.intervalDue = now + self.interval

        sources = self.kodi.sources()
        extensions = self.kodi.extensions()
        for gone in set(self.states) - set(sources):
            del self.states[gone]

        allDirs = set()
        for source in sources:
            root = os.path.normpath(source)
            snapshot = take(root, extensions)
            if snapshot is not None:
                allDirs |= snapshot.dirs

            startup = source not in self.states
            state = self.states.setdefault(source, SourceState())
            result = decide(
                state,
                snapshot.files if snapshot else None,
                getMountId(root) if snapshot else None,
                time.time(),
                self.settle,
                startup=startup,
            )

            if result.vanished:
                self.log('%d files vanished from "%s" at once, not cleaning.' % (result.vanished, source))
            for action in ("scan", "clean"):
                if action in result.actions and (action, source) not in self.pending:
                    if action == "clean" and not self.cleanEnabled:
                        continue
                    self.pending.append((action, source))
            if result.recheckAt is not None:
                # recheckAt is wall clock, the timers are monotonic
                due = now + max(0.0, result.recheckAt - time.time())
                self.recheckDue = due if self.recheckDue is None else min(self.recheckDue, due)

        self.inotify.sync(allDirs)

    def _runPending(self):
        if not self.pending or time.monotonic() < self.idleFrom or self.kodi.isBusy():
            return

        action, source = self.pending.pop(0)
        self.log('Starting library %s of "%s".' % (action, source))
        if action == "scan":
            self.kodi.scan(source)
        else:
            self.kodi.clean(source)
        self.idleFrom = time.monotonic() + self.cooldown
