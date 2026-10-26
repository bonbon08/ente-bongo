#!/usr/bin/env python3
# Rendert die Vorschau-Animation docs/ente-bongo.gif ohne Fenster: Die Ente bekommt eine feste
# Folge von Tastendruecken vorgespielt, jedes Bild wird mit cairo als PNG gespeichert und
# anschliessend mit ImageMagick zu einem GIF zusammengesetzt.
# Aufruf aus dem Projektordner: python tools/render_preview.py
import os, sys, random, subprocess, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import cairo
import ente

SCALE = 12
# (Bild, Taste) - Taste 0 = hinten, 1 = Mitte, 2 = vorne
SCRIPT = {5: 0, 9: 1, 13: 2, 17: 0, 20: 1, 23: 2, 26: 2, 40: 1, 44: 0, 47: 2, 50: 1}
FRAMES = 70


class FakeKeyboard:
    fds = {"fake": -1}       # nicht leer -> kein Demo-Modus
    pressed = set()

    def __init__(self):
        self.frame = 0

    def read(self):
        self.frame += 1
        return [SCRIPT[self.frame]] if self.frame in SCRIPT else []


def main():
    random.seed(4)
    out = os.path.join(os.path.dirname(__file__), "..", "docs", "ente-bongo.gif")
    duck = ente.Duck(FakeKeyboard())
    with tempfile.TemporaryDirectory() as tmp:
        files = []
        for i in range(FRAMES):
            duck.update()
            surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, ente.W * SCALE, ente.H * SCALE)
            cr = cairo.Context(surf)
            for (x, y), (r, g, b, a) in duck.pixels.items():
                cr.set_source_rgba(r / 255, g / 255, b / 255, 1.0 if a > 0.4 else 0.0)
                cr.rectangle(x * SCALE, y * SCALE, SCALE, SCALE)
                cr.fill()
            path = os.path.join(tmp, "%03d.png" % i)
            surf.write_to_png(path)
            files.append(path)
        subprocess.run(["magick", "-delay", "6", "-dispose", "Background", "-loop", "0",
                        *files, "-layers", "Optimize", out], check=True)
    print("geschrieben:", os.path.normpath(out))


if __name__ == "__main__":
    main()
