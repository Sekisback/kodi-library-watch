import json
import unittest
from unittest import mock

try:
    from resources.lib import kodi
except ImportError:  # Kodistubs not installed
    kodi = None


@unittest.skipIf(kodi is None, "needs Kodistubs")
class SplitMultipathsTest(unittest.TestCase):
    def test_splitsMultipath(self):
        paths = ["multipath://%2fmedia%2fa%2f/%2fmedia%2fb%2f/", "/media/c/"]

        self.assertEqual(kodi.splitMultipaths(paths), ["/media/a/", "/media/b/", "/media/c/"])


class FakeXbmc:
    """Like Kodi, cleans a directory only if the content type is the one set on it."""

    def __init__(self, content):
        self.content = content
        self.cleaned = []
        self.rejected = 0

    def executeJSONRPC(self, request):
        params = json.loads(request)["params"]
        if self.cleaned:
            self.rejected += 1  # Kodi logs an error while a clean is running
        elif params["content"] == self.content:
            self.cleaned.append(params["directory"])
        return '{"id": 1, "jsonrpc": "2.0", "result": "OK"}'

    def getCondVisibility(self, condition):
        return condition == "Library.IsScanningVideo" and bool(self.cleaned)


@unittest.skipIf(kodi is None, "needs Kodistubs")
class CleanTest(unittest.TestCase):
    def test_cleansSourceOfAnyContent(self):
        # "video" matches sources without a content type of their own
        for content in ("tvshows", "movies", "musicvideos", "video"):
            with self.subTest(content=content):
                xbmc = FakeXbmc(content)
                with mock.patch.object(kodi, "xbmc", xbmc):
                    kodi.Kodi().clean("/media/a/")

                self.assertEqual(xbmc.cleaned, ["/media/a/"])
                self.assertEqual(xbmc.rejected, 0)
