"""The ten model tools. Customer identity comes from the transport, never the model."""
from urllib.parse import quote

import requests


class StoreTools:
    def __init__(self, base_url: str, customer_name: str):
        self.base_url = base_url.rstrip("/")
        self.customer_name = customer_name
        self.cart_path = "/cart/" + quote(customer_name, safe="")

    def _call(self, method: str, path: str, **kwargs) -> dict:
        try:
            response = requests.request(method, self.base_url + path, timeout=(3, 8), **kwargs)
        except requests.RequestException:
            return {"ok": False, "error": "Store unavailable or request outcome unknown. Check state before retrying."}
        try:
            data = response.json()
        except ValueError:
            return {"ok": False, "error": "Store returned an invalid response."}
        if not response.ok:
            detail = data.get("detail", "") if isinstance(data, dict) else ""
            return {"ok": False, "status_code": response.status_code, "error": detail}
        return {"ok": True, "data": data}

    def list_categories(self) -> dict:
        """List the store's current categories."""
        return self._call("GET", "/categories")

    def search_products(self, keyword: str = "", category_id: int = 0,
                        in_stock_only: bool = False) -> dict:
        """Search by English product name, optionally filter by category ID and availability. Zero means all categories."""
        params = {"in_stock_only": in_stock_only}
        if keyword.strip():
            params["search"] = keyword.strip()
        if category_id > 0:
            params["category_id"] = category_id
        return self._call("GET", "/products", params=params)

    def get_product_details(self, product_id: int) -> dict:
        """Read current price, description and stock for a known product ID."""
        return self._call("GET", f"/products/{product_id}")

    def get_customer_cart(self) -> dict:
        """Read the current sender's cart; use its item IDs for removal."""
        return self._call("GET", self.cart_path)

    def add_item_to_cart(self, product_id: int, quantity: int = 1) -> dict:
        """Add an explicitly requested positive quantity of an identified product to the sender's cart."""
        return self._call("POST", "/cart/items", json={
            "customer_name": self.customer_name, "product_id": product_id, "quantity": quantity})

    def remove_cart_item(self, item_id: int) -> dict:
        """Remove one explicitly requested cart line by its cart item ID, not product ID."""
        return self._call("DELETE", f"/cart/items/{item_id}", params={"customer_name": self.customer_name})

    def clear_customer_cart(self) -> dict:
        """Empty the current sender's entire cart, only when explicitly requested."""
        return self._call("DELETE", self.cart_path)

    def checkout_cart(self, shipping_address: str) -> dict:
        """Place an explicitly requested test order for the sender using their supplied shipping address."""
        address = shipping_address.strip()
        if not address or len(address) > 400:
            return {"ok": False, "error": "A valid shipping address is required."}
        return self._call("POST", "/orders/checkout", json={
            "customer_name": self.customer_name, "shipping_address": address})

    def track_order(self, order_id: int) -> dict:
        """Read the current sender's order status by order ID."""
        return self._call("GET", f"/orders/{order_id}", params={"customer_name": self.customer_name})

    def cancel_order(self, order_id: int) -> dict:
        """Cancel the current sender's active order by ID only after an explicit request."""
        return self._call("PUT", f"/orders/{order_id}/cancel", params={"customer_name": self.customer_name})

    def catalog(self) -> dict:
        """Expose only the required ten callables."""
        names = ("list_categories", "search_products", "get_product_details", "get_customer_cart",
                 "add_item_to_cart", "remove_cart_item", "clear_customer_cart", "checkout_cart",
                 "track_order", "cancel_order")
        return {name: getattr(self, name) for name in names}
