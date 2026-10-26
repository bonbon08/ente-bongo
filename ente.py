#!/usr/bin/env python3
# Tipp-Ente als kleine Desktop-App (GTK 3), wie Bongo Cat: Eine Ente sitzt immer im Vordergrund
# auf dem Bildschirm und pickt bei jedem Tastendruck mit dem Schnabel auf ihre Tastatur. Alles
# ausser der Ente, dem Tisch und der Tastatur ist durchsichtig.
# Die Tasten werden systemweit direkt aus /dev/input gelesen (Benutzer muss in der Gruppe "input"
# sein). Obere Buchstabenreihe -> hintere Taste, mittlere -> mittlere, untere und Leertaste ->
# vordere, sonstige zufaellig. Solange eine Taste gehalten wird, bleibt der Schnabel unten.
# Ist keine Tastatur lesbar, pickt sie im Demo-Modus von selbst, nach langer Pause schlaeft sie ein.
# Bedienung: linke Maustaste ziehen = verschieben, Mausrad = Groesse, rechte Maustaste = Menue.
import os, sys, json, time, random, struct, select, signal

# GNOME unter Wayland erlaubt Fenstern weder "immer oben" noch eine feste Position, deshalb XWayland
os.environ.setdefault("GDK_BACKEND", "x11")

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_foreign("cairo")
from gi.repository import Gtk, Gdk, GLib
import cairo

W = H = 16
FRAME_MS = 30
SLEEP_AFTER = 30000  # ms ohne Tastendruck -> einschlafen
RESCAN_MS = 3000     # so oft nach neu angesteckten Tastaturen schauen
# Ablauf eines Picks: Kopfhaltung pro Bild (1 = halb unten, 2 = unten auf der Taste)
PECK = (1, 2, 2, 1)
CONFIG = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")),
                      "ente_bongo.json")

# Stockente nach Vorlage des Benutzers (9x10 Pixel), hier nur der Koerper ohne Kopf und Hals.
# G = Gefieder, T = Schwanz, D = Fluegellinie, F = Fuesse, d = Tisch, K/k = Tastatur
ART = (
    "................",
    "................",
    "................",
    "................",
    "................",
    "................",
    "................",
    ".T..............",
    ".TTTDGGG........",
    ".TTDGGGGG.......",
    ".TGGDDGGG.......",
    "..GGGGGG..KKKKKK",
    ".....F.F.KkKkKkK",
    "dddddddddddddddd",
    "dddddddddddddddd",
    "dddddddddddddddd",
)
# Kopf und Hals je Haltung, "." = durchsichtig; W/B = Auge (weiss ueber blau), O = Schnabel
HEAD = (
    (   # 0: aufrecht, wie in der Vorlage
        "................",
        "................",
        "................",
        ".....GG.........",
        "....GGWG........",
        "....GGBGO.......",
        "....GGGG........",
        ".....GG.........",
    ),
    (   # 1: halb unten
        "................",
        "................",
        "................",
        "................",
        "................",
        "........GG......",
        ".......GGWG.....",
        "......GGGBGO....",
        ".......GGGG.....",
    ),
    (   # 2: unten auf der hinteren Taste (obere Tastaturreihe), duenner Hals
        "................",
        "................",
        "................",
        "................",
        "................",
        "................",
        "................",
        "...........GG...",
        "........GGGGWG..",
        "..........GGBGO.",
        "..........GGGGO.",
    ),
    (   # 3: schlafend, Kopf nach hinten gedreht, Auge zu
        "................",
        "................",
        "................",
        "................",
        "....GG..........",
        "...GGGG.........",
        "..ODGGG.........",
        "...GGGG.........",
    ),
    (   # 4: unten auf der mittleren Taste (mittlere Tastaturreihe)
        "................",
        "................",
        "................",
        "................",
        "................",
        "................",
        "................",
        ".........GG.....",
        "........GGWG....",
        "..........BGO...",
        "..........GGO...",
    ),
    (   # 5: unten auf der vorderen Taste (untere Reihe und Leertaste), Schnabel nach unten
        "................",
        "................",
        "................",
        "................",
        "................",
        "................",
        "................",
        "........GGG.....",
        "........GGWG....",
        "..........BG....",
        "..........OO....",
    ),
)
COL = {"G": (60, 190, 40), "T": (255, 175, 95), "D": (165, 95, 20), "F": (255, 110, 20),
       "W": (255, 255, 255), "B": (70, 110, 255), "O": (255, 110, 20),
       "d": (120, 60, 20), "K": (60, 60, 70), "k": (110, 110, 125)}
