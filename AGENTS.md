# AGENTS.md — Rclone Mount Manager

> Everything an AI agent needs to work effectively on this project.

---

## Language

All code, comments, docstrings, log messages, UI strings, and commit messages **must be in English**. Convert any legacy non-English text when editing nearby code.

---

## Codebase at a Glance

```
RcloneMountManager/
├── RcloneMountManager.py   # Single-file app: all GUI + controller logic
├── test_gui.py             # Headless unit tests (PySide6 offscreen)
├── requirements.txt        # PySide6>=6.5.0
├── RcloneMountManager.spec # PyInstaller build spec
├── icon.ico
├── rclone.conf             # (Optional) Portable rclone config
├── configs/
│   ├── settings.json       # App configuration (custom rclone/rclone.conf paths, minimize_to_tray)
│   └── <id>.override.json  # Runtime UI overrides saved on mount
├── cache/<id>/             # VFS cache per remote
└── logs/
    ├── app.log             # Rotating, UTF-8, 2 MB × 6
    └── <id>/rclone.log
```

**One file.** All changes go in `RcloneMountManager.py`. The test file is `test_gui.py`.

---

## Key Classes

| Class | Purpose |
|---|---|
| `RemoteController` | Owns a `QProcess` running `rclone mount`, handles start/stop/cleanup |
| `MainWindow` | Top-level window; builds sidebar + right panel |
| `SettingsDialog` | Configuration dialog to customize rclone executable and rclone.conf paths |
| `RemoteWidget` | Right-hand details panel: status, buttons, collapsible settings, live log |
| `RemoteListItem` | Custom sidebar row widget (compact, 32 px tall) |
| `StatusIndicator` | Coloured dot label; `size=` param, default 10 px |
| `ModernButton` | Gradient `QPushButton`; `min_height=` param, default 36 px |
| `ModernCard` | Dark `QFrame` used as a section container |

---

## Layout Rules (do not break these)

- **Right panel** (`RemoteWidget`) must stay inside `self.details_scroll` (`QScrollArea`, `widgetResizable=True`, no horizontal scrollbar). Removing it forces a minimum window height that breaks small screens.
- **Sidebar stretch**: `sidebar_layout` must use stretch `0 / 1 / 0` for header / `list_widget` / footer so the list fills available space and scrolls when there are many remotes.
- **Sidebar items**: `QListWidgetItem.setSizeHint(QSize(250, 32))`, inner margins `(8, 4, 8, 4)`, spacing `8`, `Qt.AlignVCenter`.
- **Selection sync**: `on_remote_clicked` must call `list_widget.setCurrentItem(item)` after loading the remote in the details panel.
- **Mount Settings** section (`settings_card`) is collapsible; default state is collapsed (`group_settings.isHidden() == True`). Toggle via `toggle_settings()`.
- **System Tray & Minimize**: Minimizing `MainWindow` hides it from the taskbar to the System Tray by default (`minimize_to_tray: True` in `configs/settings.json`, toggleable in `SettingsDialog`). Single/double-clicking the tray icon calls `restore_from_tray()`; right-clicking provides `Open / Restore`, `Settings...`, and `Exit` (`quit_application()`, which hides the tray icon and exits cleanly).
- **Scrollbar stylesheet**: always declare `QScrollBar::add-page` and `QScrollBar::sub-page` with `background: none` to prevent rendering artifacts.

---

## Remote Discovery & Controller Behaviour

```
start_mount()  →  builds rclone command, starts QProcess, sets is_running = True
stop_mount()   →  Windows: terminate() + taskkill fallback after 3 s
                  Linux:   fusermount -u <mountpoint>, then terminate()
_cleanup()     →  deletes cache/logs only if path.is_relative_to(BASE_DIR)  ← safety check, never remove
```

- **Remote discovery**: `refresh_remotes()` discovers remotes directly from `rclone.conf` sections. Legacy `.properties` files are deprecated and ignored.
- **Config resolution order for `--config`**: Custom path in `configs/settings.json` (if configured) → `CONFIGS_DIR/rclone.conf` → `BASE_DIR/rclone.conf` (portable) → `$RCLONE_CONFIG` → OS default path (`%APPDATA%/rclone/rclone.conf` or `~/.config/rclone/rclone.conf`).
- **Executable resolution order**: Custom path in `configs/settings.json` (if configured) → `BASE_DIR/rclone.exe` (portable) → system PATH (`shutil.which("rclone")`).
- **Overrides**: Mount options use `_DEFAULT_PARAMS` as base defaults; customized parameters and customizable friendly aliases (`display_name`) are saved to `configs/<id>.override.json` (with backward compatibility fallback to `remotes/<id>.override.json`).
- **RemoteController constructor**: `RemoteController(remote_id, remote_type="", conf_path=None)`.
- **RemoteController info**: `get_info()["name"]` returns `display_name` if present, falling back to `remote_id`.
- **Mountpoint `auto` on Windows**: passes `*` as the mountpoint argument (auto-assign drive letter).

---

## Logging

```python
RotatingFileHandler(APP_LOG, maxBytes=2*1024*1024, backupCount=6, encoding='utf-8')
```

`encoding='utf-8'` is mandatory on Windows to avoid `UnicodeEncodeError` with emoji characters in log strings.

---

## Portable Path Resolution

```python
get_base_dir()   # dev → Path(__file__).parent  |  exe → Path(sys.executable).parent
get_icon_path()  # checks sys._MEIPASS first (PyInstaller), then BASE_DIR
```

Always use `BASE_DIR` for relative path resolution, never `os.getcwd()`.

---

## Verification (run after every change)

```bash
# 1. Syntax
python -m py_compile RcloneMountManager.py

# 2. Tests (headless, no display required)
python -m unittest -v test_gui.py
```

Tests use `QApplication(["-platform", "offscreen"])`. Never depend on an active display. All tests live in a single `TestRcloneMountManager(unittest.TestCase)` class.

When adding a new test:
- Import only what you need inside the test method to keep setup fast.
- Prefer asserting structural properties (widget hierarchy, margins, flags) over pixel-level layout.
- Clean up any temp files in `tearDown` or `finally` blocks.

---

## Building

```bash
# PyInstaller (uses existing spec)
pyinstaller RcloneMountManager.spec
```

The `.spec` file already bundles `icon.ico` via `datas=[('icon.ico', '.')]`.

---

## Coding Conventions

- PEP 8. No type-ignore hacks without a comment explaining why.
- Docstrings on every class and non-trivial method.
- Use `logger.info/warning/error` — never bare `print()` in production code paths.
- Keep all Qt stylesheet strings as raw inline strings inside the relevant `__init__`. Do not move them to a separate theme file unless the user requests it.
- Do not introduce new dependencies without updating `requirements.txt`.
