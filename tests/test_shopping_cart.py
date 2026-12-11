import unittest
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

from productSystem import (
    CartItemNotFoundError, Catalog, InsufficientStockError, Product,
    ProductNotFoundError, ShoppingCart,
)


class ShoppingCartTests(unittest.TestCase):
    def setUp(self) -> None:
        self.catalog = Catalog()
        self.pen = Product("pen", "Pen", "Office", "0.10", 5)
        self.cup = Product("cup", "Cup", "Kitchen", "1.25", 4)
        self.catalog.register(self.pen)
        self.catalog.register(self.cup)
        self.cart = ShoppingCart(self.catalog)

    def test_empty_cart_has_decimal_zero_total(self) -> None:
        total = self.cart.total()

        self.assertIsInstance(total, Decimal)
        self.assertEqual(total, Decimal("0.00"))

    def test_repeated_adds_accumulate_and_total_multiple_lines(self) -> None:
        self.cart.add_product("pen", 2)
        self.cart.add_product("cup", 2)

        self.cart.add_product("pen", 1)

        self.assertEqual(self.cart.items, {"pen": 3, "cup": 2})
        self.assertEqual(self.cart.total(), Decimal("2.80"))
        self.assertEqual(self.pen.available_stock, 2)
        self.assertEqual(self.cup.available_stock, 2)

    def test_updates_reserve_or_release_only_the_difference(self) -> None:
        for desired, expected_stock in [(5, 0), (3, 2), (1, 4)]:
            with self.subTest(desired=desired), ShoppingCart(self.catalog) as cart:
                cart.add_product("pen", 3)

                cart.update_quantity("pen", desired)

                self.assertEqual(cart.items, {"pen": desired})
                self.assertEqual(self.pen.available_stock, expected_stock)

    def test_failed_add_and_update_preserve_both_carts(self) -> None:
        other_cart = ShoppingCart(self.catalog)
        other_cart.add_product("pen", 2)
        self.cart.add_product("pen", 2)
        for operation, quantity in [(self.cart.add_product, 2), (self.cart.update_quantity, 4)]:
            with self.subTest(operation=operation.__name__):
                with self.assertRaises(InsufficientStockError) as raised:
                    operation("pen", quantity)

                self.assertIn("requested 2", str(raised.exception))
                self.assertIn("available 1", str(raised.exception))
                self.assertEqual(self.cart.items, {"pen": 2})
                self.assertEqual(other_cart.items, {"pen": 2})
                self.assertEqual(self.pen.available_stock, 1)

    def test_removal_releases_only_the_selected_product(self) -> None:
        self.cart.add_product("pen", 3)
        self.cart.add_product("cup", 1)

        self.cart.remove_product("pen")

        self.assertEqual(self.cart.items, {"cup": 1})
        self.assertEqual(self.cart.total(), Decimal("1.25"))
        self.assertEqual(self.pen.available_stock, 5)
        self.assertEqual(self.cup.available_stock, 3)

    def test_clearing_twice_preserves_another_carts_reservation(self) -> None:
        other_cart = ShoppingCart(self.catalog)
        other_cart.add_product("pen", 1)
        self.cart.add_product("pen", 2)
        self.cart.add_product("cup", 3)

        self.cart.clear()
        self.cart.clear()

        self.assertEqual(self.cart.items, {})
        self.assertEqual(other_cart.items, {"pen": 1})
        self.assertEqual(self.pen.available_stock, 4)
        self.assertEqual(self.cup.available_stock, 4)

    def test_session_exit_releases_stock(self) -> None:
        with self.cart:
            self.cart.add_product("pen", 5)

        self.assertEqual(self.pen.available_stock, 5)
        self.assertEqual(self.cart.items, {})

    def test_session_error_propagates_after_stock_is_released(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "interrupted"):
            with self.cart:
                self.cart.add_product("pen", 5)
                raise RuntimeError("interrupted")

        self.assertEqual(self.pen.available_stock, 5)
        self.assertEqual(self.cart.items, {})

    def test_cart_snapshot_cannot_modify_reservations(self) -> None:
        self.cart.add_product("pen", 2)
        snapshot = self.cart.items

        snapshot.clear()

        self.assertEqual(self.cart.items, {"pen": 2})
        self.assertEqual(self.pen.available_stock, 3)

    def test_invalid_quantities_leave_cart_and_stock_unchanged(self) -> None:
        self.cart.add_product("pen", 2)

        for operation in (self.cart.add_product, self.cart.update_quantity):
            for quantity in (0, -1, True, 1.5, "2"):
                with self.subTest(operation=operation.__name__, quantity=quantity):
                    with self.assertRaisesRegex(ValueError, "whole number"):
                        operation("pen", quantity)
                    self.assertEqual(self.cart.items, {"pen": 2})
                    self.assertEqual(self.pen.available_stock, 3)

    def test_unknown_product_and_missing_cart_line_have_distinct_errors(self) -> None:
        cases = [
            (self.cart.add_product, ("missing", 1), ProductNotFoundError),
            (self.cart.update_quantity, ("missing", 1), ProductNotFoundError),
            (self.cart.remove_product, ("missing",), ProductNotFoundError),
            (self.cart.update_quantity, ("pen", 1), CartItemNotFoundError),
            (self.cart.remove_product, ("pen",), CartItemNotFoundError),
        ]
        for operation, arguments, expected_error in cases:
            with self.subTest(operation=operation.__name__, arguments=arguments):
                with self.assertRaisesRegex(expected_error, arguments[0]):
                    operation(*arguments)
                self.assertEqual(self.cart.items, {})
                self.assertEqual(self.pen.available_stock, 5)

    def test_competing_carts_cannot_reserve_more_than_available(self) -> None:
        carts = [ShoppingCart(self.catalog) for _ in range(12)]

        def try_reserve(cart: ShoppingCart) -> bool:
            try:
                cart.add_product("pen", 1)
            except InsufficientStockError:
                return False
            return True

        with ThreadPoolExecutor(max_workers=6) as executor:
            successes = list(executor.map(try_reserve, carts))

        self.assertEqual(sum(successes), 5)
        self.assertEqual(sum(cart.items.get("pen", 0) for cart in carts), 5)
        self.assertEqual(self.pen.available_stock, 0)
