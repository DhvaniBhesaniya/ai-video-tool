import argparse
import sys
import webbrowser
from contextlib import redirect_stderr, redirect_stdout

import uvicorn

from .frames import ROOT


class StudioServer(uvicorn.Server):
    def __init__(self, config: uvicorn.Config, *, open_browser: bool, console):
        super().__init__(config)
        self.open_browser = open_browser
        self.console = console

    async def startup(self, sockets=None):
        await super().startup(sockets=sockets)
        if not self.started:
            return
        address = f"http://{self.config.host}:{self.config.port}"
        print(f"Local AI Video Studio is running at {address}. Press Ctrl+C to stop.", file=self.console, flush=True)
        if self.open_browser:
            try:
                opened = webbrowser.open(address)
            except OSError:
                opened = False
            if not opened:
                print(f"Open {address} in your browser.", file=self.console, flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Local AI Video Studio in the current terminal.")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    if sys.platform == "win32":
        from ctypes import windll

        # The batch launcher can inherit a console setting that ignores Ctrl+C.
        windll.kernel32.SetConsoleCtrlHandler(None, False)

    runtime = ROOT / ".studio"
    runtime.mkdir(exist_ok=True)
    console = sys.stdout
    with (
        (runtime / "server.stdout.log").open("w", encoding="utf-8", buffering=1) as stdout,
        (runtime / "server.stderr.log").open("w", encoding="utf-8", buffering=1) as stderr,
        redirect_stdout(stdout),
        redirect_stderr(stderr),
    ):
        config = uvicorn.Config("studio.app:app", host="127.0.0.1", port=args.port, use_colors=False)
        server = StudioServer(config, open_browser=not args.no_browser, console=console)
        try:
            server.run()
        except KeyboardInterrupt:
            pass
    return 0 if server.started else 1


if __name__ == "__main__":
    raise SystemExit(main())
