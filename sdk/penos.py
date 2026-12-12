"""PenOS PenPy SDK — typed stubs and documentation for IDE/LLM code generation.

Compile scripts with:
    python tools/py2ps.py my_app.py -o my_app.ps

Note: All trigonometric functions (`sin`, `cos`, `tan`, `asin`, `acos`, `atan`, `atan2`)
operate in DEGREES, matching Scratch 3.0's native math blocks.
"""
from __future__ import annotations

import math as _math
import random as _random


class _AppAPI:
    def window(self, title: str, w: int = 300, h: int = 210) -> None:
        """Declare this script as a GUI app with initial window title and client size."""

    def set_title(self, title: str) -> None:
        """Update the window titlebar text."""

    def close(self) -> None:
        """Close the current app window and terminate this process."""

    def redraw(self) -> None:
        """Request a redraw of this window's client area on the current frame."""


class _WinAPI:
    def title(self, text: str) -> None:
        """Update the current GUI window titlebar and taskbar label."""

    def close(self) -> None:
        """Close the current GUI window and free its process slot."""


class _ClipAPI:
    def set(self, text: str) -> None:
        """Store text in the system-wide Stage clipboard."""

    def get(self) -> str:
        """Read the current text from the system-wide Stage clipboard."""
        return ""


class _GfxAPI:
    def clear(self, color: int) -> None:
        """Fill the entire window client area with 24-bit RGB color (e.g. 0x0B0F14)."""

    def rect(self, x: float, y: float, w: float, h: float, color: int) -> None:
        """Draw a clip-safe filled rectangle relative to the window client area."""

    def box(self, x: float, y: float, w: float, h: float, thickness: float, color: int) -> None:
        """Draw a clip-safe stroked rectangle outline."""

    def line(self, x0: float, y0: float, x1: float, y1: float, thickness: float, color: int) -> None:
        """Draw a clip-safe line segment."""

    def circle(self, cx: float, cy: float, radius: float, color: int) -> None:
        """Draw a clip-safe filled circle."""

    def ring(self, cx: float, cy: float, radius: float, thickness: float, color: int) -> None:
        """Draw a clip-safe circle outline."""

    def text(self, x: float, y: float, size: float, color: int, text: str, mono: int = 1) -> None:
        """Draw clip-safe vector ASCII text (mono=1 monospace, mono=0 proportional)."""

    def tri(
        self,
        x0: float,
        y0: float,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        color: int | str,
    ) -> None:
        """Draw a clip-safe vector filled triangle (incenter concentric fill + incircle)."""

    def rgb(self, r: int, g: int, b: int) -> str:
        """Clamp r, g, b to 0..255 and format as '#rrggbb' hex string."""
        rc = max(0, min(255, int(r)))
        gc = max(0, min(255, int(g)))
        bc = max(0, min(255, int(b)))
        return f"#{rc:02x}{gc:02x}{bc:02x}"


class _InpAPI:
    mx: float = 0.0
    my: float = 0.0
    mdown: int = 0
    mclick: int = 0
    mrelease: int = 0
    mshift: int = 0
    key: str = ""
    shift: int = 0
    ctrl: int = 0
    mwheel: int = 0

    def kdown(self, key_name: str) -> int:
        """Return 1 if key is currently held down (focus-gated in GUI), else 0.

        Supports Scratch key names ('w', 'a', 's', 'd', 'space', 'shift', 'up arrow')
        and short aliases ('up', 'down', 'left', 'right').
        """
        return 0


