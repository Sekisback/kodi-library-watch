import unittest

from resources.lib.decider import SourceState, decide

SETTLE = 30
OLD = 1_000  # mtime in seconds, long before NOW
NOW = 100_000


def sig(size, mtime_s=OLD):
    return (size, mtime_s * 1_000_000_000)


class DecideTest(unittest.TestCase):
    def setUp(self):
        self.state = SourceState()
        # Start of the add-on: the first look only records what is there
        self.first = decide(self.state, {"/a.mkv": sig(1)}, "m1", NOW, SETTLE, startup=True)

    def look(self, files, now=NOW, mount="m1"):
        return decide(self.state, files, mount, now, SETTLE)

    def test_startupDoesNothing(self):
        self.assertEqual(self.first.actions, set())
        self.assertIsNone(self.first.recheckAt)

    def test_fileStillBeingWrittenAtStartupIsScannedOnceItSettled(self):
        state = SourceState()
        first = decide(state, {"/b.mkv": sig(2, NOW - 1)}, "m1", NOW, SETTLE, startup=True)
        self.assertEqual(first.actions, set())
        self.assertEqual(first.recheckAt, NOW + SETTLE)

        result = decide(state, {"/b.mkv": sig(5, NOW + 5)}, "m1", NOW + 5 + SETTLE, SETTLE)

        self.assertEqual(result.actions, {"scan"})

    def test_unchangedDoesNothing(self):
        result = self.look({"/a.mkv": sig(1)})

        self.assertEqual(result.actions, set())

    def test_newFileWithOldMtimeIsScannedAtOnce(self):
        # mv keeps the original mtime, so the copy is finished
        result = self.look({"/a.mkv": sig(1), "/b.mkv": sig(2)})

        self.assertEqual(result.actions, {"scan"})

    def test_newFileStillBeingWrittenWaits(self):
        files = {"/a.mkv": sig(1), "/b.mkv": sig(2, NOW - 1)}

        result = self.look(files)

        self.assertEqual(result.actions, set())
        self.assertEqual(result.recheckAt, NOW + SETTLE)

    def test_fileThatStoppedGrowingIsScanned(self):
        self.look({"/a.mkv": sig(1), "/b.mkv": sig(2, NOW - 1)})

        result = self.look({"/a.mkv": sig(1), "/b.mkv": sig(5, NOW + 5)}, now=NOW + 10)
        self.assertEqual(result.actions, set())

        result = self.look({"/a.mkv": sig(1), "/b.mkv": sig(5, NOW + 5)}, now=NOW + 10 + SETTLE)
        self.assertEqual(result.actions, {"scan"})

    def test_fileWithMtimeInTheFutureIsScannedWhenItStaysTheSame(self):
        future = sig(2, NOW + 3600)  # clock of another computer
        self.look({"/a.mkv": sig(1), "/b.mkv": future})

        result = self.look({"/a.mkv": sig(1), "/b.mkv": future}, now=NOW + SETTLE)

        self.assertEqual(result.actions, {"scan"})

    def test_scannedFileIsNotScannedAgain(self):
        self.look({"/a.mkv": sig(1), "/b.mkv": sig(2)})

        result = self.look({"/a.mkv": sig(1), "/b.mkv": sig(2)})

        self.assertEqual(result.actions, set())

    def test_changedExistingFileDoesNotScan(self):
        result = self.look({"/a.mkv": sig(9)})

        self.assertEqual(result.actions, set())

    def test_removedFileCleans(self):
        files = {"/a.mkv": sig(1), "/b.mkv": sig(2)}
        self.look(files)

        result = self.look({"/a.mkv": sig(1)})

        self.assertEqual(result.actions, {"clean"})

    def test_lastFileRemovedCleans(self):
        result = self.look({})

        self.assertEqual(result.actions, {"clean"})

    def test_movedFileScansAndCleans(self):
        result = self.look({"/neu/a.mkv": sig(1)})

        self.assertEqual(result.actions, {"scan", "clean"})

    def test_massVanishDoesNotClean(self):
        files = {"/%d.mkv" % i: sig(1) for i in range(20)}
        self.look(files)

        result = self.look({"/0.mkv": sig(1)})

        self.assertEqual(result.actions, set())

    def test_massVanishIsAcceptedAfterwards(self):
        files = {"/%d.mkv" % i: sig(1) for i in range(20)}
        self.look(files)
        self.look({"/0.mkv": sig(1)})

        result = self.look({"/0.mkv": sig(1)})

        self.assertEqual(result.actions, set())

    def test_missingSourceDoesNothing(self):
        result = self.look(None, mount=None)

        self.assertEqual(result.actions, set())

    def test_sourceBackAfterBeingMissingScansButNeverCleans(self):
        self.look(None, mount=None)

        result = self.look({"/b.mkv": sig(2)}, mount="m2")

        self.assertEqual(result.actions, {"scan"})

    def test_remountScansButNeverCleans(self):
        result = self.look({"/b.mkv": sig(2)}, mount="m2")

        self.assertEqual(result.actions, {"scan"})

    def test_fileStillBeingWrittenAtRemountIsScannedAgainOnceItSettled(self):
        first = self.look({"/b.mkv": sig(2, NOW - 1)}, mount="m2")
        self.assertEqual(first.actions, {"scan"})
        self.assertEqual(first.recheckAt, NOW + SETTLE)

        result = self.look({"/b.mkv": sig(5, NOW + 5)}, now=NOW + 5 + SETTLE, mount="m2")

        self.assertEqual(result.actions, {"scan"})

    def test_afterRemountRemovalCleansAgain(self):
        self.look({"/a.mkv": sig(1), "/b.mkv": sig(2)}, mount="m2")

        result = self.look({"/a.mkv": sig(1)}, mount="m2")

        self.assertEqual(result.actions, {"clean"})

    def test_sourceMissingAtStartupIsScannedWhenItAppears(self):
        state = SourceState()
        decide(state, None, None, NOW, SETTLE, startup=True)

        result = decide(state, {"/a.mkv": sig(1)}, "m1", NOW, SETTLE)

        self.assertEqual(result.actions, {"scan"})


if __name__ == "__main__":
    unittest.main()
