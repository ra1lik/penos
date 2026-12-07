# PenPy Specification (`tools/py2ps.py`)

PenPy is a strictly-checked Python subset compiled ahead-of-time to PenScript (`.ps`) for **PenOS v0.5.1+**.

```bash
python tools/py2ps.py my_app.py -o my_app.ps
python tools/py2ps.py my_app.py --oneliner   # single-line ';' output for PenOS 'import'
```

---

## 1. Limits & Memory Rule (CRITICAL)

Each running PenOS process has an isolated segment in the VM:
- **Code**: `32,768` VM instructions max (`250,000` steps/frame for GUI, `500,000` steps for CLI & `init`)
- **Variables**: `4,096` variables max (including 26 system vars and temporaries)
- **Call stack**: `256` nested calls max
- **Heap (`VM_ARR`)**: **`65,536` cells** per process, managed by a **bump allocator**

**Mandatory Memory Rule:**
> Allocate persistent lists (`[]`, `[0] * N`) and class instances (`Entity(...)`) **in `init()`** (or module top-level), and **reuse them across frames in `tick()`/`draw()`** via `lst.clear()` + `lst.append(...)` or in-place slot updates (`lst[i] = ...`, `obj.x = ...`).
> **NEVER** allocate new lists or `Entity(...)` objects on every frame in `tick()`/`draw()`, or the 65,536-cell bump heap will eventually fill up!
> Note: `lst.clear()` resets length to `0` in O(1) while **keeping** the already-allocated capacity buffer, so `clear()` + `append()` up to that capacity allocates **zero** new heap cells.

---

## 2. Supported Python Subset

- **Types & Literals**: `int`, `float`, `str`, `bool` (`True -> 1`, `False -> 0`), `None -> 0`, hex (`0x58A6FF`).
- **Expressions**: nested `+`, `-`, `*`, `/`, `//`, `%`, `**`, `==`, `!=`, `<`, `<=`, `>`, `>=` (including chained `0 <= x < w`), `in` (substring), short-circuit `and`/`or`/`not`, ternary `a if c else b`, f-strings (`f"FPS:{sys.fps:.0f}"`), string `+` concatenation.
- **Control Flow**: `if / elif / else`, `while`, `for i in range(...)`, `for x in lst`, `break`, `continue`, `pass`.
- **Functions (`def`)**: positional params, default args, `return`, `global`, isolated locals. **Recursion (direct or mutual) is forbidden** and rejected at compile time.
- **Lists**: `a = []`, `b = [1, 2, 3]`, `grid = [0] * 384`, `len(a)`, `a[i]` (incl. `a[-1]`), `a[i] = v`, `a.append(v)`, `a.pop()`, `a.clear()`, `for x in a:`.
- **Classes**: `class Foo:` with `__init__(self, ...)`, fields `self.x`, methods `self.update(dt)`, storing instances in variables and lists (`items.append(Foo(...))`). Add type annotations (`e: Foo`, `items: list[Foo]`) if two classes share a field/method name.
- **Tuples**: unpacking `x, y = 10, 20` and swaps `a, b = b, a`.

### Forbidden Constructs (rejected with line number)
- External imports (only `penos` and `math` are allowed)
- `try / except / finally`, `with`, `lambda`, `yield`, comprehensions, `dict`, `set`, slicing (`a[1:3]`)
- `*args`, `**kwargs`, keyword arguments, class inheritance, decorators, recursion

---

## 3. PenOS API (`from penos import app, gfx, inp, sys, vfs, ...`)

- **App lifecycle**:
  - `app.window("Title", w, h)` — marks script as GUI app
  - `def init():`, `def tick():`, `def draw():` — lifecycle hooks
  - `app.set_title(s)`, `app.close()`, `app.redraw()`
- **Graphics (window-relative, clip-safe)**:
  - `gfx.clear(col)`, `gfx.rect(x, y, w, h, col)`, `gfx.box(x, y, w, h, thick, col)`
  - `gfx.line(x0, y0, x1, y1, thick, col)`, `gfx.circle(cx, cy, r, col)`, `gfx.ring(cx, cy, r, thick, col)`
  - `gfx.text(x, y, size, col, text, mono=1)`
  - `gfx.tri(x0, y0, x1, y1, x2, y2, col)`
- **Input**:
  - `inp.kdown(key)` — `1` while key is held (focus-gated in GUI); supports `"w"`, `"space"`, `"up"`/`"down"`/`"left"`/`"right"`, etc.
  - `inp.mx`, `inp.my`, `inp.mdown`, `inp.mclick`, `inp.mrelease`, `inp.mshift`, `inp.key`, `inp.shift`
- **System & VFS**:
  - `sys.dt`, `sys.time`, `sys.fps`, `sys.w`, `sys.h`, `sys.focused`, `sys.env`, `sys.cwd`, `sys.err`, `sys.res`, `sys.argc`, `sys.arg1..4`
  - `sys.print(msg, col=0xD8E0E8)`, `sys.exec(cmd)`, `sys.heap_used()`
  - `vfs.read(path)`, `vfs.write(path, data, append=0)`, `vfs.list(path)`, `vfs.mkdir(path)`, `vfs.rm(path)`, `vfs.stat()`
- **Math (TRIANGLES & TRIG ARE IN DEGREES)**:
  - `sin`, `cos`, `tan`, `asin`, `acos`, `atan`, `atan2(y, x)`, `sqrt`, `floor`, `ceil`, `round`, `abs`, `min`, `max`, `rand(a, b)`, `randint(a, b)`, `rgb(r, g, b)`

---

## 4. Minimal App Template

```python
from penos import app, gfx, inp, sys, rgb

app.window("MyApp", 280, 200)

x = 140.0
y = 100.0

def init():
    app.redraw()

def tick():
    global x, y
    moved = 0
    if inp.kdown("a") or inp.kdown("left"):
        x -= 120 * sys.dt
        moved = 1
    if inp.kdown("d") or inp.kdown("right"):
        x += 120 * sys.dt
        moved = 1
    if moved:
        app.redraw()

def draw():
    gfx.clear(0x0B0F14)
    gfx.circle(x, y, 12, rgb(88, 166, 255))
    gfx.text(8, 8, 10, 0xD8E0E8, f"x={x:.0f} FPS:{sys.fps:.0f}")
```
