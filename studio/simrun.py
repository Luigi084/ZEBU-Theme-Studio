"""Mode « --sim » : fait tourner tools/sim_moonraker.py de ZEBU Screen dans ce processus.

Deux précautions, sans toucher au sous-module :
- la fausse imprimante n'écoute que sur 127.0.0.1 (pas d'alerte du pare-feu Windows, rien d'ouvert sur le réseau) ;
- elle s'arrête dès que le Studio disparaît, même s'il plante ou s'il est tué : sous Windows en attendant la
  fin du processus parent, ailleurs en surveillant qu'il est toujours notre parent.
Dans un exe sans console, il n'y a ni entrée ni sortie standard : on ne compte donc pas dessus.
"""
import os
import runpy
import sys
import threading
import time

from . import paths


def _watch_parent(parent):
    if os.name == "nt":
        import ctypes
        k32 = ctypes.windll.kernel32
        h = k32.OpenProcess(0x00100000, False, parent)          # SYNCHRONIZE
        if h:
            k32.WaitForSingleObject(h, 0xFFFFFFFF)
        os._exit(0)
    while os.getppid() == parent:
        time.sleep(0.5)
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
    for name in ("stdout", "stderr"):
        if getattr(sys, name) is None:                           # exe sans console
            setattr(sys, name, open(os.devnull, "w", encoding="utf-8"))
    threading.Thread(target=_watch_parent, args=(os.getppid(),), daemon=True).start()
    tools = os.path.join(paths.ZEBU, "tools")
    sys.path.insert(0, tools)                                    # « from sim_camera import … »
    _local_only()
    sys.argv = [os.path.join(tools, "sim_moonraker.py")] + list(args)
    try:
        runpy.run_path(sys.argv[0], run_name="__main__")
    except KeyboardInterrupt:
        pass
