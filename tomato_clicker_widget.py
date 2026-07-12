from __future__ import annotations

import ctypes
import json
import math
import os
import subprocess
import sys
import threading
import time
from pathlib import Path
from tkinter import Menu, TclError
import tkinter as tk

if sys.platform == "win32":
    import winsound
else:  # pragma: no cover - the widget is intended for Windows
    winsound = None


APP_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
RUNTIME_DIR = Path(sys.executable).resolve().parent if getattr(sys, "frozen", False) else APP_DIR
STATE_PATH = Path(os.environ.get("APPDATA", str(RUNTIME_DIR))) / "TomatoClickerWidget" / "widget-state.json"

SOUND_DIRS = (
    RUNTIME_DIR / "assets" / "sounds",
    APP_DIR / "assets" / "sounds",
)
TOMATO_SOUNDS = {
    "green": ("tomato-green.wav", "tomato-green.m4a", "tomato-green.mp3"),
    "red": ("tomato-red.wav", "tomato-red.m4a", "tomato-red.mp3"),
}

IMAGE_PATHS = {
    "normal": APP_DIR / "assets" / "tomato-clicker-normal.png",
    "green": APP_DIR / "assets" / "tomato-clicker-green-pressed.png",
    "red": APP_DIR / "assets" / "tomato-clicker-red-pressed.png",
}

TRANSPARENT_COLOR = "#06121a"
WINDOW_W = 200
WINDOW_H = 114
FRAME_MS = 16
CLICK_DRAG_THRESHOLD = 6
SOUND_SEGMENTS_MS = {
    "green": (80, 360),
    "red": (80, 360),
}


class TomatoClickSound:
    def play(self, name: str) -> None:
        sound_path = self._find_sound(name)
        if sound_path is None:
            print(f"No sound file found for {name}.")
            return

        thread = threading.Thread(target=self._play_file, args=(sound_path, name), daemon=True)
        thread.start()

    @staticmethod
    def _find_sound(name: str) -> Path | None:
        filenames = TOMATO_SOUNDS.get(name, TOMATO_SOUNDS["red"])
        for directory in SOUND_DIRS:
            for filename in filenames:
                path = directory / filename
                if path.exists():
                    return path
        return None

    def _play_file(self, path: Path, name: str) -> None:
        suffix = path.suffix.lower()
        if suffix == ".wav" and winsound is not None:
            try:
                winsound.PlaySound(str(path), winsound.SND_FILENAME)
                return
            except RuntimeError:
                pass

        if self._play_with_powershell(path, name) == 0:
            return

        if self._play_with_mci(path, name) == 0:
            return

        print(f"Could not play sound file: {path}")

    @staticmethod
    def _play_with_powershell(path: Path, name: str) -> int:
        uri = path.as_uri().replace("'", "''")
        start_ms, duration_ms = SOUND_SEGMENTS_MS.get(name, (0, 220))
        command = (
            "Add-Type -AssemblyName PresentationCore; "
            "$player = New-Object System.Windows.Media.MediaPlayer; "
            f"$player.Open([Uri]::new('{uri}')); "
            "$player.Volume = 1.0; "
            "while (-not $player.NaturalDuration.HasTimeSpan) { Start-Sleep -Milliseconds 5 }; "
            f"$player.Position = [TimeSpan]::FromMilliseconds({start_ms}); "
            "$player.Play(); "
            f"Start-Sleep -Milliseconds {duration_ms}; "
            "$player.Stop(); "
            "$player.Close()"
        )
        flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        try:
            result = subprocess.run(
                ["powershell", "-STA", "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-Command", command],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=flags,
                timeout=4,
                check=False,
            )
            return result.returncode
        except (OSError, subprocess.SubprocessError):
            return 1

    @staticmethod
    def _play_with_mci(path: Path, name: str) -> int:
        if winsound is None:
            return 1

        alias = f"tomato_click_{time.monotonic_ns()}"
        if TomatoClickSound._mci(f'open "{path}" alias {alias}') != 0:
            if TomatoClickSound._mci(f'open "{path}" type mpegvideo alias {alias}') != 0:
                return 1

        try:
            TomatoClickSound._mci(f"setaudio {alias} volume to 1000")
            start_ms, duration_ms = SOUND_SEGMENTS_MS.get(name, (0, 220))
            end_ms = start_ms + duration_ms
            TomatoClickSound._mci(f"set {alias} time format milliseconds")
            return TomatoClickSound._mci(f"play {alias} from {start_ms} to {end_ms} wait")
        finally:
            TomatoClickSound._mci(f"close {alias}")

    @staticmethod
    def _mci(command: str) -> int:
        return ctypes.windll.winmm.mciSendStringW(command, None, 0, None)


