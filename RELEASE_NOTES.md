# AutoTyper v1.4.1

**Fixes for the floating control bar, window placement and error cases.**

![AutoTyper icon](assets/autotyper-logo.png)

## What's new

- **Linux:** the floating control bar no longer comes up blank under openbox,
  and the main window returns to where it was after typing.
- A picked window that has since been closed is no longer clicked through; you
  are asked to pick again.
- `F9` also works during the resume countdown.
- A Wayland session now says which windows can be typed into.
- A file that cannot be opened shows a message, and settings are saved without
  risk of a half-written file.
- Buttons work from the keyboard and show focus, slider handles are visible,
  the window scales on high-DPI screens, and a short window no longer cuts off
  **Go**.

## Download

| System | File |
| --- | --- |
| Windows (64-bit) | `AutoTyper.exe` or `AutoTyper-windows-x64.zip` |
| macOS, Apple Silicon | `AutoTyper-1.4.1-macos-arm64.dmg` |
| macOS, Intel | `AutoTyper-1.4.1-macos-x64.dmg` |
| Linux, x86_64 | `AutoTyper-1.4.1-linux-x86_64.AppImage` |
| Linux, ARM64 | `AutoTyper-1.4.1-linux-aarch64.AppImage` |

No Python installation is needed for any of them.

### First run

- **Windows** — SmartScreen may warn about an unrecognised app: choose
  **More info → Run anyway**.
- **macOS** — open the DMG and drag AutoTyper to Applications. The first launch
  is blocked: right-click the app → **Open** → **Open** (on macOS 15 and later,
  use **Open Anyway** in **System Settings → Privacy & Security**). Then enable AutoTyper
  in **System Settings → Privacy & Security → Accessibility** (macOS will ask)
  and restart the app, otherwise it cannot type.
- **Linux** — `chmod +x` the AppImage, then double-click it or run it from a
  terminal. AutoTyper needs an **X11** session (XWayland works); native Wayland
  windows cannot receive synthetic input.

## How to use it

Press **Pick spot** and click the text box you want to write into, paste your
text (formatted or plain), set the speed and how many mistakes to make, and
press **Go**. `F9` pauses and resumes, `Esc` stops. If you click another window while typing,
AutoTyper pauses so it never types into the wrong app.

Full documentation: [README.md](https://github.com/jlaportebot/AutoTyper#readme)

## License

MIT
