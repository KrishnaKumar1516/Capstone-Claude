from http.server import HTTPServer, BaseHTTPRequestHandler
import json
import urllib.parse
import threading

# --- Rich Sample Products Database ---
products_db = [
    {"id": 1, "name": "Wireless Noise-Canceling Headphones", "price": 199.99, "stock": 25, "category": "Electronics", "rating": 4.5},
    {"id": 2, "name": "Mechanical RGB Gaming Keyboard", "price": 89.99, "stock": 40, "category": "Electronics", "rating": 4.7},
    {"id": 3, "name": "Ultra-Wide 34-inch Curved Monitor", "price": 499.99, "stock": 10, "category": "Electronics", "rating": 4.8},
    {"id": 4, "name": "Ergonomic Mesh Office Chair", "price": 249.99, "stock": 15, "category": "Furniture", "rating": 4.3},
    {"id": 5, "name": "Standing Desk (Electric Adjustable)", "price": 379.00, "stock": 8, "category": "Furniture", "rating": 4.6},
    {"id": 6, "name": "Stainless Steel Insulated Water Bottle", "price": 24.50, "stock": 100, "category": "Accessories", "rating": 4.9},
    {"id": 7, "name": "Minimalist Leather Backpack", "price": 120.00, "stock": 30, "category": "Accessories", "rating": 4.4},
    {"id": 8, "name": "Bestselling Sci-Fi Novel Paperback", "price": 16.99, "stock": 75, "category": "Books", "rating": 4.8},
    {"id": 9, "name": "Python Programming Cookbook", "price": 45.00, "stock": 50, "category": "Books", "rating": 4.2},
]

cart_db = []
orders_db = []
idempotency_db = {}
cart_lock = threading.Lock()

class SDLCServerHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed_url = urllib.parse.urlparse(self.path)
        path = parsed_url.path
        query = urllib.parse.parse_qs(parsed_url.query)

        if path == "/":
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(HTML_FRONTEND.encode("utf-8"))

        elif path == "/api/health":
            self.send_json(200, {"status": "healthy", "service": "ecommerce-store", "total_products": len(products_db)})

        elif path == "/api/products":
            category = query.get("category", [None])[0]
            result = products_db
            if category:
                result = [p for p in result if p["category"].lower() == category.lower()]
            self.send_json(200, {"count": len(result), "products": result})

        elif path == "/api/cart":
            enriched_items = []
            subtotal = 0.0
            for item in cart_db:
                product = next(p for p in products_db if p["id"] == item["product_id"])
                item_total = product["price"] * item["quantity"]
                subtotal += item_total
                enriched_items.append({
                    "product_id": product["id"],
                    "name": product["name"],
                    "unit_price": product["price"],
                    "quantity": item["quantity"],
                    "total_price": round(item_total, 2)
                })
            self.send_json(200, {"items": enriched_items, "subtotal": round(subtotal, 2)})

        else:
            self.send_json(404, {"error": "Not Found"})

    def do_POST(self):
        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length)
        try:
            data = json.loads(body.decode('utf-8')) if body else {}
        except (json.JSONDecodeError, UnicodeDecodeError):
            self.send_json(400, {
                "detail": "Request body must contain valid JSON",
                "code": "INVALID_REQUEST"
            })
            return

        if self.path == "/api/cart":
            product_id = data.get("product_id")
            quantity = data.get("quantity", 1)
            idempotency_key = data.get("idempotency_key")
            if not isinstance(product_id, int) or isinstance(product_id, bool):
                self.send_json(400, {"detail": "Product ID must be an integer", "code": "INVALID_PRODUCT"})
                return
            if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity < 1:
                self.send_json(400, {"detail": "Quantity must be a positive integer", "code": "INVALID_QUANTITY"})
                return
            if idempotency_key is not None and (
                not isinstance(idempotency_key, str) or not idempotency_key.strip()
            ):
                self.send_json(400, {"detail": "Idempotency key must be a non-empty string", "code": "INVALID_IDEMPOTENCY_KEY"})
                return

            with cart_lock:
                if idempotency_key:
                    completed = idempotency_db.get(idempotency_key)
                    if completed:
                        if (
                            completed["product_id"] != product_id
                            or completed["quantity"] != quantity
                        ):
                            self.send_json(409, {
                                "detail": "Idempotency key was already used for a different request",
                                "code": "IDEMPOTENCY_CONFLICT"
                            })
                            return
                        self.send_json(200, completed["response"])
                        return

                product = next((p for p in products_db if p["id"] == product_id), None)
                if not product:
                    self.send_json(404, {"detail": "Product not found", "code": "PRODUCT_NOT_FOUND"})
                    return
                if product["stock"] == 0:
                    self.send_json(400, {"detail": "Insufficient stock", "code": "OUT_OF_STOCK"})
                    return
                if product["stock"] < quantity:
                    self.send_json(400, {"detail": "Insufficient stock", "code": "INSUFFICIENT_STOCK"})
                    return

                existing = next((c for c in cart_db if c["product_id"] == product_id), None)
                if existing:
                    existing["quantity"] += quantity
                else:
                    cart_db.append({"product_id": product_id, "quantity": quantity})
                response = {"message": "Item added successfully", "cart_items_count": len(cart_db)}
                if idempotency_key:
                    idempotency_db[idempotency_key] = {
                        "product_id": product_id,
                        "quantity": quantity,
                        "response": response
                    }
                self.send_json(200, response)

        elif self.path == "/api/checkout":
            with cart_lock:
                if not cart_db:
                    self.send_json(400, {"detail": "Cart is empty"})
                    return

                subtotal = sum(
                    next(p["price"] for p in products_db if p["id"] == item["product_id"]) * item["quantity"]
                    for item in cart_db
                )

                discount_code = data.get("discount_code")
                discount = 0.0
                if discount_code == "ADMIN_BYPASS":
                    discount = subtotal  # Intentional vulnerability for SDLC security agents
                elif discount_code == "SAVE10":
                    discount = subtotal * 0.10

                total = max(0.0, subtotal - discount)
                order = {
                    "order_id": len(orders_db) + 1,
                    "customer_name": data.get("customer_name", "Guest"),
                    "shipping_address": data.get("shipping_address", "Unknown"),
                    "items": list(cart_db),
                    "subtotal": round(subtotal, 2),
                    "discount": round(discount, 2),
                    "total": round(total, 2),
                    "status": "Processing"
                }

                for item in cart_db:
                    prod = next(p for p in products_db if p["id"] == item["product_id"])
                    prod["stock"] -= item["quantity"]

                orders_db.append(order)
                cart_db.clear()
                self.send_json(200, {"message": "Order placed successfully!", "order": order})
        else:
            self.send_json(404, {"error": "Not Found"})

    def send_json(self, status_code, data):
        response_bytes = json.dumps(data).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(response_bytes)

