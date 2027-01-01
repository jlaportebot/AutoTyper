"""Window placement: high-DPI scaling, keeping on screen and border switching."""

import re

BASE_PIXELS_PER_INCH = 96
GEOMETRY_PATTERN = re.compile(r"(\d+)x(\d+)\+(-?\d+)\+(-?\d+)")


def dpi_scale(root):
    """How much to enlarge pixel sizes on a high-DPI display (never below 1)."""
    return max(1.0, root.winfo_fpixels("1i") / BASE_PIXELS_PER_INCH)


def parse_geometry(geometry):
    """``(width, height, x, y)`` from a Tk geometry string, or None."""
    match = GEOMETRY_PATTERN.fullmatch(geometry)
    return tuple(int(part) for part in match.groups()) if match else None


def clamp_geometry(geometry, screen):
    """Move or shrink a window so it fits on the primary ``(width, height)`` screen.

    A window whose corner is outside that screen is on another monitor and is
    left alone.
    """
    parsed = parse_geometry(geometry)
    if parsed is None:
        return geometry
    width, height, x, y = parsed
    screen_width, screen_height = screen
    if not (0 <= x < screen_width and 0 <= y < screen_height):
        return geometry
    width = min(width, screen_width)
    height = min(height, screen_height)
    x = min(x, screen_width - width)
    y = min(y, screen_height - height)
    return f"{width}x{height}+{x}+{y}"


def client_geometry(root):
    """The window's size and where its contents are on screen.

    ``wm geometry`` can still read ``+0+0`` for a window the window manager
    placed, so the position is measured instead.
    """
    size = f"{root.winfo_width()}x{root.winfo_height()}"
    return f"{size}+{root.winfo_rootx()}+{root.winfo_rooty()}"


def move_client_to(root, geometry):
    """Nudge a window so its contents, not its frame, sit where ``geometry`` says."""
    parsed = parse_geometry(geometry)
    if parsed is None:
        return
    root.update()
    _width, _height, x, y = parsed
    drift_x, drift_y = root.winfo_rootx() - x, root.winfo_rooty() - y
    if drift_x or drift_y:
        root.geometry(f"+{x - drift_x}+{y - drift_y}")


def remap(root, geometry, borderless):
    """Show the window with or without its border.

    Window managers only honour ``overrideredirect`` when a window is mapped, so
    it is withdrawn first. openbox can still be processing that when the window
    is shown again and leave it unmapped, so the normal state is asked for again.
    """
    root.withdraw()
    root.update()
    root.overrideredirect(borderless)
    root.geometry(geometry)
    root.deiconify()
    root.update()
    if root.state() != "normal":
        root.state("normal")
    root.attributes("-topmost", True)
    root.lift()
