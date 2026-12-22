"""The QGIS starter of the panels' viewer (rows KIT_code_sync_rows.md CS3). Keep this file small and unchanged: QGIS
loads it once, with --code; it loads qgis_listener as a module, and every 3 s reloads it in place when one of the
listener's files changed on disk (the layers, the map and the window stay; no QGIS restart).
"""
import importlib
import os
import sys
import time

from qgis.PyQt.QtCore import QTimer
from qgis.utils import iface

_HERE = os.environ.get("COWORK_VIEWERS") or ""
for _p in (_HERE, os.path.dirname(_HERE)):
    if _p and _p not in sys.path:
        sys.path.insert(0, _p)
os.environ["COWORK_LISTENER_BOOT"] = "1"           # the listener does not start itself on import (CS4)

import code_sync  # noqa: E402
import qgis_listener  # noqa: E402

_FILES = {}


def _watch():
    names = ("qgis_listener.py", "step_package_qgis.py", "layer_orders.py")
    extra = [os.path.join(_HERE, n) for n in names] + [os.path.join(os.path.dirname(_HERE), "cowork_ui", "palette.json")]
    _FILES.clear()
    _FILES.update({f: code_sync._stat(f) for f in extra if os.path.exists(f)})


def _check():
    try:
        if code_sync._diff(_FILES):
            _reload()
    except Exception as e:  # noqa: BLE001
        iface.messageBar().pushWarning("City DSM", f"Panel link: the check for new code failed ({e})")


def _reload():
    global qgis_listener
    _watch()                                      # once per change, also when the reload fails
    try:
        state = qgis_listener.stop()
    except Exception as e:  # noqa: BLE001
        iface.messageBar().pushWarning("City DSM", f"Panel link: could not stop the old code ({e}); it keeps running")
        return
    try:
        qgis_listener = importlib.reload(qgis_listener)
        qgis_listener.start(first=False, state=state)
        code_sync.register("qgis", extra=list(_FILES))
        iface.messageBar().pushInfo("City DSM", f"Panel link updated ({time.strftime('%H:%M:%S')})")
    except Exception as e:  # noqa: BLE001
        iface.messageBar().pushCritical("City DSM", f"Panel link: the new code failed to start ({e}); close this "
                                                    "QGIS once, the next 'Show in QGIS' opens it again")


if qgis_listener.QUEUE and os.path.isdir(qgis_listener.QUEUE):
    qgis_listener.start(first=True)
    _watch()
    code_sync.register("qgis", extra=list(_FILES))
    _boot_timer = QTimer(iface.mainWindow())
    _boot_timer.timeout.connect(_check)
    _boot_timer.start(3000)
