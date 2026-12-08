# PenOS — 100% Pen Modular OS for Scratch 3.0 / TurboWarp

Модульная 100% Pen-ОС на базе Python→`.sb3` компилятора `sb3gen`, включающая многозадачный рантайм **Runtime v2**, виртуальную ФС, оконные среды (`tilewm` и `desktop`), текстовый редактор, файловый менеджер и собственный компилятор с Python на PenScript (**`py2ps`**).

## Целевая среда и совместимость
- Разрешение: `640×360`
- Частота: `60 FPS` (адаптивный `dt`-цикл работает и на `240 FPS`)
- High Quality Pen (`hq: true`), без fencing (`fencing: false`)
- **100% совместимость со Scratch 3.0**: `project.json` = `2.57 МБ` (`48.96%` от лимита 5 МБ), списки ≤ `200 000`, только стандартные блоки + расширение Pen.

## Быстрый запуск в TurboWarp
1. Скачайте `penos-v0.5.3.sb3` из раздела [Releases](../../releases) (или `dist/penos-v0.5.3.sb3`).
2. Откройте [TurboWarp Editor](https://turbowarp.org/editor?fps=60) → **Файл → Загрузить с компьютера** → выберите `penos-v0.5.3.sb3` и нажмите зелёный флаг.
3. Попробуйте в терминале:
   ```text
   pkg install desktop
   startx desktop
   cube3d
   ```
   Затем переключитесь на `Terminal` и запустите `paint` — оба Python-приложения будут работать одновременно.

## Компилятор Python → PenScript (`tools/py2ps.py`) и SDK
Транспилятор `py2ps` компилирует подмножество Python (**PenPy**: классы с `__init__`/полями/методами, множественные списки поверх сегментированного `VM_ARR`, функции с параметрами по умолчанию и изоляцией локальных переменных, `if/elif/else`, `while`, `for`, `break`/`continue`, f-строки, кортежную распаковку, `and`/`or`/`not`) в байткод-исходник `.ps`.

```bash
# Компиляция в .ps
python tools/py2ps.py apps/cube3d.py -o cube3d.ps

# Однострочник для быстрой вставки в команду 'import' внутри PenOS
python tools/py2ps.py apps/cube3d.py --oneliner
```

Документация для разработки и LLM-генерации приложений:
- [`sdk/penos.py`](sdk/penos.py) — типизированные заглушки системного API (`app`, `win`, `clip`, `gfx`, `inp`, `sys`, `vfs`, математика в градусах)
- [`sdk/PENPY_SPEC.md`](sdk/PENPY_SPEC.md) — точная спецификация PenPy, правила работы с памятью и строгой типизацией `str`/`list`

## Архитектура репозитория
- `sb3gen/` — компилятор AST → Scratch 3.0, минификатор ID (`optimizer.py`), валидатор 5 МБ и стандартных опкодов (`validator.py`), `_twconfig_`, `ListMonitor`.
- `penos/kernel/`, `penos/state.py`, `penos/config.py` — ядро `dt`-цикла, таблица процессов (`PROC_ACTIVE`/`PROC_DIRTY`), дисплей-лист, `EXPORT_BUF` и `VM_SPAWN_Q`.
- `penos/gfx/` — 100% Pen-движок (векторный ASCII-шрифт, клиппинг Лианга–Барски, `fill_rect`, `fill_circle`, clip-safe `fill_tri`, кеш сцены `SC_*` и `damage_replay`).
- `penos/input/`, `penos/fs/`, `penos/shell/`, `penos/pkg/` — клавиатура (2-key rollover, `Shift`), мышь, inode-VFS (вложенный `mkdir`, `mv`, `cp`, `append`, `rm -r`, `/etc/assoc.conf`), Shell с автопоиском `/bin/<cmd>.ps`, командами `assoc`/`open`/`export <path>`, пакетный менеджер.
- `penos/wm/`, `penos/files/`, `penos/editor/` — `Session` (`tilewm` / `desktop`, изоляция мыши, Maximize/Restore, ручной ресайз окон), файловый менеджер `Files` с поддержкой ассоциаций, текстовый редактор `Editor`.
- `penos/runtime/` — **Runtime v2**: 4 одновременных GUI-слота (`pid = 1..4`) + выделенный CLI-слот (`pid = 0`), сегментированные байткод (`65 536` инстр.) / переменные (`8 192`) / стек (`512`) / куча `VM_ARR` (`131 072` ячеек на процесс), лимиты `1 000 000` (GUI) / `2 000 000` (CLI и `init`) шагов, аргумент запуска `arg`, syscalls `kdown`, `tri`, `atan2`, `randf`, `arr_*`, `vfs_ls`/`mv`/`cp`/`append`/`stat`, `str_len`/`str_sub`/`str_find`, `rgb`, `clip_set`/`clip_get`, `win_title`/`win_close`, `sys_export`, `sys_spawn`.
- `apps/` — встроенные PenPy-приложения (`cube3d.py`, `paint.py`), автоматически компилируемые в `/bin/*.ps` при сборке.
- `tests/` — автотесты пайплайна, валидатора, `py2ps` (включая референсную VM) и подсистем Этапов 1–5.

## Сборка и проверка
```bash
python build.py
python -m unittest discover -s tests -v
```
Минимальная релизная сборка без комментариев (с сохранением `_twconfig_`):
```bash
python build.py --strip-comments
```
