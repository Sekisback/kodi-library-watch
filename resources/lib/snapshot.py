"""
What lies in a media source: the video files with size and modification time,
and the directories, which need to be watched.
"""

import os
from typing import Dict, NamedTuple, Optional, Set, Tuple

Signature = Tuple[int, int]  # Size, mtime in nanoseconds


class Snapshot(NamedTuple):
    files: Dict[str, Signature]
    dirs: Set[str]


def isHidden(name: str) -> bool:
    # Also covers the names Samba creates directories under (".::TMPNAME:...")
    return name.startswith(".")


def take(root: str, extensions: Set[str]) -> Optional[Snapshot]:
    """
    Returns None if the root is not a directory (disk missing). Hidden files and
    directories are left out. Extensions are compared in lower case.
    """

    if not os.path.isdir(root):
        return None

    files, dirs = {}, {root}
    pending = [root]
    while pending:
        current = pending.pop()
        try:
            entries = list(os.scandir(current))
        except OSError:
            continue
        for entry in entries:
            if isHidden(entry.name):
                continue
            try:
                if entry.is_dir(follow_symlinks=False):
                    dirs.add(entry.path)
                    pending.append(entry.path)
                elif os.path.splitext(entry.name)[1].lower() in extensions:
                    st = entry.stat()
                    files[entry.path] = (st.st_size, st.st_mtime_ns)
            except OSError:
                continue  # Vanished in between

    return Snapshot(files, dirs)
