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
        color: int,
    ) -> None:
        """Draw a clip-safe filled triangle."""


class _InpAPI:
    mx: float = 0.0
    my: float = 0.0
    mdown: int = 0
    mclick: int = 0
    mrelease: int = 0
    mshift: int = 0
    key: str = ""
    shift: int = 0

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


class _VfsAPI:
    def read(self, path: str) -> str:
        """Read file contents (relative to cwd or absolute). Check sys.err == 0."""
        return ""

    def write(self, path: str, data: str, append: int = 0) -> None:
        """Write (append=0) or append (append=1) file data. Check sys.err."""

    def list(self, path: str = ".") -> list[str]:
        """Return directory entries as a list of filenames."""
        return []

    def mkdir(self, path: str) -> None:
        """Create a directory."""

    def rm(self, path: str) -> None:
        """Remove a file or directory."""

    def stat(self) -> None:
        """Populate sys.vfs_dirs, sys.vfs_files, sys.vfs_bytes."""


app = _AppAPI()
gfx = _GfxAPI()
inp = _InpAPI()
sys = _SysAPI()
vfs = _VfsAPI()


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


def rgb(r: int, g: int, b: int) -> int:
    """Pack 0..255 RGB channels into a 24-bit color integer."""
    return (int(r) << 16) | (int(g) << 8) | int(b)
