# PenOS — 100% Pen Modular OS for Scratch 3.0 / TurboWarp

Модульная 100% Pen-ОС на базе Python→`.sb3` компилятора `sb3gen`, включающая многозадачный рантайм **Runtime v2**, виртуальную ФС, оконные среды (`tilewm` и `desktop`), текстовый редактор, файловый менеджер и собственный компилятор с Python на PenScript (**`py2ps`**).

## Целевая среда и совместимость
- Разрешение: `640×360`
- Частота: `60 FPS` (адаптивный `dt`-цикл работает и на `240 FPS`)
- High Quality Pen (`hq: true`), без fencing (`fencing: false`)
- **100% совместимость со Scratch 3.0**: `project.json` = `3.80 MiB` (`76.03%` от лимита 5 МБ), списки ≤ `200 000`, только стандартные блоки + расширение Pen.

## Быстрый запуск в TurboWarp
1. Скачайте `penos-v0.9.8.sb3` из раздела [Releases](../../releases) (или `dist/penos-v0.9.8.sb3`).
2. Откройте [TurboWarp Editor](https://turbowarp.org/editor?fps=60) → **Файл → Загрузить с компьютера** → выберите `penos-v0.9.8.sb3` и нажмите зелёный флаг.
3. Попробуйте в терминале:
   ```text
   pkg install desktop
   startx desktop
   ```
   Приложения **Files** (`/bin/files.ps` с созданием файлов `+File`/`Ctrl+N`, 2-шаговым подтверждением удаления `Delete`, копированием и перемещением папок, сортировкой `Name`/`Size`/`Type`, быстрым фильтром `Ctrl+F`, переименованием `Ctrl+R`, `Shift+клик`, копированием/вырезанием/вставкой `Ctrl+C`/`Ctrl+X`/`Ctrl+V`, открытием `.vec`-файлов в `Vector`, плавной попиксельной прокруткой и унифицированным скроллбаром), **Editor** (`/bin/editor.ps` со статичным курсором, выделением слова/строки двойным и тройным кликом + drag по словам/строкам, `Shift+клик`, навигацией и удалением по словам `Ctrl+Left/Right/Backspace/Delete`, стеком `Ctrl+Z`/`Ctrl+Y`, inline-поиском `Ctrl+F`, горизонтальным скроллом, защитой несохранённых изменений при `Open`, плавной прокруткой и дробной раскладкой тулбара), **Vector** (`/bin/vector.ps` — встроенный векторный редактор с артбордом, камерой/зумом/сеткой/привязкой, инструментами `Select`/`Rect`/`Ellipse`/`Line`/`Polygon`/`Star`/`Pen Curve`/`Freehand`/`Text`/`Eyedropper`/`Hand`, 8 маркерами ресайза, инспектором `Props`/`Layers`, `Undo`/`Redo`, форматом `.vec` и демо-файлом `/home/user/poster.vec`) и **Settings** (`/bin/settings.ps` с навигацией по вкладкам `Up`/`Down` и кнопкой `Copy Info`) вшиты из коробки и сразу доступны в меню **Apps**. Сторонние `.ps`-приложения из `apps/` и `examples/` (`cube3d.py`, `paint.py`, `campfire.py`) можно скомпилировать через `py2ps --oneliner` в самораспаковывающийся пакет `PENOS_PKG1` и установить в один клик через **`Install`** в App Launcher, **`Install App`** в `Settings → Apps` или команду `install` в терминале. Колёсико мыши (`mwheel`) и скроллбары обеспечивают плавную попиксельную прокрутку списков, вывода терминала, настроек и кода. Оконная среда `desktop` поддерживает жесты (drag-to-restore максимизированных окон, snap к левому/правому/верхнему краю, клик по рабочему столу для снятия фокуса, `Esc` для закрытия App Launcher) и быстрые клавиши по префиксу `` ` `` (`` ` n ``/`` ` Left ``/`` ` Right ``, `` ` a ``, `` ` m ``, `` ` c ``, `` ` v ``). Консоль `TTY` работает в строго чёрно-белом режиме (`#000000` / `#FFFFFF`), а в строке ввода `Shell` поддерживаются `Home`/`End`, `Ctrl+Left`/`Ctrl+Right`, `Ctrl+L`, `Ctrl+U`, `Ctrl+Space` автодополнение и `Ctrl+C`/`Ctrl+V`. В **Editor** и **Files** также подключены `Home`/`End` (`Shift+Home`/`End` в редакторе) и `Esc`.

## Компилятор Python → PenScript (`tools/py2ps.py`) и SDK
Транспилятор `py2ps` компилирует подмножество Python (**PenPy**: классы с `__init__`/полями/методами, множественные списки поверх сегментированного `VM_ARR`, функции с параметрами по умолчанию и изоляцией локальных переменных, `if/elif/else`, `while`, `for`, `break`/`continue`, f-строки, кортежную распаковку, `and`/`or`/`not`) в байткод-исходник `.ps`.

```bash
# Компиляция в .ps
python tools/py2ps.py apps/cube3d.py -o cube3d.ps

# Однострочный пакет PENOS_PKG1 для быстрой установки в PenOS (Install / Install App / install)
python tools/py2ps.py apps/cube3d.py --oneliner
```

