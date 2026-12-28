# 🦆 Tipp-Ente (ente-bongo)

[Deutsch](README.md) | **English**

<p align="center">
  <img src="docs/ente-bongo.gif" alt="The typing duck pecking at its keyboard" width="192">
</p>

A small pixel duck ("Tipp-Ente" means "typing duck") that sits on your screen like Bongo Cat and pecks at its
own keyboard with its beak on **every key press**. Everything except the duck, its desk and its keyboard is transparent.

## Features

- **Reacts to real keys:** system-wide, whichever program has the focus
- **Pecks the right row:** Q–P row → back key, A–L → middle key, bottom letter row and space bar → front key,
  all other keys at random
- **Held key:** the beak stays down until you let go
- **Fast typing:** the duck does not straighten up fully in between, and sparks fly
- **Falls asleep** after 30 seconds without typing (with rising Zs) and blinks now and then
- **Transparent and unobtrusive:** no frame, always on top, on all workspaces, not in the taskbar, never takes
  keyboard focus. You can click through the transparent areas
- **Remembers** position and size
- **Hot-plug:** newly connected keyboards are detected within 3 s
- **Demo mode:** if no keyboard can be read, it pecks by itself

## Installation

### Arch Linux

Download the finished package from the [releases page](https://github.com/bonbon08/ente-bongo/releases) and install it:

```sh
sudo pacman -U ente-bongo-1.0.0-2-any.pkg.tar.zst
```

Or build it from the repository:

```sh
git clone https://github.com/bonbon08/ente-bongo.git
cd ente-bongo
makepkg -si
```

### Other distributions

Requires Python 3, PyGObject, pycairo and GTK 3. For example:

| Distribution  | Packages                                       |
|---------------|------------------------------------------------|
| Debian/Ubuntu | `python3-gi python3-gi-cairo gir1.2-gtk-3.0`   |
| Fedora        | `python3-gobject python3-cairo gtk3`           |

Then simply run:

```sh
python3 ente.py
```

### Keyboard permission

The duck reads key presses directly from `/dev/input`. Your user must be in the `input` group for this:

```sh
sudo usermod -aG input "$USER"
# then log out and back in
```

This lets **every** program run by your user read the keyboard, not just the duck. Without this permission
the duck starts in demo mode and says so in the terminal.

## Controls

| Action                          | Effect                                    |
|---------------------------------|-------------------------------------------|
| Drag with the left mouse button | move the duck                             |
| Mouse wheel up / down           | larger / smaller                          |
| Right mouse button              | menu: larger, smaller, quit               |
| `Ctrl+C` in the terminal / `kill` | quit (the position is still saved)      |

Settings are stored in `~/.config/ente_bongo.json`.

### Autostart

The Arch package installs an autostart entry in `/etc/xdg/autostart/`, so the duck starts at every login.
To turn this off for your user:

```sh
mkdir -p ~/.config/autostart
printf '[Desktop Entry]\nHidden=true\n' > ~/.config/autostart/ente-bongo.desktop
```

Or use the startup applications page in GNOME Tweaks.

## Compatibility

| Environment                       | Status                                            |
|-----------------------------------|---------------------------------------------------|
| GNOME (Wayland, via XWayland)     | ✅ tested                                          |
| X11 desktops with a compositor    | ✅ should work                                     |
| X11 without a compositor          | ⚠️ runs, but the background is not transparent     |
| Wayland without XWayland          | ❌ not supported                                   |

The app forces `GDK_BACKEND=x11`, because GNOME allows Wayland windows neither "always on top" nor a fixed
position. More on this in the [technical write-up](docs/en/TECHNICAL.md).

## Privacy

The duck reads **all** key presses, like any Bongo Cat program. It only evaluates *whether* a key was pressed or
released and which keyboard row it is in. **Nothing is stored, logged or sent over the network.** All the code
is in a single file ([`ente.py`](ente.py)) and can be checked in a few minutes.

## Development

```
ente.py                 the complete app
ente-bongo.desktop      launcher for app menu and autostart
ente-bongo.svg          icon (generated from the duck pixels)
PKGBUILD                Arch package
ente-bongo.install      notes shown after package installation
tools/render_preview.py renders docs/ente-bongo.gif (needs ImageMagick)
docs/en/TECHNICAL.md    technical write-up (German: docs/TECHNICAL.md)
```

After changing files that go into the package, update the checksums in the `PKGBUILD` with `makepkg -g`,
increase `pkgrel` or `pkgver` and rebuild.

The duck originally ran on a 16×16 LED matrix with MicroPython. The pixel art and animation logic come from
that version.

## License

[MIT](LICENSE) © 2026 bonbon

The duck's pixel art is original work and is also under the MIT license. This is an independent fan project
and is not affiliated with Bongo Cat or its creators. "Bongo Cat" is only mentioned for comparison.
