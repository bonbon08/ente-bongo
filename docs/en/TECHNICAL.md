# Technical write-up: Tipp-Ente (typing duck)

[Deutsch](../TECHNICAL.md) | **English**

How a MicroPython animation for a 16×16 LED matrix became a transparent desktop app for Linux that reacts to every key press.

## Contents

1. [Origin](#origin)
2. [Architecture](#architecture)
3. [Keyboard: straight from /dev/input](#keyboard-straight-from-devinput)
4. [Animation](#animation)
5. [Window and transparency](#window-and-transparency)
6. [Why XWayland](#why-xwayland)
7. [State, exiting, configuration](#state-exiting-configuration)
8. [Packaging](#packaging)
9. [Limits and ideas](#limits-and-ideas)

## Origin

The first version ran as a MicroPython program on a 16×16 RGB LED matrix. A Python script on the PC sent one character per key press over the serial
interface: `q`, `a` or `y` for the keyboard row, `k` for other keys, `l` on release, and a heartbeat every second. If nothing arrived for five seconds, the
duck switched to a demo mode.

For the desktop version, the core stayed unchanged: the pixel graphics (as ASCII art in the source), the head poses and the state machine of the pecking.
The two ends were replaced:

| Matrix version                      | Desktop version                                  |
|-------------------------------------|--------------------------------------------------|
| keys over the serial interface      | keys directly from `/dev/input` (evdev)          |
| `matrix.set()` / `matrix.show()`    | pixel dictionary, drawn with cairo in GTK        |
| black background = LED off          | black background = transparent                   |
| sparks fade to black                | sparks fade through the alpha channel            |
| `time.ticks_ms()` / `sleep_ms()`    | `time.monotonic()` and `GLib.timeout_add()`      |
| heartbeat protocol                  | not needed, held keys are counted directly       |

## Architecture

Everything is in one file, `ente.py`, with three classes:

```
           /dev/input/eventN                       GTK main loop (every 30 ms)
                  │                                          │
          ┌───────▼────────┐   hits, pressed   ┌─────────────▼─────────────┐
          │   Keyboards    │──────────────────▶│           Duck            │
          │ scan() / read()│                   │ update(): state + pixels  │
          └────────────────┘                   └─────────────┬─────────────┘
                                                             │ pixels {(x,y): rgba}
                                               ┌─────────────▼─────────────┐
                                               │        DuckWindow         │
                                               │ on_draw(): cairo rects    │
                                               └───────────────────────────┘
```

- **`Keyboards`** finds keyboards, reads their events without blocking and returns, per frame, the list of new key presses (as row 0–2) and the set of keys
  currently held.
- **`Duck`** is the animation logic taken over from the matrix. It knows neither GTK nor Linux input devices and creates a dictionary `(x, y) → (r, g, b, a)`
  per frame. It can therefore also be used without a window. `tools/render_preview.py` uses exactly this to render the GIF in the README from a simulated key
  sequence.
- **`DuckWindow`** is the GTK window: timing, drawing, mouse, menu, configuration.

Apart from GTK, PyGObject and pycairo, the app needs no libraries.

## Keyboard: straight from /dev/input

### Why not through GTK or X11?

A window only receives key presses while it has the focus. But the duck should react to typing in *other* programs. On X11 this would be possible with XInput2 or
XRecord, but on Wayland not at all: the protocol deliberately prevents one program from reading another's keys.

The only way that works on both X11 *and* Wayland is one level lower: the kernel's evdev devices at `/dev/input/eventN`. They belong to `root:input` with mode
`0660`. A user in the `input` group can therefore read them without root privileges.

### Finding keyboards

`/proc/bus/input/devices` lists all input devices as blocks:

```
N: Name="AT Translated Set 2 keyboard"
H: Handlers=sysrq kbd leds event3
B: KEY=402000000 3803078f800d001 feffffdfffefffff fffffffffffffffe
```

`B: KEY=` is a bit mask of all key codes the device can report, as 64-bit hex words with the most significant word first. The app joins the words (each padded to
16 digits) into one large number and checks the bits for `KEY_Q` (16), `KEY_A` (30) and `KEY_SPACE` (57). Only devices with all three count as keyboards. This
excludes mice, power buttons, volume keys and webcams, which also report `EV_KEY`.

The name of the `eventN` device comes from the `H: Handlers=` line. Many keyboards appear as several devices (e.g. one for multimedia keys), so the app opens all
matching ones.

`scan()` runs again every three seconds and only opens devices that are not open yet. That is all there is to hot-plugging. If a keyboard is unplugged,
`os.read()` fails with `ENODEV`. The app then closes the descriptor and forgets the held keys.

### Reading events

Each event is a `struct input_event`:

```c
struct input_event {
    struct timeval time;   /* 2 × long */
    __u16 type;
    __u16 code;
    __s32 value;
};
```

On 64-bit systems this is 24 bytes, in Python `struct.Struct("llHHi")`. For each frame, a `select()` with timeout 0 checks which devices have data. From those, the
app reads up to 64 events at once with `O_NONBLOCK`. Only `EV_KEY` events with a code < `0x100` are evaluated (mouse and joystick buttons are above that):

| `value` | Meaning          | Reaction                                            |
|---------|------------------|-----------------------------------------------------|
| 1       | pressed          | look up the row, queue a peck, remember as held     |
| 0       | released         | remove from the held keys                           |
| 2       | autorepeat       | ignored                                             |

Held keys are stored as a set of `(device, code)` pairs. Keys pressed at the same time on two keyboards thus do not interfere, and a lost release event cannot
permanently falsify the counter. In the matrix version, this was the reason for the heartbeat protocol.

### Mapping key codes to rows

evdev delivers *physical* key codes, independent of the configured layout. The mapping follows the rows of the keyboard:

| Codes          | Keys (German layout)      | Row   | Head pose   |
|----------------|---------------------------|-------|-------------|
| 16–27          | Q W E R T Z U I O P Ü +   | 0     | back        |
| 30–40          | A S D F G H J K L Ö Ä     | 1     | middle      |
| 44–53, 57      | Y X C V B N M , . - ␣     | 2     | front       |
| all others     | digits, Enter, Shift, …   | random | –          |

Because the codes are physical, the mapping is right for every layout: the duck always pecks in the row where your finger was.

## Animation

### Graphics

Duck, table and keyboard are defined in the source as 16 lines of 16 characters. Each character stands for a colour, `.` is transparent. The head is separate and
has six poses: upright, half down, sleeping, and one pose per keyboard row. At startup, body and poses are converted once to pixel lists.

### Peck state machine

A peck lasts four frames (120 ms) and follows `PECK = (1, 2, 2, 1)`: half down, two frames down on the key, half up. `step == 4` means rest (head upright).

- New key presses go into a queue with at most **6** entries. With very fast typing, the duck therefore does not catch up for minutes but drops pecks.
- A new peck starts as soon as the old one is in its last frame. If it starts from that frame, it begins at `step = 1` instead of 0. The duck thus goes straight
  down again without straightening up, which makes fast typing look smooth.
- If a key is held and the duck is down (`step == 2`), `step` stays put. If a new key arrives in the meantime, the head briefly goes half up and then to the new key.
- In the first frame down on a key, the key lights up yellow and three sparks start in random directions. Each spark lives for 6 frames and fades through the alpha
  channel.

### Idle

- **Blinking:** at rest, with a 1 % probability per frame, for 4 frames.
- **Sleeping:** after 30 s without a key press (held keys count as activity). The head turns backwards; every 40 frames a "Z" rises and drifts to the right.
- **Demo mode:** if no keyboard is open, a burst of 20–120 frames starts with a 1 % chance per frame, during which a random key is pecked with a 30 % chance per frame.

## Window and transparency

### Transparent background

For a GTK 3 window to be truly transparent, it needs:

1. an **RGBA visual** (`screen.get_rgba_visual()`) and a running compositor (`screen.is_composited()`). If there is no compositor, the app warns and draws anyway.
2. `set_app_paintable(True)`, so that GTK does not paint a theme background.
3. painting once in the `draw` handler with `OPERATOR_SOURCE` and `rgba(0, 0, 0, 0)`. This *replaces* the window contents with full transparency instead of just
   painting over them. Each pixel is then drawn as a `scale × scale` rectangle with `OPERATOR_OVER`.

With 16 × 16 pixels and at most ~130 filled rectangles per frame, this costs practically nothing at 33 frames per second.

### Clicking through

Visibly transparent is not the same as transparent to the mouse. Without further measures, the whole rectangle would swallow clicks. The app therefore sets an
**input shape** (`input_shape_combine_region`): a `cairo.Region` of all cells that can be occupied in any frame (body, table, keyboard and all head poses). Only there
does the window accept mouse clicks; everywhere else they reach the window below. The region is recalculated on every size change.

### Window hints

| Call                           | Purpose                                              |
|--------------------------------|------------------------------------------------------|
| `set_decorated(False)`         | no frame, no title bar                               |
| `set_keep_above(True)`         | always on top                                        |
| `stick()`                      | on all workspaces                                    |
| `set_skip_taskbar_hint(True)`  | not in the taskbar / dash                            |
| `set_skip_pager_hint(True)`    | not in the workspace switcher                        |
| `set_accept_focus(False)`      | never takes the keyboard focus, not even on click    |
| `set_type_hint(UTILITY)`       | small utility window, not a main window              |

`set_accept_focus(False)` is crucial. Otherwise a click on the duck would take the focus away from the editor you are typing in.

Moving uses `begin_move_drag()`. The window manager thus handles the dragging, and it feels like any other window.

## Why XWayland

On GNOME Wayland, normal programs have no way to

- keep a window **always on top** (`set_keep_above` is ignored),
- place a window at a **particular position** (`move` is ignored), or
- **read back** their own position (`get_position` always returns 0, 0).

GNOME does not implement the `wlr-layer-shell` protocol, through which panels and overlays may do exactly this on Sway, Hyprland or KDE. The app therefore sets
`GDK_BACKEND=x11` before importing GTK (with `setdefault`, so it can be overridden) and runs through XWayland. There, Mutter implements the EWMH hints
`_NET_WM_STATE_ABOVE` and `_NET_WM_STATE_STICKY` as on X11.

Keyboard detection is independent of this. It reads `/dev/input` directly and works with every display server.

## State, exiting, configuration

`~/.config/ente_bongo.json` (or `$XDG_CONFIG_HOME`) stores `x`, `y` and `scale`. The position is recorded on every `configure-event`, not only on exit. On
`destroy`, the window is already unregistered, and `get_position()` then returns 0, 0.

`SIGINT` and `SIGTERM` are handled in the GLib main loop through `GLibUnix.signal_add`, falling back to the older `GLib.unix_signal_add`. The app therefore also
exits cleanly on `Ctrl+C` or logout and saves its state. A Python `signal.signal()` handler would only run at the next Python call during `Gtk.main()`.

On first start without a configuration, the duck sits at the bottom right of the work area of the primary monitor.

## Packaging

The `PKGBUILD` builds an architecture-independent package (`arch=('any')`):

| File in the package                                   | Source               |
|-------------------------------------------------------|----------------------|
| `/usr/bin/ente-bongo`                                 | `ente.py`            |
| `/usr/share/applications/ente-bongo.desktop`          | application menu     |
| `/etc/xdg/autostart/ente-bongo.desktop`               | autostart            |
| `/usr/share/icons/hicolor/scalable/apps/ente-bongo.svg` | icon               |
| `/usr/share/licenses/ente-bongo/LICENSE`              | MIT license          |

The icon is not a drawn image. It is generated from the same pixel data as the duck: one `<rect>` per pixel with `shape-rendering="crispEdges"`, so that it stays
sharp at every size. After installation, `ente-bongo.install` reminds you about the `input` group.

## Limits and ideas

- **32-bit systems:** the event format `llHHi` only matches the 64-bit layout of `struct input_event` and has not been tested on 32-bit systems.
- **No native Wayland:** on compositors with `wlr-layer-shell` (Sway, Hyprland, KDE), the app could run natively through `gtk-layer-shell`. This is not built in yet.
- **Permission:** the `input` group allows reading *all* input devices. A narrower alternative would be a udev rule with `uaccess` for keyboards only, or a small system
  service that only passes on "key in row X pressed".
- **Several monitors / HiDPI:** the size can be set in whole screen pixels per duck pixel (2–32). There is no automatic adjustment to the scale factor.
- **Ideas:** mouse clicks as wing flaps, other animals, colour themes, a key press counter.