# Drei Tasten von hinten nach vorne, wie die Reihen der echten Tastatur: Kopfhaltung,
# Pixel der Taste und Mitte fuer die Funken
KEYS = ((2, ((14, 11), (15, 11), (14, 12), (15, 12)), 14.5),
        (4, ((12, 11), (13, 11), (12, 12), (13, 12)), 12.5),
        (5, ((10, 11), (11, 11), (10, 12), (11, 12)), 10.5))
HIT_COL = (255, 230, 80)
SPARK_COL = (255, 220, 60)
Z_COL = (120, 140, 255)

# Linux-Tastencodes (input-event-codes.h) -> Reihe der Ente; deutsches Layout: Y liegt unten
ROWS = {}
ROWS.update({c: 0 for c in range(16, 28)})          # Q W E R T Z U I O P Ue +
ROWS.update({c: 1 for c in range(30, 41)})          # A S D F G H J K L Oe Ae
ROWS.update({c: 2 for c in (*range(44, 54), 57)})   # Y X C V B N M , . - Leertaste
EV_KEY = 1
EVENT = struct.Struct("llHHi")  # struct input_event: timeval, type, code, value

BG = {}
for y, row in enumerate(ART):
    for x, ch in enumerate(row):
        if ch != ".":
            BG[x, y] = COL[ch]
POSES = [[(x, y, COL[ch]) for y, row in enumerate(art) for x, ch in enumerate(row) if ch != "."]
         for art in HEAD]


def ticks_ms():
    return int(time.monotonic() * 1000)


class Keyboards:
    # liest Tastendruecke aller Tastaturen direkt aus /dev/input
    def __init__(self):
        self.fds = {}       # Geraetepfad -> Dateideskriptor
        self.pressed = set()
        self.denied = False
        self.scan()

    def scan(self):
        try:
            with open("/proc/bus/input/devices") as f:
                blocks = f.read().split("\n\n")
        except OSError:
            return
        for block in blocks:
            handlers, keys = [], 0
            for line in block.splitlines():
                if line.startswith("H: Handlers="):
                    handlers = line.split("=", 1)[1].split()
                elif line.startswith("B: KEY="):
                    keys = int("".join(w.rjust(16, "0") for w in line.split("=", 1)[1].split()), 16)
            # echte Tastatur: hat Q, A und Leertaste
            if not all(keys >> c & 1 for c in (16, 30, 57)):
                continue
            for h in handlers:
                if h.startswith("event"):
                    path = "/dev/input/" + h
                    if path not in self.fds:
                        try:
                            self.fds[path] = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
                        except PermissionError:
                            self.denied = True
                        except OSError:
                            pass

    def read(self):
        # neue Tastendruecke als Liste der Tasten (0-2)
        hits = []
        if not self.fds:
            return hits
        ready, _, _ = select.select(list(self.fds.values()), [], [], 0)
        for path, fd in list(self.fds.items()):
            if fd not in ready:
                continue
            try:
                data = os.read(fd, EVENT.size * 64)
            except BlockingIOError:
                continue
            except OSError:     # Tastatur abgezogen
                os.close(fd)
                del self.fds[path]
                self.pressed.clear()
                continue
            for i in range(0, len(data) - EVENT.size + 1, EVENT.size):
                _, _, typ, code, value = EVENT.unpack_from(data, i)
                if typ != EV_KEY or code >= 0x100:   # Maustasten u. a. ignorieren
                    continue
                if value == 1:
                    self.pressed.add((path, code))
                    hits.append(ROWS.get(code, random.randrange(3)))
                elif value == 0:
                    self.pressed.discard((path, code))
        return hits


