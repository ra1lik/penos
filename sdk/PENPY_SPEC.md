# PenPy Specification (`tools/py2ps.py`)

PenPy is a strictly-checked Python subset compiled ahead-of-time to PenScript (`.ps`) for **PenOS v0.6.0+**.

```bash
python tools/py2ps.py my_app.py -o my_app.ps
python tools/py2ps.py my_app.py --oneliner   # single-line PENOS_PKG1 package
```

Optional `# @pkg` header comment (or CLI flags `--pkg-name`, `--pkg-icon`, `--pkg-bin`, `--pkg-data`, `--pkg-assoc`):
```python
# @pkg name=MyApp icon=paint bin=/bin/myapp.ps data=/home/user/.config/myapp assoc=.vec
```
Generates:
`PENOS_PKG1|name=<Name>|icon=<icon>|bin=<path>|data=<dir_or_empty>|assoc=<ext_list_or_empty>|<escaped_ps_payload>`

---

## 1. Limits & Memory Rule (CRITICAL)

Each running PenOS process has an isolated segment in the VM:
- **Code**: `65,536` VM instructions max (`1,000,000` steps/frame for GUI, `2,000,000` steps for CLI & `init`)
- **Variables**: `8,192` variables max (including 28 system vars and temporaries)
- **Call stack**: `512` nested calls max
- **Heap (`VM_ARR`)**: **`131,072` cells** per process, managed by a **bump allocator**

**Mandatory Memory Rule:**
> Allocate persistent lists (`[]`, `[0] * N`) and class instances (`Entity(...)`) **in `init()`** (or module top-level), and **reuse them across frames in `tick()`/`draw()`** via `lst.clear()` + `lst.append(...)` or in-place slot updates (`lst[i] = ...`, `obj.x = ...`).
> **NEVER** allocate new lists or `Entity(...)` objects on every frame in `tick()`/`draw()`, or the 131,072-cell bump heap will eventually fill up!
> Note: `lst.clear()` resets length to `0` in O(1) while **keeping** the already-allocated capacity buffer, so `clear()` + `append()` up to that capacity allocates **zero** new heap cells.

---

## 2. Supported Python Subset

- **Types & Literals**: `int`, `float`, `str`, `bool` (`True -> 1`, `False -> 0`), `None -> 0`, hex (`0x58A6FF`).
- **Expressions**: nested `+`, `-`, `*`, `/`, `//`, `%`, `**`, `==`, `!=`, `<`, `<=`, `>`, `>=` (including chained `0 <= x < w`), `in` (substring), short-circuit `and`/`or`/`not`, ternary `a if c else b`, f-strings (`f"FPS:{sys.fps:.0f}"`), string `+` concatenation.
- **Control Flow**: `if / elif / else`, `while`, `for i in range(...)`, `for x in lst`, `break`, `continue`, `pass`.
- **Functions (`def`)**: positional params, default args, `return`, `global`, isolated locals. **Recursion (direct or mutual) is forbidden** and rejected at compile time.
- **Strings & Strict Typing (`str` vs `list`)**:
  - Supported on `str`: `len(s)`, indexing `s[i]` (0-based, incl. negative `s[-1]`), slicing `s[a:b]` (0-based, negative/omitted bounds supported, `step` forbidden), `s.find(sub)` / `s.find(sub, start)` -> index or `-1`, `sub in s`, `+` concatenation, f-strings.
  - **Strict Type Rule**: Because `len(x)` and `x[i]` dispatch to either `str_len`/`str_sub` (for `str`) or `VM_ARR` (for `list`), the compiler strictly tracks `str` and `list` types from literals, annotations (`s: str`, `items: list[str]`, `def f(x: str) -> str:`), and syscalls (`vfs.read`, `vfs.ls`, `vfs.stat(path)`, `clip.get`, `gfx.rgb`/`rgb`, `s[a:b]`, `s[i]`). If the type of `x` in `len(x)`, `x[i]`, or `x[a:b]` is unknown/ambiguous, compilation **fails with a line-numbered `CompileError`** rather than generating broken `VM_ARR` access.
  - **Scratch Case-Insensitivity Note**: Scratch's `=` and `contains` compare ASCII letters case-insensitively (`"A" == "a"`), while digits, whitespace, `\n`, and punctuation (`,`, `;`, `/`, `#`, `=`) are compared exact-byte.
