# Library Watch

A Kodi service add-on that keeps the video library up to date on its own. When files are copied
to a video source, the library gets updated once the copy is complete. When files are deleted, it
gets cleaned.

Made for Linux (LibreELEC, Kodi 19 and later) with local video sources, for example a USB disk that
is shared over Samba.

## Download

Get `service.library-watch-<version>.zip` from the
[latest release](https://github.com/Sekisback/kodi-library-watch/releases/latest), then in Kodi:
Add-ons → Install from zip file. Kodi asks to allow unknown sources the first time.

## How it works

- **inotify as an alarm clock.** The add-on listens for changes in all directories of the local video
  sources. It uses inotify directly, without further dependencies.
- **Quiet time, then compare.** After a change it waits until nothing has changed for a while
  (30 s by default) and compares the files with how they looked the last time. Only video files
  count. New files that are completely copied start a scan of the source, missing files a clean.
  Copying a whole season causes one scan, not one per episode.
- **Safety net.** The files are compared every 15 minutes anyway, in case a change went unnoticed.
  Every comparison also brings the watched directories in line with the real ones, so the watching
  repairs itself.
- **Samba.** Samba (4.22 and probably earlier) creates a new directory under a temporary name
  (`.::TMPNAME:D:…`) and renames it right away. New directories get watched however they come in.
- **Careful cleaning.** No clean right after a disk was plugged in or remounted, and none when most
  files of a source vanish at once.
- **Kodi first.** Nothing starts while Kodi scans or a video plays.

Network sources (`smb://`, `nfs://`, …) are not watched. The music library is not covered.

## Settings

| Setting | Default | |
|---|---|---|
| Quiet time | 30 s | How long nothing may change before the files are compared |
| Look anyway every | 15 min | Safety net |
| Clean library when files are deleted | on | |

## Development

```
python3 -m unittest discover -s tests -t .
```

`tests/test_kodi.py` needs `Kodistubs` (`pip install Kodistubs`) and is skipped otherwise.
The other tests need nothing but Linux; they use real directories and real inotify.

Build the installable zip:

```
git archive --format=zip --prefix=service.library-watch/ -o service.library-watch-$(git describe --tags).zip HEAD addon.xml service.py LICENSE README.md resources
```

Design notes (German): [docs/superpowers/specs/2026-12-24-library-watch-design.md](docs/superpowers/specs/2026-12-24-library-watch-design.md)

## Why not Library Refresh

This add-on replaces [Library Refresh](https://github.com/LinogeFly/kodi-library-refresh), which
builds on watchdog 0.10.2. watchdog does not watch directories that Samba creates under a temporary
name, and Library Refresh starts a scan as soon as a file is created, before it is copied
completely.

## License

MIT
