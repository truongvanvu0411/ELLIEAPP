from __future__ import annotations

import socket
import sys
import threading
import time
import tkinter as tk
import traceback
import webbrowser
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

import uvicorn

from app.constants import APP_NAME, APP_TITLE, BUNDLED_LOGO_PATH, LOGO_PATH
from app.web.server import create_app


def launcher_log_path() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).with_suffix(".log")
    return Path(__file__).resolve().with_name("ellie_web_launcher.log")


def write_launcher_log(message: str) -> None:
    log_path = launcher_log_path()
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8") as handle:
        handle.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {message}\n")


def log_uncaught_exception(exc_type, exc_value, exc_traceback) -> None:
    write_launcher_log("Unhandled exception:\n" + "".join(traceback.format_exception(exc_type, exc_value, exc_traceback)))


sys.excepthook = log_uncaught_exception


def resolve_logo_path() -> Path | None:
    for candidate in (BUNDLED_LOGO_PATH, LOGO_PATH):
        path = Path(candidate)
        if path.exists():
            return path
    return None


def healthcheck(url: str, timeout: float = 0.5) -> bool:
    try:
        with urlopen(f"{url}/api/health", timeout=timeout) as response:
            return response.status == 200
    except (URLError, OSError):
        return False


def port_is_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        return sock.connect_ex(("127.0.0.1", port)) != 0


def pick_port(preferred: int = 8000) -> tuple[int, bool]:
    if healthcheck(f"http://127.0.0.1:{preferred}"):
        return preferred, True
    if port_is_free(preferred):
        return preferred, False
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1]), False


