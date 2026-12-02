"""For the tests: the office server (main.py) in either of the ways it runs.

Office: on the office network, the login covers the visualizer only. Online:
STATIC_TRACE_LOGIN=everything, the login covers everything and each company sees
only its own. Each request sets its own client's mode, so one test can use both.
(conftest.py puts the setting back after every test.)
"""

from __future__ import annotations

import os

from fastapi.testclient import TestClient


class _Mode(TestClient):
    mode = ""

    def __init__(self, **kwargs):
        try:
            from backend import main
        except ImportError:  # run from inside backend/
            import main
        super().__init__(main.app, **kwargs)

    def request(self, *args, **kwargs):
        os.environ["STATIC_TRACE_LOGIN"] = self.mode
        return super().request(*args, **kwargs)


class Online(_Mode):
    """The whole system online, as deploy/start_from_pc.ps1 and the rented server run it."""
    mode = "everything"


class Office(_Mode):
    """On the office network."""
    mode = ""
