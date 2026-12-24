import os
import tempfile
import unittest

from resources.lib.snapshot import take

EXTENSIONS = {".mkv", ".mp4"}


class TakeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def make(self, rel, data=b"x"):
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data)
        return path

    def test_listsVideoFilesWithSizeAndMtime(self):
        path = self.make("Serie/Staffel 1/Folge.mkv", b"abc")

        snap = take(self.root, EXTENSIONS)

        st = os.stat(path)
        self.assertEqual(snap.files, {path: (3, st.st_mtime_ns)})

    def test_extensionIsCaseInsensitive(self):
        path = self.make("Film.MKV")

        self.assertIn(path, take(self.root, EXTENSIONS).files)

    def test_skipsOtherFileTypes(self):
        self.make("Serie/tvshow.nfo")
        self.make("Serie/Folge.srt")

        self.assertEqual(take(self.root, EXTENSIONS).files, {})

    def test_skipsHiddenFilesAndDirectories(self):
        self.make(".versteckt.mkv")
        self.make(".::TMPNAME:D:1%2:Neu/Folge.mkv")
        self.make(".Trash/Film.mkv")

        snap = take(self.root, EXTENSIONS)

        self.assertEqual(snap.files, {})
        self.assertEqual(snap.dirs, {self.root})

    def test_listsAllVisibleDirectoriesIncludingRoot(self):
        self.make("Serie/Staffel 1/Folge.mkv")
        os.makedirs(os.path.join(self.root, "Leer"))

        snap = take(self.root, EXTENSIONS)

        self.assertEqual(
            snap.dirs,
            {
                self.root,
                os.path.join(self.root, "Serie"),
                os.path.join(self.root, "Serie", "Staffel 1"),
                os.path.join(self.root, "Leer"),
            },
        )

    def test_missingRootGivesNone(self):
        self.assertIsNone(take(os.path.join(self.root, "fehlt"), EXTENSIONS))


if __name__ == "__main__":
    unittest.main()
