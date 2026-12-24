import os
import re

MOUNT_INFO = "/proc/self/mountinfo"


def getMountId(path):
    """
    Identifies the mount the path lies on: (mount ID, device), or None if that
    can't be told. A device number alone wouldn't do, a disk usually gets the
    same one back when it is plugged in again.
    """

    try:
        with open(MOUNT_INFO, encoding="utf-8", errors="surrogateescape") as f:
            lines = f.readlines()
    except OSError:
        return None

    realPath = os.path.realpath(path)
    result, longest = None, -1
    for line in lines:
        fields = line.split()
        mountPoint = re.sub(r"\\([0-7]{3})", lambda m: chr(int(m.group(1), 8)), fields[4])
        inside = realPath == mountPoint or realPath.startswith(mountPoint.rstrip("/") + "/")
        if inside and len(mountPoint) >= longest:  # Same mount point: the later one lies on top
            result, longest = (fields[0], fields[2]), len(mountPoint)

    return result
