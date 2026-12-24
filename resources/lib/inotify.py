"""
Minimal inotify for Linux via ctypes. Only wakes the add-on up: what changed is
found out by comparing the files afterwards, so nothing here has to be exact.
New directories get watched right away, however they come in (created, moved
in, or created by Samba under a temporary name and renamed).
"""

import ctypes
import ctypes.util
import errno
import os
import select
import struct
from typing import Dict, List, NamedTuple, Set

from resources.lib.snapshot import isHidden

IN_MODIFY = 0x00000002
IN_CLOSE_WRITE = 0x00000008
IN_MOVED_FROM = 0x00000040
IN_MOVED_TO = 0x00000080
IN_CREATE = 0x00000100
IN_DELETE = 0x00000200
IN_DELETE_SELF = 0x00000400
IN_MOVE_SELF = 0x00000800
IN_UNMOUNT = 0x00002000
IN_Q_OVERFLOW = 0x00004000
IN_IGNORED = 0x00008000
IN_ONLYDIR = 0x01000000
IN_ISDIR = 0x40000000
IN_NONBLOCK = 0o4000
IN_CLOEXEC = 0o2000000

# No IN_OPEN or IN_ACCESS: every scan and every directory listing would cause them
WATCH_MASK = (
    IN_CREATE
    | IN_MOVED_TO
    | IN_MOVED_FROM
    | IN_DELETE
    | IN_CLOSE_WRITE
    | IN_MODIFY
    | IN_DELETE_SELF
    | IN_MOVE_SELF
    | IN_ONLYDIR
)

# Events after which the watches may not match the directories anymore
RESYNC_MASK = IN_Q_OVERFLOW | IN_UNMOUNT | IN_IGNORED

_HEADER = struct.Struct("iIII")


class Event(NamedTuple):
    path: str  # Empty for an overflow
    mask: int

    @property
    def needsResync(self) -> bool:
        return bool(self.mask & RESYNC_MASK)


class Inotify:
    def __init__(self):
        self._libc = ctypes.CDLL(ctypes.util.find_library("c") or None, use_errno=True)
        self._fd = self._libc.inotify_init1(IN_NONBLOCK | IN_CLOEXEC)
        if self._fd < 0:
            raise OSError(ctypes.get_errno(), "inotify_init1 failed")
        self._stopRead, self._stopWrite = os.pipe()
        self._pathForWd: Dict[int, str] = {}
        self._wdForPath: Dict[str, int] = {}
        self._closed = False

    def watched(self) -> Set[str]:
        return set(self._wdForPath)

    def sync(self, dirs: Set[str]):
        """Watches exactly these directories (the ones that exist)."""

        for path in dirs - set(self._wdForPath):
            self._add(path)
        for path in set(self._wdForPath) - dirs:
            self._remove(path)

    def read(self, timeout: float) -> List[Event]:
        """Waits up to timeout seconds for events. Returns [] after close()."""

        if self._closed:
            return []
        try:
            ready, _, _ = select.select([self._fd, self._stopRead], [], [], timeout)
            if self._stopRead in ready or self._fd not in ready:
                return []
            data = os.read(self._fd, 64 * 1024)
        except (OSError, ValueError) as e:
            if isinstance(e, OSError) and e.errno in (errno.EAGAIN, errno.EINTR):
                return []
            if self._closed:
                return []
            raise

        events, offset = [], 0
        while offset + _HEADER.size <= len(data):
            wd, mask, _, length = _HEADER.unpack_from(data, offset)
            offset += _HEADER.size
            name = os.fsdecode(data[offset : offset + length].rstrip(b"\0"))
            offset += length
            events.append(self._handle(wd, mask, name))

        return events

    def close(self):
        if self._closed:
            return
        self._closed = True
        os.write(self._stopWrite, b"x")
        os.close(self._fd)
        os.close(self._stopRead)
        os.close(self._stopWrite)

    def _handle(self, wd, mask, name) -> Event:
        if mask & IN_Q_OVERFLOW:
            return Event("", mask)

        parent = self._pathForWd.get(wd)
        path = os.path.join(parent, name) if parent and name else parent or ""

        if mask & IN_IGNORED:
            # The kernel dropped the watch (directory deleted or unmounted)
            if parent is not None:
                del self._pathForWd[wd]
                if self._wdForPath.get(parent) == wd:
                    del self._wdForPath[parent]
        elif mask & IN_ISDIR and mask & IN_MOVED_FROM and path:
            self._forgetTree(path)
        elif mask & IN_ISDIR and mask & (IN_CREATE | IN_MOVED_TO) and path and not isHidden(name):
            self._addTree(path)

        return Event(path, mask)

    def _addTree(self, top):
        self._add(top)
        for root, dirnames, _ in os.walk(top):
            dirnames[:] = [d for d in dirnames if not isHidden(d)]
            for d in dirnames:
                self._add(os.path.join(root, d))

    def _forgetTree(self, top):
        """
        A directory moved away. If it was moved within the watched tree, its
        watch carries on and gets its new path from the MOVED_TO; otherwise it
        is just bookkeeping for a watch nobody needs.
        """

        prefix = top + os.sep
        for path in [p for p in self._wdForPath if p == top or p.startswith(prefix)]:
            self._remove(path)

    def _add(self, path):
        wd = self._libc.inotify_add_watch(self._fd, os.fsencode(path), WATCH_MASK)
        if wd < 0:
            return  # Gone again, not a directory, or no permission
        old = self._pathForWd.get(wd)
        if old is not None and old != path:
            # Same directory under a new name (it was renamed)
            self._wdForPath.pop(old, None)
        self._pathForWd[wd] = path
        self._wdForPath[path] = wd

    def _remove(self, path):
        wd = self._wdForPath.pop(path, None)
        if wd is None:
            return
        del self._pathForWd[wd]
        self._libc.inotify_rm_watch(self._fd, wd)
