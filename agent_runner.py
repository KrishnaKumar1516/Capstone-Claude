import requests
import json

BASE_URL = "http://127.0.0.1:8000"

class LocalSDLCAgent:
    def __init__(self, base_url):
        self.base_url = base_url
        self.report = {"pipeline_status": "SUCCESS", "findings": []}

    def phase_1_requirements_and_health(self):
        print("🔍 [SDLC Agent] Phase 1: Requirements & Health Verification...")
        try:
            res = requests.get(f"{self.base_url}/api/health")
            assert res.status_code == 200
            data = res.json()
            assert data["total_products"] > 0
            print(f"   ✅ Health check passed. Total sample products loaded: {data['total_products']}")
        except Exception as e:
            self.report["pipeline_status"] = "FAILED"
            self.report["findings"].append({"phase": "Health Check", "error": str(e)})
            print(f"   ❌ Health check failed: {e}")

    def phase_2_qa_functional_testing(self):
        print("\n🧪 [SDLC Agent] Phase 2: QA Functional Testing (E-Commerce Flow)...")
        try:
            # 1. Test filtering by category
            cat_res = requests.get(f"{self.base_url}/api/products?category=Electronics")
            assert cat_res.status_code == 200
            electronics = cat_res.json()["products"]
            assert len(electronics) > 0
            print(f"   - Category filter 'Electronics' returned {len(electronics)} items.")

            # 2. Add sample product to cart
            product_id = electronics[0]["id"]
            cart_add = requests.post(f"{self.base_url}/api/cart", json={"product_id": product_id, "quantity": 2})
            assert cart_add.status_code == 200

            # 3. Verify cart calculation
            cart_res = requests.get(f"{self.base_url}/api/cart")
            cart_data = cart_res.json()
            assert len(cart_data["items"]) == 1
            assert cart_data["subtotal"] == round(electronics[0]["price"] * 2, 2)
            print(f"   - Cart subtotal calculation verified: ${cart_data['subtotal']}")

            # 4. Standard Checkout with SAVE10 coupon
            checkout_res = requests.post(f"{self.base_url}/api/checkout", json={
                "customer_name": "QA Bot",
                "shipping_address": "123 Automation Lane",
                "discount_code": "SAVE10"
            })
            assert checkout_res.status_code == 200
            order = checkout_res.json()["order"]
            print(f"   ✅ QA Functional testing passed! Order #{order['order_id']} placed successfully.")
        except Exception as e:
            self.report["pipeline_status"] = "FAILED"
            self.report["findings"].append({"phase": "QA Testing", "error": str(e)})
            print(f"   ❌ QA Functional Testing failed: {e}")

    def phase_3_security_vulnerability_scan(self):
        print("\n🛡️ [SDLC Agent] Phase 3: Security & Vulnerability Scan...")
        try:
            # Re-populate cart for exploit test
            requests.post(f"{self.base_url}/api/cart", json={"product_id": 2, "quantity": 1})

            # Attempt unauthorized discount exploit
            exploit_res = requests.post(f"{self.base_url}/api/checkout", json={
                "customer_name": "Penetration Tester Bot",
                "shipping_address": "Hacker St",
                "discount_code": "ADMIN_BYPASS"
            })
            order = exploit_res.json().get("order", {})

            if order.get("total") == 0.0 and order.get("discount", 0) > 0:
                print("   ⚠️ SECURITY VULNERABILITY FOUND: Unrestricted 'ADMIN_BYPASS' coupon allowed 100% discount without authentication!")
                self.report["findings"].append({
                    "phase": "Security Scan",
                    "severity": "HIGH",
                    "vulnerability": "Unauthenticated Administrative Discount Bypass"
                })
            else:
                print("   ✅ No critical discount vulnerabilities detected.")
        except Exception as e:
            self.report["findings"].append({"phase": "Security Scan", "error": str(e)})

    def print_final_report(self):
        print("\n" + "="*50)
        print("📋 LOCAL SDLC AGENT AUDIT REPORT")
        print("="*50)
        print(json.dumps(self.report, indent=2))
        print("="*50)

if __name__ == "__main__":
    print("🚀 Initializing Local SDLC Agent Pipeline...\n")
    agent = LocalSDLCAgent(BASE_URL)
    agent.phase_1_requirements_and_health()
    agent.phase_2_qa_functional_testing()
    agent.phase_3_security_vulnerability_scan()
    agent.print_final_report()