Документация для разработки и LLM-генерации приложений:
- [`sdk/penos.py`](sdk/penos.py) — типизированные заглушки системного API (`app`, `win`, `clip`, `gfx`, `inp`, `sys`, `vfs`, `ui`, `cfg`, математика в градусах)
- [`sdk/PENPY_SPEC.md`](sdk/PENPY_SPEC.md) — точная спецификация PenPy, правила работы с памятью и строгой типизацией `str`/`list`

## Архитектура репозитория
- `sb3gen/` — компилятор AST → Scratch 3.0, минификатор ID (`optimizer.py`), валидатор 5 МБ и стандартных опкодов (`validator.py`), `_twconfig_`, `ListMonitor`.
- `penos/kernel/`, `penos/state.py`, `penos/config.py` — ядро `dt`-цикла, таблица процессов (`PROC_ACTIVE`/`PROC_DIRTY`), дисплей-лист, `EXPORT_BUF` и `VM_SPAWN_Q`.
- `penos/gfx/` — 100% Pen-движок (векторный ASCII-шрифт, стек клиппинга Лианга–Барски, `fill_rect`, `fill_rrect`, `stroke_rrect`, `fill_circle`, нативная векторная заливка `fill_tri` через инцентр и вписанную окружность без сканлайн-лесенок, единый набор векторных микроиконок `DL_ICON`).
- `penos/input/`, `penos/fs/`, `penos/shell/`, `penos/pkg/` — клавиатура (2-key rollover, `Shift`, `Ctrl`, `Delete`), мышь и колёсико (`mwheel` без расширений), inode-VFS (вложенный `mkdir`, `mv`, `cp`, `append`, `rm -r`, `/etc/apps.conf`, `/etc/assoc.conf`, `/etc/settings.cfg`, встроенные `/bin/files.ps`, `/bin/editor.ps`, `/bin/vector.ps`, `/bin/settings.ps` и `/home/user/poster.vec`, однострочный снимок `PENOS_SNAP1|`), строго чёрно-белый `TTY` (`#000000` / `#FFFFFF`), Shell с автопоиском `/bin/<cmd>.ps`, редактированием строки ввода по курсору (`Left`/`Right`/`Delete`/`Backspace`), горячими клавишами `Ctrl+C`/`Ctrl+V`, командами `install` (`PENOS_PKG1`), `assoc`/`open`/`export <path>`/`snap save|load`/`cfg`/`clip`, интерактивным скроллбаром и пакетным менеджером.
- `penos/wm/` — `Session` (`tilewm` / `desktop` в стиле **Material 3 Expressive** с живыми пресетами тем `dark`/`light`/`ocean`/`sunset`, глобальным масштабированием `ui_scale` `75%`/`85%`/`100%`, кастомным `accent`/`wallpaper`, `anim_scale`, `show_fps`, `win_radius`, `win_shadow`, `bg_grid`, `dock_compact`, `show_tty`, `dblclick_ms`, `cursor_blink`, `default_wm`, чистым Z-рендером алгоритмом художника, Occlusion Culling, пропуском пустых кадров, нелинейной системой анимаций **M3 Expressive Motion** по `timer`: параллельные анимации окон и App Launcher без срыва соседних окон, схлопывание при закрытии, полупрозрачный морфинг Minimize/Unminimize в док, каскадный App Launcher, плавное расширение/сжатие пилюль дока, изоляция мыши, Maximize/Restore, ресайз окон, маршрутизация `mwheel`).
- `penos/runtime/` — **Runtime v2**: 4 одновременных GUI-слота (`pid = 1..4`) + выделенный CLI-слот (`pid = 0`), сегментированные байткод (`65 536` инстр.) / переменные (`8 192`) / стек (`512`) / куча `VM_ARR` (`131 072` ячеек на процесс), лимиты `1 000 000` (GUI) / `2 000 000` (CLI и `init`) шагов, аргумент запуска `arg`, `mwheel`, `ctrl`, syscalls `kdown`, `tri`, `atan2`, `randf`, `arr_*`, `vfs_ls`/`mv`/`cp`/`append`/`stat`, `str_len`/`str_sub`/`str_find`, `rgb`, `clip_set`/`clip_get`, `cfg_get`/`cfg_set`/`cfg_reload`, `sys.info`/`sys.snap_save`/`sys.set_wm`/`sys.app_install`/`sys.prompt`/`sys.open_editor`/`sys.import_file`, `win_title`/`win_close`, `sys_export`, `sys_spawn` и нативный immediate-mode UI-кит (`ui.color`, `ui.hit`, `ui.panel`, `ui.button`, `ui.toggle`, `ui.slider`, `ui.tab`).
- `apps/`, `examples/` — внешние примеры PenPy-приложений (`cube3d.py`, `paint.py`, `campfire.py`, `files.py`, `editor.py`, `vector.py`, `settings.py`), компилируемые через `tools/py2ps.py`.
- `tests/` — автотесты пайплайна, валидатора, `py2ps` (включая референсную VM) и подсистем Этапов 1–6.

## Сборка и проверка
```bash
python build.py
python -m unittest discover -s tests -v
```
Отладочная сборка с сохранением комментариев:
```bash
python build.py --keep-comments
```