class Duck:
    def __init__(self, kb):
        self.kb = kb
        self.step = len(PECK)    # Position im Pick-Ablauf, len(PECK) = Ruhe
        self.queue = []          # Tasten, die noch gepickt werden muessen
        self.key = 0             # Taste des aktuellen Picks
        self.sparks = []         # [x, y, dx, dy, Leben]
        self.zs = []
        self.last_hit = ticks_ms()
        self.blink = 0
        self.frame = 0
        self.auto_burst = 0
        self.pixels = {}         # (x, y) -> (r, g, b, a)

    def update(self):
        t = ticks_ms()
        self.frame += 1
        hits = self.kb.read()
        held = len(self.kb.pressed)
        if not self.kb.fds:
            # Demo-Modus: mal schnelle Pick-Salven, mal Pause
            if self.auto_burst > 0:
                self.auto_burst -= 1
                if random.random() < 0.3:
                    hits.append(random.randrange(3))
            elif random.random() < 0.01:
                self.auto_burst = random.randrange(20, 120)
        self.queue = (self.queue + hits)[:6]
        if hits or held:
            self.last_hit = t
        asleep = t - self.last_hit > SLEEP_AFTER

        # naechster Pick; bei schnellem Tippen gleich wieder runter, ohne ganz aufzurichten,
        # bei gehaltener Taste kurz halb hoch und auf die neue Taste
        step = self.step
        if self.queue and (step >= len(PECK) - 1 or (held and step == 2)):
            self.key = self.queue.pop(0)
            step = 1 if step == len(PECK) - 1 else 0
        pose = 3 if asleep else (PECK[step] if step < len(PECK) else 0)
        if pose == 2:
            pose = KEYS[self.key][0]
            if PECK[step - 1] != 2:
                for _ in range(3):
                    self.sparks.append([KEYS[self.key][2] + random.uniform(-1, 1), 10.5,
                                        random.uniform(-0.3, 0.3), random.uniform(-0.4, -0.15), 6])

        # zeichnen
        px = dict((k, (*c, 1.0)) for k, c in BG.items())

        def put(x, y, c, a=1.0):
            if 0 <= x < W and 0 <= y < H:
                px[x, y] = (*c, a)

        if step < len(PECK) and PECK[step] == 2:
            for x, y in KEYS[self.key][1]:
                put(x, y, HIT_COL)
        if self.blink == 0 and random.random() < 0.01:
            self.blink = 4
        self.blink = max(0, self.blink - 1)
        # gehaltene Taste: unten bleiben, bis sie losgelassen wird
        if step < len(PECK) and not (held and step == 2):
            step += 1
        self.step = step
        for s in self.sparks:
            s[0] += s[2]; s[1] += s[3]; s[4] -= 1
            put(int(s[0]), int(s[1]), SPARK_COL, s[4] / 6)
        self.sparks = [s for s in self.sparks if s[4] > 0]
        for x, y, c in POSES[pose]:
            put(x, y, c)
        if self.blink and pose == 0:          # blinzeln: Auge zu
            put(6, 4, COL["G"]); put(6, 5, COL["D"])
        # schlafen: Z steigen auf
        if asleep and self.frame % 40 == 0:
            self.zs.append([5.0, 3.0])
        for z in self.zs:
            z[1] -= 0.06
            z[0] += 0.02
            put(int(z[0]), int(z[1]), Z_COL)
            put(int(z[0]) + 1, int(z[1]), Z_COL)
        self.zs = [z for z in self.zs if z[1] > -1]
        self.pixels = px


def load_config():
    try:
        with open(CONFIG) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_config(cfg):
    try:
        os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
        with open(CONFIG, "w") as f:
            json.dump(cfg, f)
    except OSError:
        pass