- **Lists**: `a = []`, `b = [1, 2, 3]`, `grid = [0] * 384`, `len(a)`, `a[i]` (incl. `a[-1]`), `a[i] = v`, `a.append(v)`, `a.pop()`, `a.clear()`, `for x in a:`.
- **Classes**: `class Foo:` with `__init__(self, ...)`, fields `self.x`, methods `self.update(dt)`, storing instances in variables and lists (`items.append(Foo(...))`). Add type annotations (`e: Foo`, `items: list[Foo]`) if two classes share a field/method name.
- **Tuples**: unpacking `x, y = 10, 20` and swaps `a, b = b, a`.

### Forbidden Constructs (rejected with line number)
- External imports (only `penos` and `math` are allowed)
- `try / except / finally`, `with`, `lambda`, `yield`, comprehensions, `dict`, `set`, list slicing (`lst[1:3]`), stepped slicing (`s[::2]`)
- `*args`, `**kwargs`, keyword arguments, class inheritance, decorators, recursion

---

## 3. PenOS API (`from penos import app, win, clip, gfx, inp, sys, vfs, ui, cfg, ...`)

- **App & Window lifecycle**:
  - `app.window("Title", w, h)` — marks script as GUI app
  - `def init():`, `def tick():`, `def draw():` — lifecycle hooks
  - `win.title(s)` / `app.set_title(s)`, `win.close()` / `app.close()`, `app.redraw()`
- **Graphics (window-relative, clip-safe)**:
  - `gfx.clear(col)`, `gfx.rect(x, y, w, h, col)`, `gfx.box(x, y, w, h, thick, col)`
  - `gfx.line(x0, y0, x1, y1, thick, col)`, `gfx.circle(cx, cy, r, col)`, `gfx.ring(cx, cy, r, thick, col)`
  - `gfx.text(x, y, size, col, text, mono=1)`
  - `gfx.tri(x0, y0, x1, y1, x2, y2, col)` — native vector filled triangle (incenter concentric fill + incircle)
  - `gfx.rgb(r, g, b)` / `rgb(r, g, b)` — clamps `0..255` and returns `"#rrggbb"` hex string
- **Input & Clipboard**:
  - `inp.kdown(key)` — `1` while key is held (focus-gated in GUI); supports `"w"`, `"space"`, `"up"`/`"down"`/`"left"`/`"right"`, etc.
  - `inp.mx`, `inp.my`, `inp.mdown`, `inp.mclick`, `inp.mrelease`, `inp.mshift`, `inp.mwheel` (`+1` up / `-1` down per notch), `inp.key` (ASCII char or `"enter"`, `"backspace"`, `"delete"`, `"up"`, `"down"`, `"left"`, `"right"`), `inp.shift`, `inp.ctrl` (`1` when Ctrl is held in TurboWarp, `0` in Scratch 3.0)
  - `clip.set(text)`, `clip.get()` (also `sys.clip_set(text)`, `sys.clip_get()`) — shared system clipboard (`SYS_CLIPBOARD` / `os_clipboard`) across Shell, Files, Editor, and `.ps` apps
