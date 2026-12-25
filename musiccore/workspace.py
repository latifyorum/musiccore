"""Start the three Musiccore web apps on localhost."""

import argparse
from contextlib import ExitStack
from http.server import ThreadingHTTPServer
import socket
from threading import Thread
import webbrowser


HOST = "127.0.0.1"


class LocalServer(ThreadingHTTPServer):
    # On Windows, SO_REUSEADDR can let a second listener take the same port.
    allow_reuse_address = not hasattr(socket, "SO_EXCLUSIVEADDRUSE")

    def server_bind(self):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def port_number(value):
    port = int(value)
    if not 1 <= port <= 65535:
        raise argparse.ArgumentTypeError("Port 1 ile 65535 arasında olmalı.")
    return port


def main(argv=None):
    parser = argparse.ArgumentParser(description="Musiccore web uygulamalarını başlatır.")
    parser.add_argument("--port", type=port_number, default=8767, help="ChordGen portu")
    parser.add_argument("--bassgen-port", type=port_number, default=8765)
    parser.add_argument("--riffgen-port", type=port_number, default=8766)
    parser.add_argument("--no-browser", action="store_true", help="Tarayıcıyı açma")
    args = parser.parse_args(argv)
    if len({args.port, args.bassgen_port, args.riffgen_port}) != 3:
        parser.error("Her uygulamaya farklı bir port verin.")

    try:
        from bassgen import web as bassgen
        from chordgen import web as chordgen
        from riffgen import gui as riffgen
    except ModuleNotFoundError as error:
        parser.exit(1, f"Eksik modül: {error.name}. Çalışma alanı için ChordGen, RiffGen ve BassGen'i kurun.\n")

    riffgen.UI_LANG = riffgen.i18n.pick_lang()
    apps = (
        ("BassGen", args.bassgen_port, bassgen.Handler),
        ("RiffGen", args.riffgen_port, riffgen.Handler),
        ("ChordGen", args.port, chordgen.Handler),
    )
    try:
        with ExitStack() as stack:
            servers = []
            for name, port, handler in apps:
                try:
                    server = stack.enter_context(LocalServer((HOST, port), handler))
                except OSError as error:
                    parser.exit(1, f"{name} {HOST}:{port} adresinde başlatılamadı: {error}\n")
                servers.append(server)

            chordgen.TARGETS.update(bassgen=args.bassgen_port, riffgen=args.riffgen_port)
            chord_server = servers[-1]
            for server in servers[:-1]:
                thread = Thread(target=server.serve_forever, daemon=True)
                thread.start()
                stack.callback(server.shutdown)

            workspace_url = f"http://{HOST}:{args.port}/workspace"
            print(f"Musiccore  {workspace_url}", flush=True)
            print("Kapatmak için Ctrl+C.", flush=True)
            if not args.no_browser:
                webbrowser.open(workspace_url)
            chord_server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
