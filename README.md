# Library Watch

Kodi-Addon (`service.library-watch`), das die Videobibliothek aktuell hält. Linux, Kodi 19+.

- Hört per inotify auf Änderungen in den lokalen Videoquellen, ohne weitere Abhängigkeiten.
- Wartet, bis eine Weile nichts mehr passiert (Ruhezeit, Standard 30 s), und vergleicht dann die
  Dateiliste mit der vom letzten Mal. Neue, fertig kopierte Dateien lösen einen Scan der Quelle aus,
  gelöschte ein Bereinigen.
- Vergleicht zusätzlich alle 15 min, falls eine Änderung unbemerkt blieb. Neue Ordner werden dabei
  in jedem Fall überwacht, auch die, die Samba unter einem Hilfsnamen anlegt und umbenennt.
- Bereinigt nie direkt nach dem Einstecken einer Platte und nie, wenn die meisten Dateien auf
  einmal fehlen. Wartet, solange Kodi scannt oder ein Video läuft.

Design: [docs/superpowers/specs/2026-12-24-library-watch-design.md](docs/superpowers/specs/2026-12-24-library-watch-design.md)

## Tests

```
python3 -m unittest discover -s tests -t .
```

`tests/test_kodi.py` braucht `Kodistubs` (`pip install Kodistubs`), sonst wird er übersprungen.

## Installieren

Ordner als `service.library-watch` nach `~/.kodi/addons/` (LibreELEC: `/storage/.kodi/addons/`)
kopieren, Kodi neu starten oder `UpdateLocalAddons`, dann das Addon unter
Add-ons → Meine Add-ons → Dienste aktivieren.
