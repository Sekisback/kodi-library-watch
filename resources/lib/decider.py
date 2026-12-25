"""
Decides from two looks at a media source whether the library needs a scan or a
clean. Knows nothing about Kodi or the file system, so that it can be tested.
"""

from typing import Dict, NamedTuple, Optional, Set

from resources.lib.snapshot import Signature

# A clean is skipped when more than half of at least this many files vanish at
# once: rather a disk that is not completely there than a deleted library
MASS_VANISH_MIN_FILES = 10


class SourceState:
    def __init__(self):
        self.baseline: Optional[Dict[str, Signature]] = None  # What the library knows
        self.mount = None
        self.started = False
        self.candidates: Dict[str, tuple] = {}  # New file -> (signature, first seen)


class Result(NamedTuple):
    actions: Set[str]  # "scan", "clean"
    recheckAt: Optional[float]  # When files still being copied should be looked at again
    vanished: int = 0  # Files that vanished, but were not cleaned


def decide(state: SourceState, files, mount, now: float, settle: float, startup=False) -> Result:
    """
    files: path -> signature, or None if the source is missing. mount: ID of the
    mount the source is on. now and settle in seconds.
    """

    if startup or not state.started:
        state.started = True
        state.mount = mount
        return Result(set(), _record(state, files, now, settle))

    if files is None:
        # Missing: forget it, it gets scanned (never cleaned) once it is back
        state.baseline = None
        state.mount = None
        state.candidates.clear()
        return Result(set(), None)

    if state.baseline is None or mount != state.mount:
        # Back again, or mounted anew: things may have changed in the meantime,
        # but missing files may only be missing for now
        state.mount = mount
        return Result({"scan"} if files else set(), _record(state, files, now, settle))

    actions, vanished = set(), 0
    baseline = state.baseline

    removed = [p for p in baseline if p not in files]
    if removed:
        if len(baseline) >= MASS_VANISH_MIN_FILES and len(removed) * 2 > len(baseline):
            vanished = len(removed)
        else:
            actions.add("clean")
        for path in removed:
            del baseline[path]

    for path in list(state.candidates):
        if path not in files:
            del state.candidates[path]

    recheckAt = None
    for path, signature in files.items():
        known = baseline.get(path)
        if known == signature:
            continue
        if _isSettled(state, path, signature, now, settle):
            state.candidates.pop(path, None)
            baseline[path] = signature
            if known is None:
                actions.add("scan")
        else:
            due = state.candidates[path][1] + settle
            recheckAt = due if recheckAt is None else min(recheckAt, due)

    return Result(actions, recheckAt, vanished)


def _record(state, files, now, settle) -> Optional[float]:
    """
    Takes files as the new baseline, except those still being copied: they count
    as new once they are finished. Returns when to look at those again.
    """

    state.candidates.clear()
    if files is None:
        state.baseline = None
        return None
    state.baseline = {p: s for p, s in files.items() if _isSettled(state, p, s, now, settle)}
    return now + settle if state.candidates else None


def _isSettled(state, path, signature, now, settle) -> bool:
    mtime = signature[1] / 1_000_000_000
    if 0 <= now - mtime and now - mtime >= settle:
        return True  # Not written to for a while

    candidate = state.candidates.get(path)
    if candidate is not None and candidate[0] == signature:
        return now - candidate[1] >= settle

    state.candidates[path] = (signature, now)
    return False