class _SysAPI:
    dt: float = 0.0
    time: float = 0.0
    fps: float = 60.0
    w: float = 300.0
    h: float = 210.0
    focused: int = 1
    env: str = ""
    cwd: str = "/"
    arg: str = ""
    argc: int = 0
    arg1: str = ""
    arg2: str = ""
    arg3: str = ""
    arg4: str = ""
    res: float = 0.0
    err: int = 0
    vfs_dirs: int = 0
    vfs_files: int = 0
    vfs_bytes: int = 0

    def print(self, msg: str, color: int = 0xD8E0E8) -> None:
        """Print a line to the PenOS Terminal."""

    def exec(self, cmd: str) -> None:
        """Execute a shell command."""

    def heap_used(self) -> int:
        """Return number of cells currently allocated in this process's VM_ARR segment."""
        return 0

    def export(self, title: str, content: str) -> None:
        """Populate Stage EXPORT_BUF with lines from content and show it for host export."""

    def spawn(self, path: str, arg: str = "") -> None:
        """Queue launch of another .ps GUI app in a free process slot, optionally passing arg."""

    def cfg_get(self, key: str) -> str:
        """Read a live system setting by key from /etc/settings.cfg."""
        return ""

    def cfg_set(self, key: str, val: str | int | float) -> None:
        """Update a live system setting, apply it immediately, and persist to /etc/settings.cfg."""

    def cfg_reload(self) -> None:
        """Reload /etc/settings.cfg and re-apply theme, wallpaper, motion, and UI settings."""

    def info(self, key: str) -> str:
        """Return live telemetry ('ver', 'fps', 'wm', 'vfs_files', 'vfs_bytes', 'uptime')."""
        return ""

    def snap_save(self) -> None:
        """Run vfs_snap_save into EXPORT_BUF and show the export banner."""

    def app_install(self) -> None:
        """Open the PenOS PENOS_PKG1 package installer dialog (os:app_install)."""

    def set_wm(self, env: str) -> int:
        """Switch active window environment between 'desktop' and 'tilewm'; returns 1 on success, 0 otherwise."""
        return 0

    def clip_get(self) -> str:
        """Read the current text from the shared system clipboard (SYS_CLIPBOARD)."""
        return ""

    def clip_set(self, text: str) -> None:
        """Store text in the shared system clipboard (SYS_CLIPBOARD)."""

    def prompt(self, msg: str) -> str:
        """Show a native Scratch ask-and-wait single-line prompt and return the entered string."""
        return ""

    def open_editor(self, path: str) -> None:
        """Open a file in the PenOS Editor."""

    def import_file(self, dir_path: str = "/") -> None:
        """Trigger the native import dialog into dir_path."""


class _VfsAPI:
    def read(self, path: str) -> str:
        """Read file contents (relative to cwd or absolute). Check sys.err == 0."""
        return ""

    def write(self, path: str, data: str, append: int = 0) -> None:
        """Write (append=0), append line (append=1), or raw append (append=2). Check sys.err."""

    def append(self, path: str, data: str) -> None:
        """Append raw data to file (creates file if missing). Check sys.err."""

    def ls(self, path: str = ".") -> str:
        """Return newline-separated directory entries (dirs have trailing '/'). Check sys.err."""
        return ""

    def list(self, path: str = ".") -> list[str]:
        """Return directory entries as a list of filenames (resets VM_ARR; prefer vfs.ls in PenPy)."""
        return []

    def mkdir(self, path: str) -> None:
        """Create a directory (supports nested paths)."""

    def rm(self, path: str) -> None:
        """Remove a file or directory recursively."""

    def mv(self, src: str, dst: str) -> None:
        """Move or rename a file or directory. Check sys.err."""

    def rename(self, src: str, dst: str) -> None:
        """Alias for vfs.mv(src, dst): rename or move a file or directory. Check sys.err."""

    def cp(self, src: str, dst: str) -> None:
        """Copy a file to dst or into directory dst. Check sys.err."""

    def stat(self, path: str | None = None) -> str:
        """With path: return 'file', 'dir', or 'none' (and file size in sys.res). Without args: global stats."""
        return "none"

    def exists(self, path: str) -> int:
        """Return 1 if path exists, else 0."""
        return 0

    def isdir(self, path: str) -> int:
        """Return 1 if path is a directory, else 0."""
        return 0

    def size(self, path: str) -> int:
        """Return file size in bytes (0 if missing or directory)."""
        return 0


