import os
import shutil
import tempfile
import threading
import time
import unittest

from resources.lib.inotify import Inotify


class InotifyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = os.path.join(self.tmp.name, "Serien")
        os.mkdir(self.root)
        self.outside = os.path.join(self.tmp.name, "anderswo")
        os.mkdir(self.outside)
        self.ino = Inotify()
        self.ino.sync({self.root})

    def tearDown(self):
        self.ino.close()
        self.tmp.cleanup()

    def path(self, *parts):
        return os.path.join(self.root, *parts)

    def write(self, path, data=b"x"):
        with open(path, "wb") as f:
            f.write(data)

    def readAll(self, timeout=0.5):
        """Collects the events until nothing comes anymore."""
        events = []
        while True:
            batch = self.ino.read(timeout)
            if not batch:
                return events
            events.extend(batch)

    def paths(self, events):
        return {e.path for e in events}

    def test_reportsNewFile(self):
        self.write(self.path("Film.mkv"))

        self.assertIn(self.path("Film.mkv"), self.paths(self.readAll()))

    def test_readWithoutEventsReturnsAfterTimeout(self):
        start = time.monotonic()

        self.assertEqual(self.ino.read(0.2), [])
        self.assertLess(time.monotonic() - start, 1)

    def test_ignoresReadingFiles(self):
        self.write(self.path("Film.mkv"))
        self.readAll()

        with open(self.path("Film.mkv"), "rb") as f:
            f.read()
        os.listdir(self.root)

        self.assertEqual(self.readAll(), [])

    def test_watchesNewDirectory(self):
        os.mkdir(self.path("Neu"))
        self.readAll()

        self.write(self.path("Neu", "Folge.mkv"))

        self.assertIn(self.path("Neu", "Folge.mkv"), self.paths(self.readAll()))
        self.assertIn(self.path("Neu"), self.ino.watched())

    def test_watchesDirectoryCreatedTheWaySambaDoes(self):
        # Samba 4.22 creates a directory under a temporary name, changes its
        # attributes and renames it right away (recorded on the Pi, 2026-12-24)
        temporary = self.path(".::TMPNAME:D:650282%14634209397036037019:Lupin")
        os.mkdir(temporary)
        os.chmod(temporary, 0o755)
        os.rename(temporary, self.path("Lupin"))
        self.readAll()

        self.write(self.path("Lupin", "Folge.mkv"))

        self.assertIn(self.path("Lupin", "Folge.mkv"), self.paths(self.readAll()))
        self.assertEqual(self.ino.watched(), {self.root, self.path("Lupin")})

    def test_watchesDirectoryMovedInWithSubdirectories(self):
        os.makedirs(os.path.join(self.outside, "Serie", "Staffel 1"))
        shutil.move(os.path.join(self.outside, "Serie"), self.path("Serie"))
        self.readAll()

        self.write(self.path("Serie", "Staffel 1", "Folge.mkv"))

        self.assertIn(self.path("Serie", "Staffel 1", "Folge.mkv"), self.paths(self.readAll()))

    def test_followsRenamedDirectory(self):
        os.mkdir(self.path("Alt"))
        self.readAll()
        os.rename(self.path("Alt"), self.path("Neu"))
        self.readAll()

        self.write(self.path("Neu", "Folge.mkv"))

        self.assertIn(self.path("Neu", "Folge.mkv"), self.paths(self.readAll()))
        self.assertEqual(self.ino.watched(), {self.root, self.path("Neu")})

    def test_forgetsDeletedDirectory(self):
        os.mkdir(self.path("Weg"))
        self.readAll()
        os.rmdir(self.path("Weg"))
        self.readAll()

        self.assertEqual(self.ino.watched(), {self.root})

    def test_syncAddsMissingAndDropsVanishedDirectories(self):
        os.mkdir(self.path("A"))
        os.mkdir(self.path("B"))
        self.ino.sync({self.root, self.path("A")})

        self.assertEqual(self.ino.watched(), {self.root, self.path("A")})

        self.ino.sync({self.root, self.path("B")})

        self.assertEqual(self.ino.watched(), {self.root, self.path("B")})

    def test_syncAfterRenameKeepsTheWatch(self):
        os.mkdir(self.path("Alt"))
        self.ino.sync({self.root, self.path("Alt")})
        os.rename(self.path("Alt"), self.path("Neu"))  # Events not read yet

        self.ino.sync({self.root, self.path("Neu")})
        self.readAll()
        self.write(self.path("Neu", "Folge.mkv"))

        self.assertIn(self.path("Neu", "Folge.mkv"), self.paths(self.readAll()))

    def test_syncSkipsDirectoriesThatDoNotExist(self):
        self.ino.sync({self.root, self.path("fehlt")})

        self.assertEqual(self.ino.watched(), {self.root})

    def test_doesNotWatchHiddenDirectories(self):
        os.mkdir(self.path(".Trash"))
        self.readAll()

        self.assertEqual(self.ino.watched(), {self.root})

    def test_closeWakesUpBlockedRead(self):
        result = []
        thread = threading.Thread(target=lambda: result.append(self.ino.read(30)))
        thread.start()
        time.sleep(0.2)

        self.ino.close()
        thread.join(2)

        self.assertFalse(thread.is_alive())


if __name__ == "__main__":
    unittest.main()
