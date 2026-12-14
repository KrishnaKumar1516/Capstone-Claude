"""Test-only adapter for installing isolated synthetic store data."""

from __future__ import annotations

import copy
import json
import os
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

import app


FIXTURE_PATH = Path(__file__).parent / "dummy-data.json"


class FakeStore:
    def __init__(self) -> None:
        fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        if fixture.get("testOnly") is not True:
            raise RuntimeError("The fake store requires a test-only fixture")
        self.products = fixture["products"]

    def reset(self) -> None:
        app.cart_db = []
        app.orders_db = []
        app.idempotency_db = {}

    @contextmanager
    def installed(self) -> Iterator[None]:
        if os.environ.get("ECOMMERCE_ENV") != "test" or os.environ.get(
            "ECOMMERCE_TEST_MODE"
        ) != "1":
            raise RuntimeError("Fake store is available only in explicit test mode")

        original_products = app.products_db
        original_cart = app.cart_db
        original_orders = app.orders_db
        original_idempotency = app.idempotency_db
        app.products_db = copy.deepcopy(self.products)
        self.reset()
        try:
            yield
        finally:
            app.products_db = original_products
            app.cart_db = original_cart
            app.orders_db = original_orders
            app.idempotency_db = original_idempotency