class TomatoClickerWidget:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("Tomato Clicker")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.configure(bg=TRANSPARENT_COLOR)

        try:
            self.root.wm_attributes("-transparentcolor", TRANSPARENT_COLOR)
        except TclError:
            pass

        self.canvas = tk.Canvas(
            self.root,
            width=WINDOW_W,
            height=WINDOW_H,
            bg=TRANSPARENT_COLOR,
            highlightthickness=0,
            bd=0,
        )
        self.canvas.pack(fill="both", expand=True)

        self.sound = TomatoClickSound()
        self.images = self._load_images()
        self.image_item: int | None = None
        self.pointer_target: str | None = None
        self.visual_state = "normal"
        self.press_until = 0.0
        self.drag_origin: tuple[int, int] | None = None
        self.drag_start: tuple[int, int] | None = None
        self.drag_moved = False

        self._place_window()
        self._install_events()
        self._install_menu()
        self._apply_toolwindow_hint()
        self._draw_loop()

    def run(self) -> None:
        self.root.mainloop()

    @staticmethod
    def _load_images() -> dict[str, tk.PhotoImage]:
        images = {}
        for name, path in IMAGE_PATHS.items():
            if not path.exists():
                raise FileNotFoundError(f"Missing tomato clicker image: {path}")
            images[name] = tk.PhotoImage(file=str(path))
        return images

    def _place_window(self) -> None:
        saved = self._load_position()
        if saved:
            x, y = saved
        else:
            self.root.update_idletasks()
            screen_w = self.root.winfo_screenwidth()
            screen_h = self.root.winfo_screenheight()
            x = max(16, screen_w - WINDOW_W - 80)
            y = max(16, int(screen_h * 0.38))

        self.root.geometry(f"{WINDOW_W}x{WINDOW_H}+{x}+{y}")

    def _install_events(self) -> None:
        self.canvas.bind("<ButtonPress-1>", self._start_pointer)
        self.canvas.bind("<B1-Motion>", self._drag)
        self.canvas.bind("<ButtonRelease-1>", self._end_pointer)

    def _install_menu(self) -> None:
        menu = Menu(self.root, tearoff=False)
        menu.add_command(label="Quit", command=self._quit)
        self.canvas.bind("<Button-3>", lambda event: menu.tk_popup(event.x_root, event.y_root))
        self.root.bind("<Control-Shift-Q>", lambda _event: self._quit())

    def _apply_toolwindow_hint(self) -> None:
        if sys.platform != "win32":
            return

        try:
            hwnd = self.root.winfo_id()
            user32 = ctypes.windll.user32
            gwl_exstyle = -20
            ws_ex_toolwindow = 0x00000080
            ws_ex_appwindow = 0x00040000

            get_window_long = getattr(user32, "GetWindowLongPtrW", user32.GetWindowLongW)
            set_window_long = getattr(user32, "SetWindowLongPtrW", user32.SetWindowLongW)
            style = get_window_long(hwnd, gwl_exstyle)
            style = (style | ws_ex_toolwindow) & ~ws_ex_appwindow
            set_window_long(hwnd, gwl_exstyle, style)
        except Exception:
            pass

    def _start_pointer(self, event: tk.Event) -> None:
        self.drag_origin = (event.x_root - self.root.winfo_x(), event.y_root - self.root.winfo_y())
        self.drag_start = (event.x_root, event.y_root)
        self.drag_moved = False
        self.pointer_target = self._hit_test(event.x, event.y)
        if self.pointer_target is not None:
            self._click(self.pointer_target)

    def _drag(self, event: tk.Event) -> None:
        if self.drag_start is not None:
            moved = math.hypot(event.x_root - self.drag_start[0], event.y_root - self.drag_start[1])
            if moved > CLICK_DRAG_THRESHOLD:
                self.drag_moved = True
                self.pointer_target = None
                self.visual_state = "normal"

        if not self.drag_origin:
            return

        dx, dy = self.drag_origin
        self.root.geometry(f"+{event.x_root - dx}+{event.y_root - dy}")

    def _end_pointer(self, event: tk.Event) -> None:
        self.drag_origin = None
        self.drag_start = None
        self.drag_moved = False
        self.pointer_target = None
        self._save_position()

    def _click(self, target: str) -> None:
        self.visual_state = target
        self.press_until = time.monotonic() + 0.16
        self.sound.play(target)

    @staticmethod
    def _hit_test(x: int, y: int) -> str | None:
        if 4 <= x <= 99 and 0 <= y <= 93:
            return "green"
        if 101 <= x <= 196 and 0 <= y <= 93:
            return "red"
        return None

    def _draw_loop(self) -> None:
        if self.press_until and time.monotonic() >= self.press_until:
            self.visual_state = "normal"
            self.press_until = 0.0

        image = self.images[self.visual_state]
        if self.image_item is None:
            self.image_item = self.canvas.create_image(0, 0, anchor="nw", image=image)
        else:
            self.canvas.itemconfigure(self.image_item, image=image)
        self.canvas.coords(self.image_item, 0, 0)

        self.root.after(FRAME_MS, self._draw_loop)

    def _save_position(self) -> None:
        data = {"x": self.root.winfo_x(), "y": self.root.winfo_y()}
        try:
            STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
            STATE_PATH.write_text(json.dumps(data), encoding="utf-8")
        except OSError:
            pass

    @staticmethod
    def _load_position() -> tuple[int, int] | None:
        try:
            data = json.loads(STATE_PATH.read_text(encoding="utf-8"))
            x = int(data["x"])
            y = int(data["y"])
            return x, y
        except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError):
            return None

    def _quit(self) -> None:
        self._save_position()
        self.root.destroy()