class _UiAPI:
    def color(self, role: str) -> int:
        """Return 24-bit RGB color of the active M3 theme for role ('bg', 'surface', 'card', 'text', 'muted', 'accent', 'accent_text', 'border')."""
        return 0

    def hit(self, x: float, y: float, w: float, h: float) -> int:
        """Return 1 if cursor is inside [x, y, w, h] in the focused client area, else 0."""
        return 0

    def panel(self, x: float, y: float, w: float, h: float, title: str = "") -> None:
        """Draw a themed rounded card panel with optional top title."""

    def button(self, x: float, y: float, w: float, h: float, label: str, primary: int = 0) -> int:
        """Draw an M3 button (with hover state) and return 1 on click, else 0."""
        return 0

    def toggle(self, x: float, y: float, val: int, label: str = "") -> int:
        """Draw an M3 switch with optional label; flip and return new state (0/1) on click, else val."""
        return val

    def slider(self, x: float, y: float, w: float, val: float, min_v: float, max_v: float) -> float:
        """Draw a horizontal M3 slider; update and clamp value in [min_v, max_v] while pressed/dragged."""
        return val

    def tab(self, x: float, y: float, w: float, h: float, label: str, active: int) -> int:
        """Draw a segmented pill tab and return 1 on click, else 0."""
        return 0


class _CfgAPI:
    """Helpers for per-app key=value configs stored in /home/user/.config/<app>.cfg."""

    def path(self, app_name: str) -> str:
        """Return the config file path '/home/user/.config/<app_name>.cfg'."""
        return f"/home/user/.config/{app_name}.cfg"

    def get(self, app_name: str, key: str, default: str = "") -> str:
        """Read string value for key from /home/user/.config/<app_name>.cfg, or default."""
        return default

    def get_int(self, app_name: str, key: str, default: int = 0) -> int:
        """Read integer value for key from /home/user/.config/<app_name>.cfg, or default."""
        return default

    def set(self, app_name: str, key: str, val: str | int | float) -> None:
        """Set key=val in /home/user/.config/<app_name>.cfg (creating directory/file if needed)."""

    def remove(self, app_name: str, key: str) -> None:
        """Remove key from /home/user/.config/<app_name>.cfg if present."""


app = _AppAPI()
win = _WinAPI()
clip = _ClipAPI()
gfx = _GfxAPI()
inp = _InpAPI()
sys = _SysAPI()
vfs = _VfsAPI()
ui = _UiAPI()
cfg = _CfgAPI()


def sin(deg: float) -> float:
    return _math.sin(_math.radians(deg))


def cos(deg: float) -> float:
    return _math.cos(_math.radians(deg))


def tan(deg: float) -> float:
    return _math.tan(_math.radians(deg))


def asin(x: float) -> float:
    return _math.degrees(_math.asin(x))


def acos(x: float) -> float:
    return _math.degrees(_math.acos(x))


def atan(x: float) -> float:
    return _math.degrees(_math.atan(x))


def atan2(y: float, x: float) -> float:
    return _math.degrees(_math.atan2(y, x))


def sqrt(x: float) -> float:
    return _math.sqrt(x)


def floor(x: float) -> int:
    return _math.floor(x)


def ceil(x: float) -> int:
    return _math.ceil(x)


def rand(a: float, b: float) -> float:
    """Return a random float in [a, b]."""
    return _random.uniform(a, b)


def randint(a: int, b: int) -> int:
    """Return a random integer in [a, b] inclusive."""
    return _random.randint(a, b)


def rgb(r: int, g: int, b: int) -> str:
    """Clamp r, g, b to 0..255 and format as '#rrggbb' hex string."""
    rc = max(0, min(255, int(r)))
    gc = max(0, min(255, int(g)))
    bc = max(0, min(255, int(b)))
    return f"#{rc:02x}{gc:02x}{bc:02x}"
