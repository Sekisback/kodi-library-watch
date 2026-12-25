"""The parts of Kodi the add-on needs, in one place."""

import json
from typing import List, Set
from urllib.parse import unquote

import xbmc


def _rpc(method: str, params: dict) -> dict:
    request = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
    return json.loads(xbmc.executeJSONRPC(json.dumps(request)))


def splitMultipaths(paths: List[str]) -> List[str]:
    result = []
    for path in paths:
        if path.startswith("multipath://"):
            result.extend(unquote(p) for p in path[len("multipath://") :].split("/") if p)
        else:
            result.append(path)
    return result


class Kodi:
    def sources(self) -> List[str]:
        """Video sources on the local file system (network sources can't be watched)."""

        response = _rpc("Files.GetSources", {"media": "video"})
        paths = [s["file"] for s in response.get("result", {}).get("sources", [])]
        return [p for p in splitMultipaths(paths) if p.startswith("/")]

    def extensions(self) -> Set[str]:
        return {e.lower() for e in xbmc.getSupportedMedia("video").split("|") if e}

    def isBusy(self) -> bool:
        return xbmc.getCondVisibility("Library.IsScanningVideo") or xbmc.getCondVisibility("Player.HasVideo")

    def scan(self, path: str):
        _rpc("VideoLibrary.Scan", {"directory": path, "showdialogs": False})

    def clean(self, path: str):
        # Kodi silently ignores the call unless content is the type set on the directory
        # ("video" if it has none). There is no way to ask for that type, so try them all.
        for content in ("tvshows", "movies", "musicvideos", "video"):
            _rpc("VideoLibrary.Clean", {"directory": path, "showdialogs": False, "content": content})
            if xbmc.getCondVisibility("Library.IsScanningVideo"):  # Also true while cleaning
                break
