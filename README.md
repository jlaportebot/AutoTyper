# AutoTyper

**Types your text into any field on Windows, macOS or Linux — one key at a
time, at a pace that looks human.**

![AutoTyper icon](assets/autotyper-logo.png)

AutoTyper is a small desktop app for Windows, macOS and Linux. You pick the
spot on screen you want to write into, paste the text you want written, choose
how fast it should be typed, and press **Go**. AutoTyper clicks the spot,
focuses it and types the text character by character with natural rhythm — variable speed, a pause at
commas, a longer pause at full stops, a beat between sentences — and, like a real person, the odd
typo that it notices a few keys later, backspaces over and fixes. Paste formatted text from Google
Docs, Word or a web page and it keeps the **bold**, *italic* and underline, and the paragraphs,
blank lines and tabs too.

Use it wherever text has to be typed rather than pasted: demos and screen
recordings, apps and forms that refuse paste, accessibility when typing by hand
is difficult, repetitive entry, and testing how input fields handle real key
events. On Linux it needs an X11 session (or XWayland apps).

![The AutoTyper window](docs/screenshot.png)

[![CI](https://github.com/jlaportebot/AutoTyper/actions/workflows/ci.yml/badge.svg)](https://github.com/jlaportebot/AutoTyper/actions/workflows/ci.yml)
[![Windows build](https://github.com/jlaportebot/AutoTyper/actions/workflows/build-windows.yml/badge.svg)](https://github.com/jlaportebot/AutoTyper/actions/workflows/build-windows.yml)
[![macOS build](https://github.com/jlaportebot/AutoTyper/actions/workflows/build-macos.yml/badge.svg)](https://github.com/jlaportebot/AutoTyper/actions/workflows/build-macos.yml)
[![Linux build](https://github.com/jlaportebot/AutoTyper/actions/workflows/build-linux.yml/badge.svg)](https://github.com/jlaportebot/AutoTyper/actions/workflows/build-linux.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-c8f560.svg)](LICENSE)

---

## Download

### Ready-made apps (recommended)

Grab the file for your system from the
[Releases page](https://github.com/jlaportebot/AutoTyper/releases/latest). Each
one is self-contained — no Python installation required. In the names below,
`<version>` is the release number, for example `1.4.1`.

| System | File |
| --- | --- |
| Windows (64-bit) | `AutoTyper.exe` (or `AutoTyper-windows-x64.zip`) |
| macOS, Apple Silicon | `AutoTyper-<version>-macos-arm64.dmg` |
| macOS, Intel | `AutoTyper-<version>-macos-x64.dmg` |
| Linux, x86_64 | `AutoTyper-<version>-linux-x86_64.AppImage` |
| Linux, ARM64 | `AutoTyper-<version>-linux-aarch64.AppImage` |

**Windows.** Double-click `AutoTyper.exe`. SmartScreen may warn about an
unrecognised app — choose **More info → Run anyway**.

**macOS.** Intel (x64) and Apple Silicon (arm64) builds are separate
downloads — pick the one that matches your Mac.

1. Open the DMG and drag **AutoTyper** to **Applications**.
2. The first launch is blocked because the app is not notarized. On macOS 14
   and earlier, right-click the app, choose **Open**, then **Open** again. On
   macOS 15 (Sequoia) and later, try to open it once, then go to **System
   Settings → Privacy & Security** and click **Open Anyway**. From a terminal,
   `xattr -dr com.apple.quarantine /Applications/AutoTyper.app` clears the
   block. `spctl --assess --type execute --verbose /Applications/AutoTyper.app`
   reports "rejected" for this app because it is ad-hoc signed and not
   notarized; that is expected, and `codesign --verify --deep --strict` should
   still pass.
3. AutoTyper asks for **Accessibility** permission. Open **System Settings →
   Privacy & Security → Accessibility**, enable **AutoTyper**, and restart the
   app. macOS only lets apps with this permission send keystrokes.

**Linux.** Make the AppImage executable, then double-click it or run it from a
terminal:

```bash
chmod +x AutoTyper-<version>-linux-x86_64.AppImage
./AutoTyper-<version>-linux-x86_64.AppImage
```

AutoTyper needs an **X11** session (XWayland works). A native Wayland session
cannot receive synthetic input — log in with an X11 session, or start the apps
you want to type into through XWayland. If your system has no FUSE, run the
AppImage with `--appimage-extract-and-run`.

### Run from source

You need **Python 3.8+** (the tkinter GUI ships with the standard python.org
installer; on Linux install your distribution's `python3-tk` package).

```bash
git clone https://github.com/jlaportebot/AutoTyper.git
cd AutoTyper
python main.pyw          # on Windows you can also double-click "Start AutoTyper.bat"
```

The GUI uses only the standard library. The platform input layer needs one
package on two systems; the packaged apps above already include it:

| System | Needs | Install |
| --- | --- | --- |
| Windows | nothing extra | — |
| macOS | pyobjc (Quartz, Cocoa, ApplicationServices) | `pip install pyobjc-framework-Quartz pyobjc-framework-Cocoa pyobjc-framework-ApplicationServices` |
| Linux | python-xlib | `pip install python-xlib` |

Check that an install works without typing anything:

```bash
python -m autotyper --smoke-test      # prints AUTOTYPER_SMOKE_OK and exits
```

---

## How to use it

The app is a three-step flow.

### 01 · Target

Press **Pick spot**, then click the text box you want to write into. AutoTyper
hides itself while you do this, records the window and the exact pixel
position, and shows you the target window's title so you can confirm it.

Press `Esc` while picking to cancel.

### 02 · Text

Type or paste your text, or press **Open** to load a `.txt`/`.md` file or a
saved web page (`.html`, formatting included). The counter shows characters,
words and a live **ETA** for the current speed settings.

#### Formatting

Copy text from Google Docs, Word, LibreOffice, Pages or a web page and paste it
into AutoTyper: **bold**, *italic* and underline are kept and shown in the
editor, together with the paragraphs, blank lines, tabs and spacing. While
typing, AutoTyper switches each style on and off with the target app's own
shortcuts — `Ctrl+B`, `Ctrl+I`, `Ctrl+U` (`⌘B`, `⌘I`, `⌘U` on macOS) — which
Google Docs, Word, LibreOffice, Pages and most rich-text editors understand.

- Select text in the editor and press `Ctrl+B`/`Ctrl+I`/`Ctrl+U` (or `⌘` on
  macOS) to format it yourself.
- **Formatting on / off** switches between typing the styles and typing plain
  text. Turn it off for plain-text boxes, where those shortcuts can mean
  something else (in Firefox, `Ctrl+B` opens the bookmarks sidebar).
- **Fonts, sizes and colours are not typed.** No shortcut sets an exact font or
  size in every app, so typed text takes the font and size at the cursor —
  choose them in your document before pressing **Go**.
- Start in plain (not bold) text. Each shortcut flips a style, so starting
  inside bold text would swap bold and plain.
- Lists come through as `•` bullets and `1.` numbers typed as text.
- Typos never fall on the first letter after a style change, so fixing one
  never erases back across it.

### 03 · Speed & timing

- **Words / minute** — 10 to 200. The base typing speed (1 word = 5
  characters, the standard WPM convention).
- **Rhythm** — 0% to 60%. How much the delay between keystrokes varies.
  0% is a metronome; 25–40% looks convincingly human.
- **Start delay** — 1 to 10 seconds. A countdown before AutoTyper clicks the
  target, so you can get your hands off the mouse.

### 04 · Mistakes & breaks

- **Typos** — 0% to 10%. Roughly how many words in every hundred get a typo.
  The gap between typos is random, so they never fall on a beat. 0% types
  the text perfectly.
- **Catch within** — 0 to 15 keys. How many more keys may be typed before a
  typo is noticed. Each typo picks its own distance up to this limit (most are
  caught quickly, a few run on), then AutoTyper pauses as if spotting it,
  backspaces over everything since the typo and types it correctly.

For example, typing "hello my name" with a typo caught 6 keys late looks like
`helbo my n` → pause → six backspaces → `lo my name`.

Typos are realistic slips: a neighbouring key on a QWERTY keyboard (`hrllo`),
a doubled letter (`helllo`), two swapped letters (`teh`) or a skipped letter
(`hllo`). They only land on plain letters, and a fix never reaches back over a
line break, a tab or an accented/emoji character, so the finished text is
always exactly the text you entered.

- **Break every** — 0 to 120 seconds (0 = no breaks). After this many seconds
  of typing, AutoTyper stops for a rest, like someone thinking or looking away.
- **Break for** — 1 to 30 seconds. How long each rest lasts.

For example, *Break every 10s* and *Break for 2s* types for about ten seconds,
rests for about two, and repeats. Neither number is exact: the interval varies
by ±15% and each rest by ±25%, so the pattern never looks mechanical. Time spent
paused with `F9` does not count towards the next break, and the ETA includes
the breaks.

Press **Go**. The full window collapses into a small floating control bar in
the corner (it moves itself if it would cover your target), a countdown runs,
AutoTyper clicks the target and starts typing.

---

## Controls while typing

| Control | Action |
| --- | --- |
| `F9` | Pause / resume. Resumes from the exact character it stopped on. |
| `Esc` | Stop the session. |
| `Tab` / `Shift+Tab` | In the main window, move between buttons and sliders (`Ctrl+Tab` leaves the text box); `Space` or `Enter` presses a button. |
| **Pause** button | Same as `F9`. |
| **Stop** button | Same as `Esc`. |

**Focus protection:** if you click another window while AutoTyper is typing, it
pauses itself automatically so it can never type into the wrong app. When you
resume, it counts down two seconds and brings the target window back to the
front by itself.

Your text (with its formatting), speed, rhythm, delay, mistake, break and formatting settings are remembered between sessions
in `settings.json` inside the AutoTyper settings folder:

| System | Path |
| --- | --- |
| Windows | `%APPDATA%\AutoTyper\settings.json` |
| macOS | `~/Library/Application Support/AutoTyper/settings.json` |
| Linux | `~/.config/AutoTyper/settings.json` |

---

## How the typing works

AutoTyper does not paste text — it sends real keystrokes through the
operating system's own input layer, one Unicode code point at a time, so the
target app receives keyboard events instead of a pasted block:

| System | Input mechanism |
| --- | --- |
| Windows | Win32 `SendInput` |
| Linux | X11 `XTEST` extension (python-xlib) |
| macOS | Quartz `CGEvent` (pyobjc) |

On top of the base WPM speed it adds:

- **Randomised inter-key delays** — every keystroke is delayed by a random
  amount within the Rhythm percentage.
- **Word rhythm** — a space stretches the next keystroke slightly.
- **Comma / colon / semicolon pause** — a short randomised pause.
- **Full stop / exclamation / question mark pause** — a longer randomised
  pause.
- **Newline pause** — the longest pause, because humans lift the keyboard
  between lines.
- **Timed breaks** — a rest of a few seconds every so often, with the interval
  and the length both slightly randomised.
- **Typos and corrections** — the occasional wrong key, noticed a random
  number of keys later: a short pause, quick backspaces, a beat of hesitation,
  then the right text.
- **Natural resume** — resuming restarts from the exact character, with the
  remaining delay preserved, so there is no visible jump.

Unicode (accents, emoji, CJK) and tabs/newlines are handled properly:
emoji are sent as UTF-16 surrogate pairs, newlines as `Enter`, tabs as `Tab`,
and corrections as real `Backspace` key presses.

---

## Project layout

```
AutoTyper/
├── autotyper/
│   ├── __main__.py     # entry point and --smoke-test health check
│   ├── clipboard.py    # reads formatted (HTML) text from each system's clipboard
│   ├── editor.py       # bold/italic/underline tags inside the Tk editor
│   ├── engine.py       # typing engine: pause, resume, stop, focus guard
│   ├── errors.py       # InputBackendError shared by all backends
│   ├── gui.py          # Tkinter desktop UI
│   ├── gui_colors.py   # colour palette
│   ├── input_factory.py# picks the input backend for the running OS
│   ├── keys.py         # key names shared by all backends
│   ├── linux_input.py  # Linux X11 / XTEST layer
│   ├── mac_input.py    # macOS Quartz CGEvent layer
│   ├── pacing.py       # human-like timing maths (pure functions)
│   ├── richtext.py     # pasted HTML → styled runs → keys and shortcuts (pure)
│   ├── settings.py     # persisted preferences (per-OS config folder)
│   ├── typos.py        # realistic typos and their corrections (pure functions)
│   ├── widgets.py      # flat button + slider widgets
│   ├── window.py       # DPI scaling and window placement
│   └── win_input.py    # Windows SendInput / mouse / window API layer
├── tests/              # unit, UI and packaging tests (no real OS input needed)
├── assets/             # icons (.ico, .icns, .png) and logo
├── packaging/linux/    # AppImage desktop entry and AppRun launcher
├── tools/
│   ├── make_icon.py    # the icon artwork
│   ├── make_icons.py   # regenerates every icon format in assets/
│   ├── build_appimage.sh  # Linux AppImage
│   ├── build_dmg.sh    # macOS app signing + DMG
│   └── smoke_check.sh  # runs --smoke-test and checks the result
├── main.pyw            # launcher
├── AutoTyper.spec      # PyInstaller spec for all three systems
└── .github/workflows/
    ├── ci.yml              # lint + tests on Linux, macOS and Windows
    ├── build-windows.yml   # AutoTyper.exe
    ├── build-macos.yml     # arm64 + x64 DMGs
    ├── build-linux.yml     # x86_64 + aarch64 AppImages
    └── release.yml         # a v* tag publishes every platform
```

---

## Development

```bash
# tests (Linux CI runs them under xvfb for the Tk UI)
python -m unittest discover -s tests -t . -v

# lint
ruff check .
```

The engine is deliberately platform independent: it talks to a small backend
interface (`type_char`, `key_down`, `foreground`, `focus`), so the whole test
suite runs on any OS with a fake backend. Only `win_input.py`, `linux_input.py`
and `mac_input.py` talk to the operating system.

### Build the apps yourself

PyInstaller cannot cross-compile: build on the system you are targeting (or use
the GitHub Actions workflows). One spec, `AutoTyper.spec`, handles all three
systems.

```bash
python -m pip install pyinstaller
pyinstaller --clean --noconfirm AutoTyper.spec
```

| System | Extra packages | Result |
| --- | --- | --- |
| Windows | — | `dist\AutoTyper.exe` |
| macOS | `pyobjc-framework-Quartz`, `pyobjc-framework-Cocoa`, `pyobjc-framework-ApplicationServices` | `dist/AutoTyper.app` |
| Linux | `python-xlib` | `dist/AutoTyper` |

Then package it:

```bash
tools/build_appimage.sh x86_64      # or aarch64; needs curl and file
tools/build_dmg.sh                  # macOS only: build, ad-hoc sign, create the DMG
python tools/make_icons.py          # only if you change the artwork (needs Pillow)
```

Every build can check itself without typing anything:
`dist/AutoTyper --smoke-test` prints `AUTOTYPER_SMOKE_OK`.

### Release

Pushing a tag such as `v1.4.1` runs `release.yml`: it builds, smoke-tests and
publishes the Windows, macOS and Linux files in one release.

---

## Troubleshooting

**Windows: nothing is typed into the target app.** Windows blocks synthetic input from
a lower-privilege process into an elevated one. If the target app runs as
Administrator, run AutoTyper as Administrator too.

**The cursor moved while paused.** Do not click inside the target text box
while paused — that repositions the caret, and typing resumes wherever the
caret now is.

**A typo was left in the text.** That happens only if you stop the session
(`Esc` or **Stop**) between a typo and its fix — stopping is immediate, so the
fix is never typed. Let a session finish, or set **Typos** to 0%.

**The target app autocorrects or autocompletes.** Word processors that
autocorrect words (`teh` → `the`) can change the text before AutoTyper fixes
its own typo, so the backspaces erase the wrong number of characters. Turn off
autocorrect in the target app, or set **Typos** to 0%.

**Bold (or italic) is the wrong way round.** The cursor started inside bold
text, so the first `Ctrl+B` switched bold off instead of on. Click into plain
text before pressing **Go**.

**Formatting shortcuts do something else in my app.** Some apps use `Ctrl+B`,
`Ctrl+I` or `Ctrl+U` for other things, or are plain-text only. Press
**Formatting on** to switch it off and type plain text.

**Text is typed into the wrong place.** AutoTyper pauses when you switch
windows, but if you move the target window after picking, the stored pixel
position is stale. Pick the spot again.

**SmartScreen blocks the download.** The executable is unsigned. Use
**More info → Run anyway**, or build it from source.

**macOS: "AutoTyper can't be opened" or nothing is typed.** The app is not
notarized, so the first launch needs right-click → **Open** → **Open** (macOS 15 and
later: **Open Anyway** in Privacy & Security, see the install steps). Typing
only works once **System Settings → Privacy & Security → Accessibility** lists
AutoTyper as enabled; restart the app after enabling it. If you moved or
re-downloaded the app and the switch is already on, toggle it off and on again.

**Linux: "could not connect to an X11 display".** AutoTyper needs an X11
session. On Wayland, apps that run through XWayland can be typed into, but
native Wayland windows cannot receive synthetic input — choose an X11 session
at the login screen, or run the target app with its XWayland/X11 option.

**Linux: the AppImage will not start.** Run `chmod +x` on it first. Without
FUSE, start it with `--appimage-extract-and-run`.

---

## License

MIT — see [LICENSE](LICENSE).

© 2026 jlaportebot