- **System, Settings & VFS**:
  - `sys.dt`, `sys.time`, `sys.fps`, `sys.w`, `sys.h`, `sys.focused`, `sys.env`, `sys.cwd`, `sys.err`, `sys.res`, `sys.arg`, `sys.argc`, `sys.arg1..4`
  - `sys.print(msg, col=0xD8E0E8)`, `sys.exec(cmd)`, `sys.heap_used()`, `sys.export(title, content)`, `sys.spawn(path, arg="")`
  - `sys.cfg_get(key)` -> `str`, `sys.cfg_set(key, val)` (applies immediately + saves `/etc/settings.cfg`), `sys.cfg_reload()`
    - Supported keys: `theme` (`dark`, `light`, `ocean`, `sunset`), `accent` (`#RRGGBB` / `0xRRGGBB` / `""`), `wallpaper` (`default`, `minimal`, `solid`, `#RRGGBB`), `anim_scale` (`0..3`), `show_fps` (`0`/`1`), `win_radius` (`0..12`), `win_shadow` (`0`/`1`), `bg_grid` (`0`/`1`), `dock_compact` (`0`/`1`), `show_tty` (`0`/`1`), `dblclick_ms` (`200..650`), `cursor_blink` (`0`/`1`), `default_wm` (`desktop`/`tilewm`), `tty_mono` (`0`/`1`)
  - `sys.info(key)` -> live telemetry by key: `"ver"`, `"fps"`, `"wm"` (`"desktop"` / `"tilewm"` / `"tty"`), `"vfs_files"`, `"vfs_bytes"`, `"uptime"` (seconds)
  - `sys.snap_save()` — runs `vfs_snap_save` into `EXPORT_BUF` (`PENOS_SNAP1|...`) and shows the export banner
  - `sys.app_install()` — opens the `PENOS_PKG1` one-click package installer dialog (`os:app_install`)
  - `sys.set_wm(env)` -> `int` — switches active environment between `"desktop"` and `"tilewm"` if installed (returns `1` on success, `0` otherwise)
  - `sys.prompt(msg)` -> `str` — shows a native single-line Scratch `ask` prompt and returns the entered string
  - `sys.open_editor(path)` — launches `/bin/editor.ps` with `sys.arg = path` (in GUI mode)
  - `sys.import_file(dir_path="/")` — triggers the native import dialog (`os:import`) into `dir_path`
  - **Local App Configs (`cfg.*`)** — key=value helpers for `/home/user/.config/<app>.cfg` (zero bytes added to `project.json`, emitted only when used):
    - `cfg.path(app)` -> `"/home/user/.config/<app>.cfg"`
    - `cfg.get(app, key, default="")` -> `str`
    - `cfg.get_int(app, key, default=0)` -> `int`
    - `cfg.set(app, key, val)` (creates `/home/user/.config` if missing)
    - `cfg.remove(app, key)`
  - `vfs.read(path)`, `vfs.write(path, data, append=0)`, `vfs.append(path, data)`, `vfs.ls(path=".")` (`\n`-separated, dirs end with `/`)
  - `vfs.mkdir(path)` (nested paths supported), `vfs.rm(path)` (recursive), `vfs.mv(src, dst)` / `vfs.rename(src, dst)`, `vfs.cp(src, dst)`
  - `vfs.stat(path)` -> `"file"` / `"dir"` / `"none"` (size in `sys.res`), `vfs.exists(path)`, `vfs.isdir(path)`, `vfs.size(path)`, `vfs.stat()` (global stats)
- **UI Kit (`ui.*`) — immediate-mode M3 widgets & live theme palette**:
  - `ui.color(role)` -> `int`: returns active M3 theme 24-bit RGB color for `role`: `"bg"`, `"surface"`, `"card"`, `"text"`, `"muted"`, `"accent"`, `"accent_text"`, `"border"` (unknown role defaults to `"text"`).
  - `ui.hit(x, y, w, h)` -> `int`: returns `1` if cursor is inside `[x, y, w, h]` in the focused client area, else `0`.
  - `ui.panel(x, y, w, h, title="")`: draws a themed rounded card (`card` + `border`, respecting `win_radius`) with optional top title.
  - `ui.button(x, y, w, h, label, primary=0)` -> `int`: draws an M3 button (`accent`/`accent_text` if `primary != 0`, else `surface`/`border`/`text`, with hover highlight), returns `1` on click (`mclick`), else `0`.
  - `ui.toggle(x, y, val, label="")` -> `int`: draws an M3 switch with optional right-hand label; clicking the switch or label flips and returns the new state (`0` or `1`), else `val`.
  - `ui.slider(x, y, w, val, min_v, max_v)` -> `float`: draws a horizontal M3 slider; pressing/dragging inside the track recalculates and clamps value in `[min_v, max_v]`.
  - `ui.tab(x, y, w, h, label, active)` -> `int`: draws a segmented pill tab (highlighted when `active != 0`), returns `1` on click, else `0`.
  - Note: Call `ui.*` drawing widgets inside `draw()` and trigger `app.redraw()` on input/state changes in `tick()`.
- **Math (TRIANGLES & TRIG ARE IN DEGREES)**:
  - `sin`, `cos`, `tan`, `asin`, `acos`, `atan`, `atan2(y, x)`, `sqrt`, `floor`, `ceil`, `round`, `abs`, `min`, `max`, `rand(a, b)`, `randint(a, b)`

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
