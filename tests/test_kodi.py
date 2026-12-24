import unittest

try:
    from resources.lib.kodi import splitMultipaths
except ImportError:  # Kodistubs not installed
    splitMultipaths = None


@unittest.skipIf(splitMultipaths is None, "needs Kodistubs")
class SplitMultipathsTest(unittest.TestCase):
    def test_splitsMultipath(self):
        paths = ["multipath://%2fmedia%2fa%2f/%2fmedia%2fb%2f/", "/media/c/"]

        self.assertEqual(splitMultipaths(paths), ["/media/a/", "/media/b/", "/media/c/"])
