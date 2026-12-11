"""Run the UI locally with synthetic fixture data only: python -m tests.test_server."""

from __future__ import annotations

import os
from http.server import HTTPServer

import app
from tests.fake_store import FakeStore


def main() -> None:
    os.environ["ECOMMERCE_ENV"] = "test"
    os.environ["ECOMMERCE_TEST_MODE"] = "1"
    fake_store = FakeStore()
    with fake_store.installed():
        server = HTTPServer(("127.0.0.1", 8001), app.SDLCServerHandler)
        print("Test-only store running at http://127.0.0.1:8001")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()


if __name__ == "__main__":
    main()
