"""Mode « --sim » : fait tourner tools/sim_moonraker.py de ZEBU Screen dans ce processus.

Deux précautions, sans toucher au sous-module :
- la fausse imprimante n'écoute que sur 127.0.0.1 (pas d'alerte du pare-feu Windows, rien d'ouvert sur le réseau) ;
- elle s'arrête dès que le Studio disparaît, même s'il plante : le Studio garde ouverte son entrée standard,
  et la fin de ce flux veut dire que le Studio n'est plus là.
"""
import os
import runpy
import sys
import threading

from . import paths


def _watch_parent():
    try:
        while sys.stdin.buffer.read(4096):
            pass
    except (OSError, ValueError, AttributeError):
        pass
    os._exit(0)


def _local_only():
    import http.server
    import websockets.asyncio.server as ws

    serve = ws.serve

    def serve_local(handler, host=None, port=None, **kw):
        return serve(handler, "127.0.0.1", port, **kw)
    ws.serve = serve_local

    class LocalServer(http.server.ThreadingHTTPServer):
        def __init__(self, address, handler, *a, **kw):
            super().__init__(("127.0.0.1", address[1]), handler, *a, **kw)
    http.server.ThreadingHTTPServer = LocalServer


def main(args):
    if sys.stdin is not None:
        threading.Thread(target=_watch_parent, daemon=True).start()
    tools = os.path.join(paths.ZEBU, "tools")
    sys.path.insert(0, tools)                           # « from sim_camera import … »
    _local_only()
    sys.argv = [os.path.join(tools, "sim_moonraker.py")] + list(args)
    try:
        runpy.run_path(sys.argv[0], run_name="__main__")
    except KeyboardInterrupt:
        pass