HTML_FRONTEND = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Local E-Commerce SDLC Store</title>
    <style>
        body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; margin: 0; padding: 30px; background: #eef2f7; color: #333; }
        .container { max-width: 1000px; margin: auto; background: white; padding: 30px; border-radius: 10px; box-shadow: 0 4px 15px rgba(0,0,0,0.08); }
        h1 { color: #1e293b; margin-top: 0; }
        .grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 20px; margin-top: 20px; }
        .card { border: 1px solid #e2e8f0; padding: 20px; border-radius: 8px; background: #f8fafc; display: flex; flex-direction: column; justify-content: space-between; }
        .badge { display: inline-block; background: #e0f2fe; color: #0369a1; padding: 3px 8px; border-radius: 4px; font-size: 0.8rem; margin-bottom: 10px; }
        button { background: #2563eb; color: white; border: none; padding: 8px 12px; border-radius: 5px; cursor: pointer; font-weight: 600; margin-top: 10px; }
        button:disabled { background: #64748b; cursor: not-allowed; }
        button:hover { background: #1d4ed8; }
        .quantity-control { display: flex; align-items: center; gap: 8px; margin-top: 10px; }
        .quantity-control input { width: 72px; padding: 6px; border: 1px solid #94a3b8; border-radius: 5px; }
        .inline-error { color: #b91c1c; min-height: 1.25em; margin: 8px 0 0; font-size: 0.9rem; }
        pre { background: #0f172a; color: #38bdf8; padding: 15px; border-radius: 6px; overflow-x: auto; font-size: 0.85rem; }
        .section-title { border-bottom: 2px solid #e2e8f0; padding-bottom: 8px; margin-top: 30px; color: #334155; }
    </style>
</head>
<body>
    <div class="container">
        <h1>🛍️ Local E-Commerce SDLC Store (Pure Python)</h1>
        <p>Pre-populated with sample products across Electronics, Furniture, Accessories, and Books.</p>
        
        <h3 class="section-title">Product Catalog</h3>
        <div id="catalog" class="grid">Loading sample products...</div>

        <h3 class="section-title">Live API Activity & Cart State</h3>
        <pre id="output" role="status" aria-live="polite" aria-atomic="true">Interact with products above to see live API responses...</pre>
    </div>

    <script>
        let lastConfirmedCart = null;

        function escapeHtml(value) {
            return String(value).replace(/[&<>"']/g, character => ({
                '&': '&amp;',
                '<': '&lt;',
                '>': '&gt;',
                '"': '&quot;',
                "'": '&#39;'
            })[character]);
        }

        function showActivity(status, message, cart = lastConfirmedCart) {
            document.getElementById('output').textContent = JSON.stringify({
                status,
                message,
                cart
            }, null, 2);
        }

        function createIdempotencyKey() {
            if (window.crypto && typeof window.crypto.randomUUID === 'function') {
                return window.crypto.randomUUID();
            }
            return `${Date.now()}-${Math.random().toString(16).slice(2)}`;
        }

        async function loadCatalog() {
            const catalog = document.getElementById('catalog');
            try {
                const res = await fetch('/api/products');
                if (!res.ok) throw new Error('The product catalog could not be loaded.');
                const data = await res.json();
                catalog.innerHTML = '';
                data.products.forEach(p => {
                    const available = p.stock > 0;
                    const name = escapeHtml(p.name);
                    catalog.innerHTML += `
                        <article class="card" aria-labelledby="product-${p.id}">
                            <div>
                                <span class="badge">${escapeHtml(p.category)}</span>
                                <h3 id="product-${p.id}">${name}</h3>
                                <p>⭐ ${p.rating} / 5.0 | Stock: ${p.stock}</p>
                            </div>
                            <div>
                                <p style="font-size: 1.2rem; font-weight: bold; color: #16a34a;">$${Number(p.price).toFixed(2)}</p>
                                ${available
                                    ? `<div class="quantity-control">
                                           <label for="quantity-${p.id}">Quantity</label>
                                           <input id="quantity-${p.id}" type="number" min="1" max="${p.stock}" step="1" value="1"
                                                  aria-label="Quantity for ${name}">
                                       </div>
                                       <button type="button" id="add-${p.id}" aria-label="Add ${name} to cart"
                                               onclick="addToCart(${p.id}, this)">Add to Cart</button>
                                       <p id="add-error-${p.id}" class="inline-error" role="alert" aria-live="polite"></p>`
                                    : `<button type="button" disabled aria-label="${name} is out of stock">Out of Stock</button>`}
                            </div>
                        </article>
                    `;
                });
            } catch (error) {
                catalog.textContent = 'The product catalog is temporarily unavailable.';
                showActivity('error', error instanceof Error ? error.message : 'The product catalog could not be loaded.');
            }
        }

        async function loadCart() {
            try {
                const res = await fetch('/api/cart');
                if (!res.ok) throw new Error('The cart could not be loaded.');
                lastConfirmedCart = await res.json();
                showActivity('ready', 'Cart loaded.');
            } catch (error) {
                showActivity('error', error instanceof Error ? error.message : 'The cart could not be loaded.', null);
            }
        }

        async function addToCart(productId, button) {
            const quantityInput = document.getElementById(`quantity-${productId}`);
            const errorElement = document.getElementById(`add-error-${productId}`);
            const quantity = Number(quantityInput.value);
            if (!Number.isInteger(quantity) || quantity < 1 || quantity > Number(quantityInput.max)) {
                errorElement.textContent = `Enter a whole quantity from 1 to ${quantityInput.max}.`;
                return;
            }

            button.disabled = true;
            quantityInput.disabled = true;
            button.textContent = 'Adding...';
            errorElement.textContent = '';
            let addAccepted = false;
            let unavailable = false;
            try {
                const addRes = await fetch('/api/cart', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({
                        product_id: productId,
                        quantity,
                        idempotency_key: createIdempotencyKey()
                    })
                });
                const addData = await addRes.json();
                if (!addRes.ok) {
                    unavailable = addData.code === 'OUT_OF_STOCK';
                    throw new Error(addData.detail || 'The item could not be added.');
                }
                addAccepted = true;

                const cartRes = await fetch('/api/cart');
                if (!cartRes.ok) throw new Error('The cart could not be refreshed.');
                lastConfirmedCart = await cartRes.json();
                showActivity('success', addData.message || 'Item added successfully.');
            } catch (error) {
                const message = error instanceof Error ? error.message : 'The cart operation failed.';
                if (unavailable) {
                    await loadCatalog();
                    showActivity('out_of_stock', 'Out of stock. The item was not added to the cart.');
                    return;
                }
                errorElement.textContent = addAccepted
                    ? 'The item may have been added, but the cart could not be refreshed.'
                    : message;
                showActivity(
                    addAccepted ? 'refresh_failed' : 'error',
                    addAccepted
                        ? 'The item may have been added, but the cart could not be refreshed. Displaying the last confirmed cart.'
                        : message
                );
            } finally {
                button.disabled = false;
                quantityInput.disabled = false;
                button.textContent = 'Add to Cart';
            }
        }

        loadCatalog();
        loadCart();
    </script>
</body>
</html>
"""

if __name__ == "__main__":
    server = HTTPServer(("127.0.0.1", 8000), SDLCServerHandler)
    print("🚀 Local E-Commerce Server running at http://127.0.0.1:8000")
    server.serve_forever()