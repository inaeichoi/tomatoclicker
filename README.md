# Tomato Clicker

Windows desktop tomato clicker widget built with Python and Tkinter.

## Run

Double-click `run-tomato-clicker.bat`, or run:

```powershell
python tomato_clicker_widget.py
```

Right-click the widget and choose `Quit` to close it. You can also press `Ctrl+Shift+Q`.

## Self Test

```powershell
python tomato_clicker_widget.py --self-test
```

## Build a Windows Release

Install build dependencies and create `dist/TomatoClicker.exe`:

```powershell
./scripts/build-windows.ps1 -Clean
```

The GitHub Actions workflow also builds a zip artifact automatically whenever code is pushed to `main`.

## Assets

- `assets/tomato-clicker-normal.png`
- `assets/tomato-clicker-green-pressed.png`
- `assets/tomato-clicker-red-pressed.png`
- `assets/sounds/tomato-green.m4a`
- `assets/sounds/tomato-red.m4a`

## Secrets

This app does not need an API key. Do not commit `.env`, tokens, passwords, or other private files.
