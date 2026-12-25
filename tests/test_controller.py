import os
import tempfile
import time
import unittest

from resources.lib.controller import Controller

SETTLE = 0.3


class FakeKodi:
    def __init__(self, sources):
        self._sources = sources
        self.busy = False
        self.calls = []

    def sources(self):
        return list(self._sources)

    def extensions(self):
        return {".mkv"}

    def isBusy(self):
        return self.busy

    def scan(self, path):
        self.calls.append(("scan", path))

    def clean(self, path):
        self.calls.append(("clean", path))


class ControllerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = os.path.join(self.tmp.name, "Serien") + os.sep
        os.mkdir(self.root)
        self.old = os.path.join(self.root, "Alt.mkv")
        self.write(self.old, mtime=1000)
        self.kodi = FakeKodi([self.root])
        self.sut = Controller(self.kodi, settle=SETTLE, interval=3600, clean=True, cooldown=0)
        self.sut.start()

    def tearDown(self):
        self.sut.close()
        self.tmp.cleanup()

    def write(self, path, mtime=None):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(b"x")
        if mtime is not None:
            os.utime(path, (mtime, mtime))

    def runFor(self, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.sut.step(0.05)

    def test_startDoesNothing(self):
        self.runFor(SETTLE * 3)

        self.assertEqual(self.kodi.calls, [])

    def test_newFileInNewDirectoryIsScannedOnceAfterItSettled(self):
        self.write(os.path.join(self.root, "Lupin", "Folge 1.mkv"))
        self.write(os.path.join(self.root, "Lupin", "Folge 2.mkv"))

        self.runFor(SETTLE / 2)
        self.assertEqual(self.kodi.calls, [])

        self.runFor(SETTLE * 4)
        self.assertEqual(self.kodi.calls, [("scan", self.root)])

    def test_fileBeingCopiedDuringRestartIsScannedOnce(self):
        self.sut.close()
        new = os.path.join(self.root, "Neu.mkv")
        self.write(new)
        self.sut = Controller(self.kodi, settle=SETTLE, interval=3600, clean=True, cooldown=0)
        self.sut.start()
        with open(new, "ab") as f:
            f.write(b"rest")

        self.runFor(SETTLE * 4)

        self.assertEqual(self.kodi.calls, [("scan", self.root)])

    def test_deletedFileIsCleaned(self):
        os.remove(self.old)

        self.runFor(SETTLE * 3)

        self.assertEqual(self.kodi.calls, [("clean", self.root)])

    def test_cleanCanBeTurnedOff(self):
        self.sut.close()
        self.sut = Controller(self.kodi, settle=SETTLE, interval=3600, clean=False, cooldown=0)
        self.sut.start()
        os.remove(self.old)

        self.runFor(SETTLE * 3)

        self.assertEqual(self.kodi.calls, [])

    def test_waitsWhileKodiIsBusy(self):
        self.kodi.busy = True
        self.write(os.path.join(self.root, "Neu.mkv"), mtime=1000)

        self.runFor(SETTLE * 3)
        self.assertEqual(self.kodi.calls, [])

        self.kodi.busy = False
        self.runFor(0.2)
        self.assertEqual(self.kodi.calls, [("scan", self.root)])

    def test_intervalFindsWhatInotifyMissed(self):
        self.sut.close()
        self.sut = Controller(self.kodi, settle=SETTLE, interval=0.5, clean=True, cooldown=0)
        self.sut.start()
        self.sut.inotify.sync(set())  # As if every watch got lost
        self.write(os.path.join(self.root, "Neu.mkv"), mtime=1000)

        self.runFor(1.0)

        self.assertEqual(self.kodi.calls, [("scan", self.root)])

    def test_newSourceIsPickedUpWithoutScan(self):
        other = os.path.join(self.tmp.name, "Filme") + os.sep
        os.mkdir(other)
        self.write(os.path.join(other, "Film.mkv"), mtime=1000)
        self.kodi._sources.append(other)
        self.sut.look()

        self.write(os.path.join(other, "Film 2.mkv"), mtime=1000)
        self.runFor(SETTLE * 3)

        self.assertEqual(self.kodi.calls, [("scan", other)])


if __name__ == "__main__":
    unittest.main()
