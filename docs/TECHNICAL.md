# Technical write-up: Tipp-Ente

Wie aus einer MicroPython-Animation für eine 16×16-LED-Matrix eine durchsichtige
Desktop-App für Linux wurde, die auf jeden Tastendruck reagiert.

## Inhalt

1. [Herkunft](#herkunft)
2. [Architektur](#architektur)
3. [Tastatur: direkt aus /dev/input](#tastatur-direkt-aus-devinput)
4. [Animation](#animation)
5. [Fenster und Durchsichtigkeit](#fenster-und-durchsichtigkeit)
6. [Warum XWayland](#warum-xwayland)
7. [Zustand, Beenden, Konfiguration](#zustand-beenden-konfiguration)
8. [Paketierung](#paketierung)
9. [Grenzen und Ideen](#grenzen-und-ideen)

## Herkunft

Die erste Version lief als MicroPython-Programm auf einer 16×16-RGB-LED-Matrix. Ein
Python-Skript auf dem PC schickte pro Tastendruck ein Zeichen über die serielle Schnittstelle:
`q`, `a` oder `y` für die Tastaturreihe, `k` für sonstige Tasten, `l` beim Loslassen und jede
Sekunde ein Lebenszeichen. Kam fünf Sekunden lang nichts, wechselte die Ente in einen
Demo-Modus.

Für die Desktop-Version blieb das Herzstück unverändert: die Pixelgrafik (als ASCII-Art im
Quelltext), die Kopfhaltungen und die Zustandsmaschine des Pickens. Ausgetauscht wurden die
beiden Enden:

| Matrix-Version                      | Desktop-Version                                  |
|-------------------------------------|--------------------------------------------------|
| Tasten per serieller Schnittstelle  | Tasten direkt aus `/dev/input` (evdev)           |
| `matrix.set()` / `matrix.show()`    | Pixel-Dictionary, gezeichnet mit cairo in GTK    |
| schwarzer Hintergrund = LED aus     | schwarzer Hintergrund = durchsichtig             |
| Funken verblassen zu Schwarz        | Funken verblassen über den Alphakanal            |
| `time.ticks_ms()` / `sleep_ms()`    | `time.monotonic()` und `GLib.timeout_add()`      |
| Lebenszeichen-Protokoll             | entfällt, gehaltene Tasten werden direkt gezählt |

## Architektur

Alles steckt in einer Datei, `ente.py`, mit drei Klassen:

```
           /dev/input/eventN                       GTK-Hauptschleife (alle 30 ms)
                  │                                          │
          ┌───────▼────────┐   hits, pressed   ┌─────────────▼─────────────┐
          │   Keyboards    │──────────────────▶│           Duck            │
          │ scan() / read()│                   │ update(): Zustand + Pixel │
          └────────────────┘                   └─────────────┬─────────────┘
                                                             │ pixels {(x,y): rgba}
                                               ┌─────────────▼─────────────┐
                                               │        DuckWindow         │
                                               │ on_draw(): cairo-Rechtecke│
                                               └───────────────────────────┘
```

- **`Keyboards`** findet Tastaturen, liest ihre Events nicht blockierend und liefert pro Bild
  die Liste neuer Tastendrücke (als Reihe 0–2) sowie die Menge gerade gehaltener Tasten.
- **`Duck`** ist die von der Matrix übernommene Animationslogik. Sie kennt weder GTK noch
  Linux-Eingabegeräte und erzeugt pro Bild ein Dictionary `(x, y) → (r, g, b, a)`. Dadurch
  lässt sie sich auch ohne Fenster betreiben. `tools/render_preview.py` nutzt genau das, um
  mit einer vorgespielten Tastenfolge das GIF in der README zu rendern.
- **`DuckWindow`** ist das GTK-Fenster: Takt, Zeichnen, Maus, Menü, Konfiguration.

Die App braucht außer GTK, PyGObject und pycairo keine Bibliotheken.

## Tastatur: direkt aus /dev/input

### Warum nicht über GTK oder X11?

Ein Fenster bekommt Tastendrücke nur, solange es den Fokus hat. Die Ente soll aber auf das
Tippen in *anderen* Programmen reagieren. Unter X11 ginge das über XInput2 oder XRecord,
unter Wayland aber gar nicht: Das Protokoll verhindert bewusst, dass ein Programm die Tasten
eines anderen mitliest.

Der einzige Weg, der unter X11 *und* Wayland funktioniert, ist eine Ebene tiefer: die
evdev-Geräte des Kernels unter `/dev/input/eventN`. Sie gehören `root:input` mit Rechten
`0660`. Ein Benutzer in der Gruppe `input` kann sie also lesen, ohne root-Rechte.

### Tastaturen finden

`/proc/bus/input/devices` listet alle Eingabegeräte als Blöcke:

```
N: Name="AT Translated Set 2 keyboard"
H: Handlers=sysrq kbd leds event3
B: KEY=402000000 3803078f800d001 feffffdfffefffff fffffffffffffffe
```

`B: KEY=` ist eine Bitmaske aller Tastencodes, die das Gerät melden kann, als 64-Bit-Hexwörter
mit dem höchstwertigen Wort zuerst. Die App setzt die Wörter (jeweils auf 16 Stellen
aufgefüllt) zu einer großen Zahl zusammen und prüft die Bits für `KEY_Q` (16), `KEY_A` (30)
und `KEY_SPACE` (57). Nur Geräte mit allen dreien gelten als Tastatur. So fallen Mäuse,
Power-Buttons, Lautstärketasten und Webcams heraus, die ebenfalls `EV_KEY` melden.

Aus der `H: Handlers=`-Zeile kommt der Name des `eventN`-Geräts. Viele Tastaturen erscheinen
als mehrere Geräte (z. B. eines für Multimedia-Tasten), deshalb öffnet die App alle passenden.

`scan()` läuft alle drei Sekunden erneut und öffnet nur Geräte, die noch nicht offen sind.
Das ist das ganze Hot-Plug. Wird eine Tastatur abgezogen, schlägt `os.read()` mit `ENODEV`
fehl. Die App schließt dann den Deskriptor und vergisst die gehaltenen Tasten.

### Events lesen

Jedes Event ist eine `struct input_event`:

```c
struct input_event {
    struct timeval time;   /* 2 × long */
    __u16 type;
    __u16 code;
    __s32 value;
};
```

Auf 64-Bit-Systemen sind das 24 Byte, in Python `struct.Struct("llHHi")`. Pro Bild prüft ein
`select()` mit Timeout 0, welche Geräte Daten haben. Von denen liest die App bis zu 64 Events
auf einmal mit `O_NONBLOCK`. Ausgewertet werden nur `EV_KEY`-Events mit Code < `0x100`
(darüber liegen Maus- und Joystick-Tasten):

| `value` | Bedeutung        | Reaktion                                            |
|---------|------------------|-----------------------------------------------------|
| 1       | gedrückt         | Reihe nachschlagen, Pick einreihen, als gehalten merken |
| 0       | losgelassen      | aus den gehaltenen Tasten entfernen                 |
| 2       | Autorepeat       | ignoriert                                           |

Gehaltene Tasten liegen als Menge von `(gerät, code)`-Paaren vor. Gleichzeitig gedrückte
Tasten auf zwei Tastaturen kommen sich so nicht in die Quere, und ein verlorenes
Loslassen-Event kann den Zähler nicht dauerhaft verfälschen. Das war in der Matrix-Version
der Grund für das Lebenszeichen-Protokoll.

### Tastencodes auf Reihen abbilden

evdev liefert *physische* Tastencodes, unabhängig vom eingestellten Layout. Die Zuordnung
folgt den Reihen der Tastatur:

| Codes          | Tasten (deutsches Layout) | Reihe | Kopfhaltung |
|----------------|---------------------------|-------|-------------|
| 16–27          | Q W E R T Z U I O P Ü +   | 0     | hinten      |
| 30–40          | A S D F G H J K L Ö Ä     | 1     | Mitte       |
| 44–53, 57      | Y X C V B N M , . - ␣     | 2     | vorne       |
| alle anderen   | Zahlen, Enter, Shift, …   | zufällig | –        |

Weil die Codes physisch sind, stimmt die Zuordnung für jedes Layout: Die Ente pickt immer in
die Reihe, in der dein Finger war.

## Animation

### Grafik

Ente, Tisch und Tastatur sind als 16 Zeilen à 16 Zeichen im Quelltext definiert. Jedes
Zeichen steht für eine Farbe, `.` ist durchsichtig. Der Kopf ist davon getrennt und hat sechs
Haltungen: aufrecht, halb unten, schlafend und je eine Haltung pro Tastaturreihe. Beim Start
werden Körper und Haltungen einmal in Pixellisten umgerechnet.

### Pick-Zustandsmaschine

Ein Pick dauert vier Bilder (120 ms) und folgt `PECK = (1, 2, 2, 1)`: halb runter, zwei Bilder
unten auf der Taste, halb hoch. `step == 4` heißt Ruhe (Kopf aufrecht).

- Neue Tastendrücke kommen in eine Warteschlange mit maximal **6** Einträgen. Bei sehr
  schnellem Tippen holt die Ente also nicht minutenlang nach, sondern lässt Picks fallen.
- Ein neuer Pick startet, sobald der alte im letzten Bild ist. Startet er aus diesem Bild
  heraus, beginnt er bei `step = 1` statt 0. Die Ente geht also direkt wieder runter, ohne
  sich aufzurichten. So wirkt schnelles Tippen flüssig.
- Ist eine Taste gehalten und die Ente unten (`step == 2`), bleibt `step` stehen. Kommt
  währenddessen eine neue Taste, geht der Kopf kurz halb hoch und auf die neue Taste.
- Im ersten Bild unten auf einer Taste leuchtet die Taste gelb, und drei Funken mit
  zufälliger Richtung starten. Jeder Funke lebt 6 Bilder und verblasst über den Alphakanal.

### Leerlauf

- **Blinzeln:** In Ruhe mit 1 % Wahrscheinlichkeit pro Bild, für 4 Bilder.
- **Schlafen:** 30 s ohne Tastendruck (gehaltene Tasten zählen als Aktivität). Der Kopf
  dreht sich nach hinten, alle 40 Bilder steigt ein „Z“ auf und driftet nach rechts.
- **Demo-Modus:** Ist keine Tastatur offen, startet mit 1 % pro Bild eine Salve von 20–120
  Bildern, in der mit 30 % pro Bild eine zufällige Taste gepickt wird.

## Fenster und Durchsichtigkeit

### Durchsichtiger Hintergrund

Damit ein GTK-3-Fenster echte Transparenz bekommt, braucht es:

1. ein **RGBA-Visual** (`screen.get_rgba_visual()`) und einen laufenden Compositor
   (`screen.is_composited()`). Fehlt der Compositor, warnt die App und zeichnet trotzdem.
2. `set_app_paintable(True)`, damit GTK keinen Theme-Hintergrund malt.
3. im `draw`-Handler einmal `OPERATOR_SOURCE` mit `rgba(0, 0, 0, 0)` malen. Das *ersetzt*
   den Fensterinhalt durch volle Durchsichtigkeit, statt nur darüber zu malen. Danach wird
   mit `OPERATOR_OVER` jedes Pixel als `scale × scale`-Rechteck gezeichnet.

Mit 16 × 16 Pixeln und höchstens ~130 gefüllten Rechtecken pro Bild kostet das bei 33 Bildern
pro Sekunde praktisch nichts.

### Durchklicken

Sichtbar durchsichtig ist nicht dasselbe wie für die Maus durchsichtig. Ohne weiteres würde
das ganze Rechteck Klicks schlucken. Die App setzt deshalb eine **Input-Shape**
(`input_shape_combine_region`): eine `cairo.Region` aus allen Zellen, die in irgendeinem
Bild belegt sein können (Körper, Tisch, Tastatur und alle Kopfhaltungen). Nur dort nimmt das
Fenster Mausklicks an, überall sonst landen sie im Fenster darunter. Bei jeder
Größenänderung wird die Region neu berechnet.

### Fenster-Hinweise

| Aufruf                         | Zweck                                                |
|--------------------------------|------------------------------------------------------|
| `set_decorated(False)`         | kein Rahmen, keine Titelleiste                       |
| `set_keep_above(True)`         | immer im Vordergrund                                 |
| `stick()`                      | auf allen Arbeitsflächen                             |
| `set_skip_taskbar_hint(True)`  | nicht in Taskleiste / Dash                           |
| `set_skip_pager_hint(True)`    | nicht im Arbeitsflächen-Umschalter                   |
| `set_accept_focus(False)`      | nimmt nie den Tastaturfokus, auch nicht beim Klicken |
| `set_type_hint(UTILITY)`       | kleines Hilfsfenster, kein Hauptfenster              |

`set_accept_focus(False)` ist entscheidend. Sonst würde ein Klick auf die Ente den Fokus aus
dem Editor holen, in dem man gerade tippt.

Verschieben läuft über `begin_move_drag()`. Damit übernimmt der Fenstermanager das Ziehen,
und es fühlt sich an wie bei jedem anderen Fenster.

## Warum XWayland

Unter GNOME-Wayland gibt es für normale Programme keine Möglichkeit,

- ein Fenster **immer im Vordergrund** zu halten (`set_keep_above` wird ignoriert),
- ein Fenster an eine **bestimmte Position** zu setzen (`move` wird ignoriert), und
- eine eigene Position wieder **auszulesen** (`get_position` liefert immer 0, 0).

Das `wlr-layer-shell`-Protokoll, über das Panels und Overlays unter Sway, Hyprland oder KDE
genau das dürfen, implementiert GNOME nicht. Die App setzt deshalb vor dem Import von GTK
`GDK_BACKEND=x11` (per `setdefault`, man kann es also überschreiben) und läuft über XWayland.
Dort setzt Mutter die EWMH-Hinweise `_NET_WM_STATE_ABOVE` und `_NET_WM_STATE_STICKY` wie
unter X11 um.

Die Tastaturerkennung ist davon unabhängig. Sie liest `/dev/input` direkt und funktioniert
unter jedem Display-Server.

## Zustand, Beenden, Konfiguration

`~/.config/ente_bongo.json` (bzw. `$XDG_CONFIG_HOME`) speichert `x`, `y` und `scale`. Die
Position wird bei jedem `configure-event` mitgeschrieben, nicht erst beim Beenden. Beim
`destroy` ist das Fenster bereits abgemeldet, und `get_position()` liefert dann 0, 0.

`SIGINT` und `SIGTERM` werden über `GLibUnix.signal_add` in der GLib-Hauptschleife
behandelt, mit Rückfall auf das ältere `GLib.unix_signal_add`. So beendet sich die App auch
bei `Strg+C` oder beim Abmelden sauber und speichert ihren Zustand. Ein Python-
`signal.signal()`-Handler würde während `Gtk.main()` erst beim nächsten Python-Aufruf laufen.

Beim ersten Start ohne Konfiguration sitzt die Ente unten rechts im Arbeitsbereich des
primären Monitors.

## Paketierung

Das `PKGBUILD` baut ein architekturunabhängiges Paket (`arch=('any')`):

| Datei im Paket                                        | Herkunft             |
|-------------------------------------------------------|----------------------|
| `/usr/bin/ente-bongo`                                 | `ente.py`            |
| `/usr/share/applications/ente-bongo.desktop`          | App-Menü             |
| `/etc/xdg/autostart/ente-bongo.desktop`               | Autostart            |
| `/usr/share/icons/hicolor/scalable/apps/ente-bongo.svg` | Icon               |
| `/usr/share/licenses/ente-bongo/LICENSE`              | MIT-Lizenz           |

Das Icon ist kein gezeichnetes Bild. Es wird aus denselben Pixel-Daten wie die Ente erzeugt:
ein `<rect>` pro Pixel mit `shape-rendering="crispEdges"`, damit es in jeder Größe scharf
bleibt. `ente-bongo.install` erinnert nach der Installation an die Gruppe `input`.

## Grenzen und Ideen

- **32-Bit-Systeme:** Das Event-Format `llHHi` passt nur zum 64-Bit-Layout der
  `struct input_event` und ist auf 32-Bit-Systemen nicht getestet.
- **Kein natives Wayland:** Auf Compositoren mit `wlr-layer-shell` (Sway, Hyprland, KDE)
  könnte die App über `gtk-layer-shell` nativ laufen. Das ist noch nicht eingebaut.
- **Berechtigung:** Die Gruppe `input` erlaubt das Lesen *aller* Eingabegeräte. Eine engere
  Alternative wäre eine udev-Regel mit `uaccess` nur für Tastaturen, oder ein kleiner
  Systemdienst, der nur „Taste in Reihe X gedrückt“ weitergibt.
- **Mehrere Monitore / HiDPI:** Die Größe ist in ganzen Bildschirmpixeln pro Entenpixel
  einstellbar (2–32). Eine automatische Anpassung an den Skalierungsfaktor fehlt.
- **Ideen:** Mausklicks als Flügelschlag, andere Tiere, Farbthemen, Zähler der Tastendrücke.
