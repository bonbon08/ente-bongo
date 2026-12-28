# 🦆 Tipp-Ente (ente-bongo)

**Deutsch** | [English](README.en.md)

<p align="center">
  <img src="docs/ente-bongo.gif" alt="Die Tipp-Ente pickt auf ihre Tastatur" width="192">
</p>

Eine kleine Pixel-Ente, die – wie Bongo Cat –
auf deinem Bildschirm sitzt und bei **jedem Tastendruck** mit dem Schnabel auf ihre eigene
Tastatur pickt. Alles außer der Ente, ihrem Tisch und ihrer Tastatur ist durchsichtig.

*English: A tiny transparent desktop pet for Linux (GTK 3). A pixel duck sits on top of all
windows and pecks its keyboard whenever you press a key. See [Technical write-up](docs/TECHNICAL.md).*

## Funktionen

- **Reagiert auf echte Tasten:** systemweit, egal welches Programm gerade den Fokus hat
- **Pickt in die richtige Reihe:** Q–P-Reihe → hintere Taste, A–L → mittlere Taste,
  Y–M und Leertaste → vordere Taste, alle anderen Tasten zufällig
- **Gehaltene Taste:** Der Schnabel bleibt unten, bis du loslässt
- **Schnelles Tippen:** Die Ente richtet sich zwischendurch nicht ganz auf, Funken sprühen
- **Schläft ein** nach 30 Sekunden ohne Tippen (mit aufsteigenden Z's) und blinzelt ab und zu
- **Durchsichtig und unaufdringlich:** kein Rahmen, immer im Vordergrund, auf allen
  Arbeitsflächen, nicht in der Taskleiste, nimmt nie den Tastaturfokus.
  Durch die durchsichtigen Stellen kannst du hindurchklicken
- **Merkt sich** Position und Größe
- **Hot-Plug:** Neu angesteckte Tastaturen werden nach spätestens 3 s erkannt
- **Demo-Modus:** Ist keine Tastatur lesbar, pickt sie von selbst

## Installation

### Arch Linux

Fertiges Paket von der [Releases-Seite](https://github.com/bonbon08/ente-bongo/releases)
herunterladen und installieren:

```sh
sudo pacman -U ente-bongo-1.0.0-2-any.pkg.tar.zst
```

Oder selbst aus dem Repo bauen:

```sh
git clone https://github.com/bonbon08/ente-bongo.git
cd ente-bongo
makepkg -si
```

### Andere Distributionen

Benötigt Python 3, PyGObject, pycairo und GTK 3. Zum Beispiel:

| Distribution  | Pakete                                         |
|---------------|------------------------------------------------|
| Debian/Ubuntu | `python3-gi python3-gi-cairo gir1.2-gtk-3.0`   |
| Fedora        | `python3-gobject python3-cairo gtk3`           |

Dann einfach starten:

```sh
python3 ente.py
```

### Berechtigung für die Tastatur

Die Ente liest Tastendrücke direkt aus `/dev/input`. Dafür muss dein Benutzer in der Gruppe
`input` sein:

```sh
sudo usermod -aG input "$USER"
# danach ab- und wieder anmelden
```

Ohne diese Berechtigung startet die Ente im Demo-Modus und meldet das im Terminal.

## Bedienung

| Aktion                          | Wirkung                                     |
|---------------------------------|---------------------------------------------|
| Linke Maustaste ziehen          | Ente verschieben                            |
| Mausrad hoch / runter           | Größer / kleiner                            |
| Rechte Maustaste                | Menü: Größer, Kleiner, Beenden              |
| `Strg+C` im Terminal / `kill`   | Beenden (Position wird trotzdem gespeichert) |

Einstellungen landen in `~/.config/ente_bongo.json`.

### Autostart

Das Arch-Paket installiert einen Autostart-Eintrag unter `/etc/xdg/autostart/`. Die Ente
startet also bei jeder Anmeldung. Abschalten für deinen Benutzer:

```sh
mkdir -p ~/.config/autostart
printf '[Desktop Entry]\nHidden=true\n' > ~/.config/autostart/ente-bongo.desktop
```

Oder in GNOME Tweaks unter „Autostart“.

## Kompatibilität

| Umgebung                          | Status                                            |
|-----------------------------------|---------------------------------------------------|
| GNOME (Wayland, über XWayland)    | ✅ getestet                                        |
| X11-Desktops mit Compositor       | ✅ sollte funktionieren                            |
| X11 ohne Compositor               | ⚠️ läuft, aber Hintergrund nicht durchsichtig      |
| Wayland ohne XWayland             | ❌ nicht unterstützt                               |

Die App erzwingt `GDK_BACKEND=x11`, weil Wayland-Fenstern unter GNOME weder „immer im
Vordergrund“ noch eine feste Position erlaubt ist. Mehr dazu im
[Technical write-up](docs/TECHNICAL.md#warum-xwayland).

## Datenschutz

Die Ente liest **alle** Tastendrücke mit, so wie jedes Bongo-Cat-Programm. Sie wertet davon
nur aus, *ob* eine Taste gedrückt oder losgelassen wurde und in welcher Tastaturreihe sie
liegt. Es wird **nichts gespeichert, protokolliert oder über das Netzwerk gesendet**.
Der gesamte Code steckt in einer einzigen Datei ([`ente.py`](ente.py)) und lässt sich in
wenigen Minuten prüfen.

## Entwicklung

```
ente.py                 die komplette App
ente-bongo.desktop      Starter für App-Menü und Autostart
ente-bongo.svg          Icon (aus den Enten-Pixeln erzeugt)
PKGBUILD                Arch-Paket
ente-bongo.install      Hinweise nach der Paketinstallation
tools/render_preview.py rendert docs/ente-bongo.gif (braucht ImageMagick)
docs/TECHNICAL.md       Technical write-up
```

Nach Änderungen an Dateien, die ins Paket gehen, die Prüfsummen im `PKGBUILD` mit
`makepkg -g` aktualisieren, `pkgrel` bzw. `pkgver` hochzählen und neu bauen.

Ursprünglich lief die Ente auf einer 16×16-LED-Matrix mit MicroPython. Die Pixelgrafik und
die Animationslogik stammen aus dieser Version.

## Lizenz

[MIT](LICENSE) © 2026 bonbon

Die Pixelgrafik der Ente ist eigene Arbeit und steht ebenfalls unter der MIT-Lizenz.
Dieses Projekt ist ein unabhängiges Fanprojekt und steht in keiner Verbindung zu Bongo Cat
oder dessen Urhebern. „Bongo Cat“ wird nur zum Vergleich genannt.