def self_test() -> None:
    for path in IMAGE_PATHS.values():
        if not path.exists():
            raise SystemExit(f"Missing image asset: {path}")

    green_sound = TomatoClickSound._find_sound("green")
    red_sound = TomatoClickSound._find_sound("red")
    if green_sound is None:
        raise SystemExit("Missing green tomato sound")
    if red_sound is None:
        raise SystemExit("Missing red tomato sound")

    if TomatoClickerWidget._hit_test(50, 40) != "green":
        raise SystemExit("Green tomato hit target failed")

    if TomatoClickerWidget._hit_test(150, 40) != "red":
        raise SystemExit("Red tomato hit target failed")

    print(f"green sound: {green_sound.name}")
    print(f"red sound: {red_sound.name}")
    print("self-test ok")


def sound_test() -> None:
    sound = TomatoClickSound()
    print("play green")
    sound.play("green")
    time.sleep(1.8)
    print("play red")
    sound.play("red")
    time.sleep(1.8)


def main() -> None:
    if "--self-test" in sys.argv:
        self_test()
        return

    if "--sound-test" in sys.argv:
        sound_test()
        return

    if os.name != "nt":
        print("Tomato Clicker Widget is designed for Windows always-on-top use.")

    app = TomatoClickerWidget()
    app.run()


if __name__ == "__main__":
    main()
