# Changelog

## 1.0.0-2 – 2026-10-26

- Autorenangabe auf „bonbon“ geändert, Hinweis zu Bongo Cat ergänzt (nur Paket und Doku,
  keine Änderung am Programm)

## 1.0.0 – 2026-10-26

Erste Veröffentlichung als Desktop-App.

- Portierung der Tipp-Ente von einer 16×16-LED-Matrix (MicroPython) auf eine GTK-3-Desktop-App
- Durchsichtiges, rahmenloses Fenster, immer im Vordergrund, auf allen Arbeitsflächen,
  nimmt nie den Tastaturfokus
- Systemweite Tastenerkennung direkt über `/dev/input` (evdev), ohne Zusatzbibliotheken,
  inklusive Hot-Plug von Tastaturen
- Klicks gehen durch die durchsichtigen Stellen hindurch
- Verschieben per Ziehen, Größe per Mausrad, Menü per Rechtsklick;
  Position und Größe werden gespeichert
- Demo-Modus, wenn keine Tastatur lesbar ist
- Arch-Linux-Paket mit App-Menü-Eintrag, Icon und Autostart