class EllieWebLauncher:
    def __init__(self) -> None:
        self.port, self.using_existing_server = pick_port()
        self.url = f"http://127.0.0.1:{self.port}"
        self.server: uvicorn.Server | None = None
        self.server_thread: threading.Thread | None = None
        self.browser_opened = False
        self.failed = False
        self.start_time = time.time()

        self.root = tk.Tk()
        self.root.title(f"{APP_NAME} Web Launcher")
        self.root.geometry("430x240")
        self.root.minsize(430, 240)
        self.root.configure(bg="#EEF3FF")
        self.root.protocol("WM_DELETE_WINDOW", self.shutdown)

        self.logo_image = None
        logo_path = resolve_logo_path()
        if logo_path:
            try:
                self.logo_image = tk.PhotoImage(file=str(logo_path))
                self.root.iconphoto(True, self.logo_image)
            except tk.TclError:
                self.logo_image = None

        self._build_ui()

        if self.using_existing_server:
            self.set_status("Ellie Web dang dung san tren may nay.", tone="#2E9B72")
            self.open_button.config(state="normal")
            self.stop_button.config(state="disabled")
            self.open_browser()
        else:
            self.set_status("Dang khoi dong Ellie Web...", tone="#5C60E8")
            self.start_server()
            self.root.after(250, self.wait_until_ready)

    def _build_ui(self) -> None:
        card = tk.Frame(self.root, bg="#FFFFFF", bd=0, highlightthickness=1, highlightbackground="#D8E1F7")
        card.pack(fill="both", expand=True, padx=18, pady=18)

        header = tk.Frame(card, bg="#FFFFFF")
        header.pack(fill="x", padx=18, pady=(18, 12))

        badge = tk.Label(
            header,
            text="Ellie",
            bg="#5C60E8",
            fg="#FFFFFF",
            font=("Segoe UI Semibold", 14),
            width=8,
            padx=10,
            pady=10,
        )
        badge.pack(side="left")

        title_wrap = tk.Frame(header, bg="#FFFFFF")
        title_wrap.pack(side="left", padx=(12, 0))

        tk.Label(
            title_wrap,
            text="Ellie Web",
            bg="#FFFFFF",
            fg="#1E2140",
            font=("Segoe UI Semibold", 18),
        ).pack(anchor="w")
        tk.Label(
            title_wrap,
            text="Launcher mo ban web local de gui cho nguoi dung khac.",
            bg="#FFFFFF",
            fg="#627199",
            font=("Segoe UI", 10),
        ).pack(anchor="w")

        self.status_label = tk.Label(
            card,
            text="",
            bg="#F6F8FF",
            fg="#42537A",
            font=("Segoe UI", 10),
            justify="left",
            wraplength=360,
            padx=14,
            pady=12,
        )
        self.status_label.pack(fill="x", padx=18, pady=(0, 10))

        self.url_label = tk.Label(
            card,
            text=self.url,
            bg="#FFFFFF",
            fg="#5C60E8",
            font=("Consolas", 11),
        )
        self.url_label.pack(anchor="w", padx=18)

        hint = tk.Label(
            card,
            text="Gui file .exe cho nguoi khac. Khi ho mo file, browser se tu mo vao dung dia chi local nay.",
            bg="#FFFFFF",
            fg="#627199",
            font=("Segoe UI", 9),
            justify="left",
            wraplength=360,
        )
        hint.pack(anchor="w", padx=18, pady=(12, 18))

        actions = tk.Frame(card, bg="#FFFFFF")
        actions.pack(fill="x", side="bottom", padx=18, pady=(0, 18))

        self.open_button = tk.Button(
            actions,
            text="Mo Ellie Web",
            command=self.open_browser,
            state="disabled",
            bg="#5C60E8",
            fg="#FFFFFF",
            activebackground="#4F53D1",
            activeforeground="#FFFFFF",
            relief="flat",
            bd=0,
            padx=16,
            pady=10,
            font=("Segoe UI Semibold", 10),
            cursor="hand2",
        )
        self.open_button.pack(side="left")

        self.stop_button = tk.Button(
            actions,
            text="Dung app",
            command=self.shutdown,
            bg="#EEF2FF",
            fg="#42537A",
            activebackground="#E3E9FF",
            activeforeground="#42537A",
            relief="flat",
            bd=0,
            padx=16,
            pady=10,
            font=("Segoe UI Semibold", 10),
            cursor="hand2",
        )
        self.stop_button.pack(side="right")

    def set_status(self, message: str, tone: str) -> None:
        self.status_label.config(text=message, fg=tone)

    def start_server(self) -> None:
        config = uvicorn.Config(
            create_app(),
            host="127.0.0.1",
            port=self.port,
            reload=False,
            log_level="warning",
            log_config=None,
            access_log=False,
        )
        self.server = uvicorn.Server(config)
        self.server.install_signal_handlers = lambda: None
        self.server_thread = threading.Thread(target=self.run_server, daemon=True, name="ellie-web-server")
        self.server_thread.start()

    def run_server(self) -> None:
        try:
            write_launcher_log(f"Starting uvicorn on {self.url}")
            self.server.run()
            write_launcher_log("Uvicorn server thread stopped cleanly.")
        except Exception:
            write_launcher_log("Server thread crashed:\n" + traceback.format_exc())
            raise

    def wait_until_ready(self) -> None:
        if self.failed:
            return
        if healthcheck(self.url):
            self.set_status(f"{APP_TITLE} da san sang. Browser se mo vao Ellie Web.", tone="#2E9B72")
            self.open_button.config(state="normal")
            self.open_browser()
            return
        if self.server_thread and not self.server_thread.is_alive():
            self.failed = True
            self.set_status("Khong the khoi dong Ellie Web. Vui long dong app va thu lai.", tone="#D95F7A")
            self.open_button.config(state="disabled")
            return
        if time.time() - self.start_time > 18:
            self.failed = True
            self.set_status("Khoi dong bi timeout. Vui long dong app va thu lai.", tone="#D95F7A")
            self.open_button.config(state="disabled")
            return
        self.root.after(300, self.wait_until_ready)

    def open_browser(self) -> None:
        self.browser_opened = True
        webbrowser.open(self.url, new=1)

    def shutdown(self) -> None:
        if self.server:
            self.server.should_exit = True
        if self.server_thread and self.server_thread.is_alive():
            self.server_thread.join(timeout=5)
        self.root.destroy()

    def run(self) -> None:
        self.root.mainloop()


def main() -> None:
    write_launcher_log("Launcher starting.")
    EllieWebLauncher().run()


if __name__ == "__main__":
    main()
