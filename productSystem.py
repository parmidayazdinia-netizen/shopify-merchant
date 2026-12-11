"""Browse a product catalog and manage session-scoped carts with reserved stock.

Run this module for an interactive example, or use ShoppingCart(catalog) as a
context manager to release its reservations when the session ends.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from threading import Lock
from types import TracebackType


class ProductNotFoundError(KeyError):
    """The catalog has no product with the requested ID."""


class CartItemNotFoundError(KeyError):
    """The product exists but has no reservation in this cart."""


class InsufficientStockError(ValueError):
    """The requested reservation exceeds the product's available stock."""


def _nonempty_text(value: str, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a nonempty string.")
    return value.strip()


def _whole_number(value: int, field: str, minimum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
        raise ValueError(f"{field} must be a whole number of at least {minimum}.")
    return value


def _money(value: Decimal | str | int, field: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (Decimal, str, int)):
        raise TypeError(f"{field} must be a Decimal, decimal string, or integer.")
    try:
        amount = Decimal(value)
    except InvalidOperation as error:
        raise ValueError(f"{field} must be a decimal amount.") from error
    if not amount.is_finite() or amount < 0:
        raise ValueError(f"{field} must be finite and nonnegative.")
    return amount


class Product:
    """A catalog entry that owns its stock and validates each reservation."""

    def __init__(
        self, product_id: str, name: str, category: str,
        price: Decimal | str | int, stock_quantity: int,
    ) -> None:
        self._product_id = _nonempty_text(product_id, "Product ID")
        self._name = _nonempty_text(name, "Name")
        self._category = _nonempty_text(category, "Category")
        self._price = _money(price, "Price")
        self._stock_quantity = _whole_number(stock_quantity, "Stock quantity", 0)
        self._reserved = 0
        self._lock = Lock()

    @property
    def product_id(self) -> str:
        return self._product_id

    @property
    def name(self) -> str:
        return self._name

    @property
    def category(self) -> str:
        return self._category

    @property
    def price(self) -> Decimal:
        return self._price

    @property
    def available_stock(self) -> int:
        with self._lock:
            return self._stock_quantity - self._reserved

    def reserve(self, quantity: int) -> None:
        _whole_number(quantity, "Reservation quantity", 1)
        # Check and reserve under the same lock when carts share a product.
        with self._lock:
            available = self._stock_quantity - self._reserved
            if quantity > available:
                raise InsufficientStockError(
                    f"{self.name} ({self.product_id}): requested {quantity}, "
                    f"available {available}."
                )
            self._reserved += quantity

    def release(self, quantity: int) -> None:
        _whole_number(quantity, "Release quantity", 1)
        with self._lock:
            if quantity > self._reserved:
                raise ValueError(
                    f"Cannot release {quantity} units of {self.product_id}: "
                    f"only {self._reserved} reserved."
                )
            self._reserved -= quantity


class Catalog:
    """Register unique products and browse them in registration order."""

    def __init__(self) -> None:
        self._products: dict[str, Product] = {}
        self._lock = Lock()

    def register(self, product: Product) -> None:
        if not isinstance(product, Product):
            raise TypeError("Only Product instances can be registered.")
        with self._lock:
            if product.product_id in self._products:
                raise ValueError(f"Product ID '{product.product_id}' is already registered.")
            self._products[product.product_id] = product

    def lookup(self, product_id: str) -> Product:
        product_id = _nonempty_text(product_id, "Product ID")
        with self._lock:
            try:
                return self._products[product_id]
            except KeyError:
                raise ProductNotFoundError(f"Unknown product ID '{product_id}'.") from None

    def browse(
        self, category: str | None = None, max_price: Decimal | str | int | None = None,
    ) -> list[Product]:
        """Match categories case-insensitively and include the maximum price."""
        category_filter = None if category is None else _nonempty_text(category, "Category").casefold()
        price_limit = None if max_price is None else _money(max_price, "Maximum price")
        with self._lock:
            return [
                product for product in self._products.values()
                if (category_filter is None or product.category.casefold() == category_filter)
                and (price_limit is None or product.price <= price_limit)
            ]


class ShoppingCart:
    """Track quantities reserved by a single customer session."""

    def __init__(self, catalog: Catalog) -> None:
        if not isinstance(catalog, Catalog):
            raise TypeError("ShoppingCart requires a Catalog.")
        self._catalog = catalog
        self._items: dict[str, int] = {}
        self._lock = Lock()

    def __enter__(self) -> ShoppingCart:
        return self

    def __exit__(
        self, exc_type: type[BaseException] | None, exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.clear()

    @property
    def items(self) -> dict[str, int]:
        """Return a snapshot so edits cannot bypass reservation checks."""
        with self._lock:
            return self._items.copy()

    def add_product(self, product_id: str, quantity: int) -> None:
        _whole_number(quantity, "Quantity to add", 1)
        product = self._catalog.lookup(product_id)
        with self._lock:
            product.reserve(quantity)
            self._items[product.product_id] = self._items.get(product.product_id, 0) + quantity

    def _reserved_quantity(self, product_id: str) -> int:
        try:
            return self._items[product_id]
        except KeyError:
            raise CartItemNotFoundError(f"Product '{product_id}' is not in this cart.") from None

    def remove_product(self, product_id: str) -> None:
        product = self._catalog.lookup(product_id)
        with self._lock:
            product.release(self._reserved_quantity(product.product_id))
            del self._items[product.product_id]

    def update_quantity(self, product_id: str, quantity: int) -> None:
        _whole_number(quantity, "New quantity", 1)
        product = self._catalog.lookup(product_id)
        with self._lock:
            # Reserve only the increase. A failed reservation preserves the old line.
            difference = quantity - self._reserved_quantity(product.product_id)
            if difference > 0:
                product.reserve(difference)
            elif difference < 0:
                product.release(-difference)
            self._items[product.product_id] = quantity

    def total(self) -> Decimal:
        with self._lock:
            return sum(
                (self._catalog.lookup(product_id).price * quantity
                 for product_id, quantity in self._items.items()),
                Decimal("0.00"),
            )

    def clear(self) -> None:
        with self._lock:
            for product_id, quantity in self._items.items():
                self._catalog.lookup(product_id).release(quantity)
            self._items.clear()


def main() -> None:
    """Run one shopping session with a small example catalog."""
    catalog = Catalog()
    catalog.register(Product("P1", "Notebook", "Stationery", "4.50", 10))
    catalog.register(Product("P2", "Pen", "Stationery", "1.25", 8))
    catalog.register(Product("P3", "Mug", "Kitchen", "9.95", 3))

    print("Commands: browse, add, update, remove, cart, clear, quit")
    with ShoppingCart(catalog) as cart:
        while True:
            try:
                command = input("> ").strip().lower()
                if command == "quit":
                    return
                if command == "browse":
                    category = input("Category (blank for all): ").strip() or None
                    maximum = input("Maximum price (blank for any): ").strip() or None
                    products = catalog.browse(category, maximum)
                    if not products:
                        print("No matching products.")
                    for product in products:
                        print(f"{product.product_id}  {product.name}  {product.category}  "
                              f"{product.price}  ({product.available_stock} available)")
                elif command in {"add", "update"}:
                    product_id = input("Product ID: ")
                    quantity_text = input("Quantity to add: " if command == "add" else "New quantity: ")
                    try:
                        quantity = int(quantity_text)
                    except ValueError:
                        raise ValueError("Quantity must be a positive whole number.") from None
                    if command == "add":
                        cart.add_product(product_id, quantity)
                    else:
                        cart.update_quantity(product_id, quantity)
                elif command == "remove":
                    cart.remove_product(input("Product ID: "))
                elif command == "cart":
                    for product_id, quantity in cart.items.items():
                        product = catalog.lookup(product_id)
                        print(f"{product_id}  {product.name}  {quantity} x {product.price}")
                    print(f"Total: {cart.total()}")
                elif command == "clear":
                    cart.clear()
                else:
                    print("Unknown command. Use browse, add, update, remove, cart, clear, or quit.")
            except (KeyError, ValueError) as error:
                print(error.args[0])
            except (EOFError, KeyboardInterrupt):
                print()
                return


if __name__ == "__main__":
    main()
