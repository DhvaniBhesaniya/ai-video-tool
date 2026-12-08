import argparse
import socket
import sys
import webbrowser
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from time import monotonic, sleep, time_ns
from uuid import uuid4

import uvicorn

from .frames import ROOT


class StudioServer(uvicorn.Server):
    def __init__(self, config: uvicorn.Config, *, runtime: Path, open_browser: bool, console):
        super().__init__(config)
        self.open_browser = open_browser
        self.console = console
        self.session = runtime / f"server-{config.port}-{time_ns()}-{uuid4().hex}.session"
        self.stop_request = self.session.with_suffix(".stop")

    def run(self, sockets=None) -> None:
        try:
            super().run(sockets=sockets)
        finally:
            self.session.unlink(missing_ok=True)
            self.stop_request.unlink(missing_ok=True)

    async def startup(self, sockets=None):
        await super().startup(sockets=sockets)
        if not self.started:
            return
        self.session.touch()
        address = f"http://{self.config.host}:{self.config.port}"
        stop_command = "Stop_Studio.cmd" if self.config.port == 8765 else f"Stop_Studio.cmd -Port {self.config.port}"
        print(f"Local AI Video Studio is running at {address}. Press Ctrl+C or run {stop_command} to stop.",
              file=self.console, flush=True)
        if self.open_browser:
            try:
                opened = webbrowser.open(address)
            except OSError:
                opened = False
            if not opened:
                print(f"Open {address} in your browser.", file=self.console, flush=True)

    async def on_tick(self, counter: int) -> bool:
        if counter % 10 == 0 and self.stop_request.is_file():
            self.should_exit = True
        return await super().on_tick(counter)


def is_listening(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=1):
            return True
    except OSError:
        return False


def stop_studio(runtime: Path, port: int) -> int:
    address = f"http://127.0.0.1:{port}"
    if not is_listening(port):
        print(f"No Studio server is listening at {address}.")
        return 0
    session = max(runtime.glob(f"server-{port}-*.session"), default=None)
    if session is None:
        print(f"No Studio session for this checkout was found at {address}. "
              "If an older Studio launcher is running there, press Ctrl+C in its terminal.", file=sys.stderr)
        return 1

    request = session.with_suffix(".stop")
    request.touch()
    print(f"Stopping Local AI Video Studio at {address}...", flush=True)
    deadline = monotonic() + 30
    while session.is_file() and monotonic() < deadline:
        sleep(0.2)
    if not session.is_file():
        request.unlink(missing_ok=True)
        print("Local AI Video Studio has stopped.")
        return 0
    if not is_listening(port):
        print("The studio is finishing active work and will exit when it is done.")
        return 0
    print("The studio has not responded to the stop request yet. Check its server log.", file=sys.stderr)
    return 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Local AI Video Studio in the current terminal.")
    parser.add_argument("--port", "-Port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--stop", action="store_true")
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error("port must be between 1024 and 65535")

    runtime = ROOT / ".studio"
    if args.stop:
        return stop_studio(runtime, args.port)

    if sys.platform == "win32":
        from ctypes import windll

        # The batch launcher can inherit a console setting that ignores Ctrl+C.
        windll.kernel32.SetConsoleCtrlHandler(None, False)

    runtime.mkdir(exist_ok=True)
    console = sys.stdout
    log_prefix = "server" if args.port == 8765 else f"server-{args.port}"
    with (
        (runtime / f"{log_prefix}.stdout.log").open("w", encoding="utf-8", buffering=1) as stdout,
        (runtime / f"{log_prefix}.stderr.log").open("w", encoding="utf-8", buffering=1) as stderr,
        redirect_stdout(stdout),
        redirect_stderr(stderr),
    ):
        config = uvicorn.Config("studio.app:app", host="127.0.0.1", port=args.port, use_colors=False)
        server = StudioServer(config, runtime=runtime, open_browser=not args.no_browser, console=console)
        try:
            server.run()
        except KeyboardInterrupt:
            pass
    return 0 if server.started else 1


if __name__ == "__main__":
    raise SystemExit(main())
