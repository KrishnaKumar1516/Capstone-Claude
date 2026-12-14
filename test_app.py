from __future__ import annotations

import json
import os
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import patch

import app
from fake_store import FakeStore


class StoreApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.environment = patch.dict(
            os.environ,
            {"ECOMMERCE_ENV": "test", "ECOMMERCE_TEST_MODE": "1"},
        )
        self.environment.start()
        self.fake_store = FakeStore()
        self.fake_context = self.fake_store.installed()
        self.fake_context.__enter__()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), app.SDLCServerHandler)
        self.server_thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.server_thread.start()
        self.base_url = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.server_thread.join(timeout=2)
        self.fake_context.__exit__(None, None, None)
        self.environment.stop()

    def request_json(self, path: str, method: str = "GET", body: dict | None = None):
        data = json.dumps(body).encode("utf-8") if body is not None else None
        request = Request(
            self.base_url + path,
            data=data,
            method=method,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urlopen(request, timeout=3) as response:
                return response.status, json.loads(response.read())
        except HTTPError as error:
            with error:
                return error.code, json.loads(error.read())

    def request_raw(self, path: str, body: bytes):
        request = Request(
            self.base_url + path,
            data=body,
            method="POST",
            headers={"Content-Type": "application/json"},
        )
        try:
            with urlopen(request, timeout=3) as response:
                return response.status, json.loads(response.read())
        except HTTPError as error:
            with error:
                return error.code, json.loads(error.read())

    def test_catalog_lists_fixture_categories_and_product_fields(self) -> None:
        status, response = self.request_json("/api/products")

        self.assertEqual(status, 200)
        self.assertEqual(response["count"], 10)
        self.assertEqual(
            {product["category"] for product in response["products"]},
            {"Electronics", "Furniture", "Accessories", "Books"},
        )
        self.assertTrue(
            all(
                {"id", "name", "price", "stock", "category", "rating"} <= product.keys()
                for product in response["products"]
            )
        )

    def test_category_filter_returns_only_matching_products(self) -> None:
        status, response = self.request_json("/api/products?category=books")

        self.assertEqual(status, 200)
        self.assertGreater(response["count"], 0)
        self.assertTrue(all(item["category"] == "Books" for item in response["products"]))

    def test_successful_add_returns_confirmed_cart_state(self) -> None:
        add_status, add_response = self.request_json(
            "/api/cart",
            method="POST",
            body={"product_id": 101, "quantity": 2},
        )
        cart_status, cart = self.request_json("/api/cart")

        self.assertEqual(add_status, 200)
        self.assertEqual(add_response["cart_items_count"], 1)
        self.assertEqual(cart_status, 200)
        self.assertEqual(cart["items"][0]["product_id"], 101)
        self.assertEqual(cart["items"][0]["quantity"], 2)
        self.assertEqual(cart["subtotal"], 399.98)

    def test_out_of_stock_add_is_rejected_without_changing_cart(self) -> None:
        add_status, add_response = self.request_json(
            "/api/cart",
            method="POST",
            body={"product_id": 110, "quantity": 1},
        )
        cart_status, cart = self.request_json("/api/cart")

        self.assertEqual(add_status, 400)
        self.assertEqual(add_response["detail"], "Insufficient stock")
        self.assertEqual(add_response["code"], "OUT_OF_STOCK")
        self.assertEqual(cart_status, 200)
        self.assertEqual(cart["items"], [])
        self.assertEqual(cart["subtotal"], 0.0)

    def test_existing_cart_item_is_preserved_when_new_quantity_is_out_of_stock(self) -> None:
        product = next(item for item in app.products_db if item["id"] == 101)
        app.cart_db.append({"product_id": 101, "quantity": 2})
        product["stock"] = 0

        status, response = self.request_json(
            "/api/cart",
            method="POST",
            body={"product_id": 101, "quantity": 1},
        )
        cart_status, cart = self.request_json("/api/cart")

        self.assertEqual(status, 400)
        self.assertEqual(response["code"], "OUT_OF_STOCK")
        self.assertEqual(cart_status, 200)
        self.assertEqual(cart["items"][0]["quantity"], 2)

    def test_invalid_quantity_is_rejected(self) -> None:
        status, response = self.request_json(
            "/api/cart",
            method="POST",
            body={"product_id": 101, "quantity": 0},
        )

        self.assertEqual(status, 400)
        self.assertEqual(response["code"], "INVALID_QUANTITY")

    def test_malformed_json_is_rejected(self) -> None:
        status, response = self.request_raw("/api/cart", b"{invalid")

        self.assertEqual(status, 400)
        self.assertEqual(response["code"], "INVALID_REQUEST")

    def test_idempotency_key_reuses_successful_add(self) -> None:
        body = {
            "product_id": 101,
            "quantity": 2,
            "idempotency_key": "add-101-2",
        }
        first_status, first_response = self.request_json(
            "/api/cart", method="POST", body=body
        )
        second_status, second_response = self.request_json(
            "/api/cart", method="POST", body=body
        )
        cart_status, cart = self.request_json("/api/cart")

        self.assertEqual(first_status, 200)
        self.assertEqual(second_status, 200)
        self.assertEqual(second_response, first_response)
        self.assertEqual(cart_status, 200)
        self.assertEqual(cart["items"][0]["quantity"], 2)

    def test_idempotency_key_conflict_does_not_change_cart(self) -> None:
        first_status, _ = self.request_json(
            "/api/cart",
            method="POST",
            body={
                "product_id": 101,
                "quantity": 2,
                "idempotency_key": "add-101",
            },
        )
        conflict_status, conflict_response = self.request_json(
            "/api/cart",
            method="POST",
            body={
                "product_id": 101,
                "quantity": 3,
                "idempotency_key": "add-101",
            },
        )
        cart_status, cart = self.request_json("/api/cart")

        self.assertEqual(first_status, 200)
        self.assertEqual(conflict_status, 409)
        self.assertEqual(conflict_response["code"], "IDEMPOTENCY_CONFLICT")
        self.assertEqual(cart_status, 200)
        self.assertEqual(cart["items"][0]["quantity"], 2)

    def test_unknown_product_failure_does_not_change_cart(self) -> None:
        status, response = self.request_json(
            "/api/cart",
            method="POST",
            body={"product_id": 999, "quantity": 1},
        )
        cart_status, cart = self.request_json("/api/cart")

        self.assertEqual(status, 404)
        self.assertEqual(response["detail"], "Product not found")
        self.assertEqual(cart_status, 200)
        self.assertEqual(cart["items"], [])

    def test_fake_store_resets_between_test_contexts(self) -> None:
        app.cart_db.append({"product_id": 101, "quantity": 1})
        self.assertEqual(len(app.cart_db), 1)

        self.fake_store.reset()

        self.assertEqual(app.cart_db, [])
        self.assertEqual(app.orders_db, [])

    def test_fake_store_refuses_non_test_environment(self) -> None:
        with patch.dict(os.environ, {"ECOMMERCE_ENV": "production", "ECOMMERCE_TEST_MODE": "1"}):
            with self.assertRaisesRegex(RuntimeError, "only in explicit test mode"):
                with FakeStore().installed():
                    self.fail("Fake store must not install outside test environment")

    def test_frontend_exposes_accessible_status_and_out_of_stock_state(self) -> None:
        self.assertIn('role="status" aria-live="polite" aria-atomic="true"', app.HTML_FRONTEND)
        self.assertIn('disabled aria-label="${name} is out of stock"', app.HTML_FRONTEND)
        self.assertIn("if (!addRes.ok)", app.HTML_FRONTEND)
        self.assertIn("OUT_OF_STOCK", app.HTML_FRONTEND)
        self.assertIn("await loadCatalog()", app.HTML_FRONTEND)
        self.assertIn("Displaying the last confirmed cart.", app.HTML_FRONTEND)

    def test_frontend_exposes_selected_quantity_pending_and_inline_error(self) -> None:
        self.assertIn('type="number" min="1" max="${p.stock}" step="1"', app.HTML_FRONTEND)
        self.assertIn("quantityInput.disabled = true", app.HTML_FRONTEND)
        self.assertIn("button.disabled = true", app.HTML_FRONTEND)
        self.assertIn("idempotency_key: createIdempotencyKey()", app.HTML_FRONTEND)
        self.assertIn('id="add-error-${p.id}"', app.HTML_FRONTEND)
        self.assertIn("errorElement.textContent", app.HTML_FRONTEND)


if __name__ == "__main__":
    unittest.main()