class DuckWindow(Gtk.Window):
    def __init__(self, duck):
        super().__init__(title="Tipp-Ente")
        self.duck = duck
        self.cfg = load_config()
        self.scale = int(self.cfg.get("scale", 8))

        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual is None or not screen.is_composited():
            print("Warnung: kein Compositing, Hintergrund wird nicht durchsichtig", file=sys.stderr)
        else:
            self.set_visual(visual)
        self.set_app_paintable(True)
        self.set_decorated(False)
        self.set_resizable(False)
        self.set_keep_above(True)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_accept_focus(False)       # nimmt dem Programm, in das man tippt, nie den Fokus
        self.set_type_hint(Gdk.WindowTypeHint.UTILITY)
        self.stick()                       # auf allen Arbeitsflaechen
        self.set_size_request(W * self.scale, H * self.scale)
        if "x" in self.cfg:
            self.move(self.cfg["x"], self.cfg["y"])
        else:
            geo = Gdk.Display.get_default().get_primary_monitor() or \
                Gdk.Display.get_default().get_monitor(0)
            r = geo.get_workarea()
            self.move(r.x + r.width - W * self.scale - 40, r.y + r.height - H * self.scale - 20)

        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.SCROLL_MASK)
        self.connect("draw", self.on_draw)
        self.connect("button-press-event", self.on_button)
        self.connect("scroll-event", self.on_scroll)
        self.connect("realize", lambda *_: self.update_input_shape())
        self.connect("configure-event", self.on_configure)
        self.connect("destroy", self.on_quit)

        self.menu = Gtk.Menu()
        for label, cb in (("Groesser", lambda *_: self.resize_by(1)),
                          ("Kleiner", lambda *_: self.resize_by(-1)),
                          ("Beenden", lambda *_: self.destroy())):
            item = Gtk.MenuItem(label=label)
            item.connect("activate", cb)
            self.menu.append(item)
        self.menu.show_all()

        GLib.timeout_add(FRAME_MS, self.tick)
        GLib.timeout_add(RESCAN_MS, self.rescan)

    def tick(self):
        self.duck.update()
        self.queue_draw()
        return True

    def rescan(self):
        self.duck.kb.scan()
        return True

    def update_input_shape(self):
        # nur die Pixel der Ente, des Tisches und der Tastatur nehmen Mausklicks an,
        # durch den durchsichtigen Rest klickt man hindurch
        s = self.scale
        cells = set(BG)
        for pose in POSES:
            cells.update((x, y) for x, y, _ in pose)
        region = cairo.Region([cairo.RectangleInt(x * s, y * s, s, s) for x, y in cells])
        self.input_shape_combine_region(region)

    def on_draw(self, _widget, cr):
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        s = self.scale
        for (x, y), (r, g, b, a) in self.duck.pixels.items():
            cr.set_source_rgba(r / 255, g / 255, b / 255, a)
            cr.rectangle(x * s, y * s, s, s)
            cr.fill()
        return True

    def on_button(self, _widget, ev):
        if ev.button == 1:
            self.begin_move_drag(ev.button, int(ev.x_root), int(ev.y_root), ev.time)
        elif ev.button == 3:
            self.menu.popup_at_pointer(ev)
        return True

    def on_scroll(self, _widget, ev):
        if ev.direction == Gdk.ScrollDirection.UP:
            self.resize_by(1)
        elif ev.direction == Gdk.ScrollDirection.DOWN:
            self.resize_by(-1)
        return True

    def resize_by(self, d):
        self.scale = max(2, min(32, self.scale + d))
        self.set_size_request(W * self.scale, H * self.scale)
        self.resize(W * self.scale, H * self.scale)
        self.update_input_shape()

    def on_configure(self, *_):
        self.pos = self.get_position()
        return False

    def on_quit(self, *_):
        x, y = getattr(self, "pos", self.get_position())
        save_config({"x": x, "y": y, "scale": self.scale})
        Gtk.main_quit()


def main():
    kb = Keyboards()
    if not kb.fds:
        hint = " (Benutzer in Gruppe 'input'? danach neu anmelden)" if kb.denied else ""
        print("Keine Tastatur lesbar%s - Ente pickt im Demo-Modus." % hint, file=sys.stderr)
    win = DuckWindow(Duck(kb))
    win.show_all()
    # Strg+C bzw. kill: sauber beenden, damit Position und Groesse gespeichert werden
    try:
        gi.require_version("GLibUnix", "2.0")
        from gi.repository import GLibUnix
        add_signal = GLibUnix.signal_add
    except (ValueError, ImportError):
        add_signal = GLib.unix_signal_add
    for sig in (signal.SIGINT, signal.SIGTERM):
        add_signal(GLib.PRIORITY_DEFAULT, sig, lambda: (win.destroy(), False)[1])
    Gtk.main()


if __name__ == "__main__":
    main()
