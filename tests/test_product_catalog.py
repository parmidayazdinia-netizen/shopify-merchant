import unittest
from decimal import Decimal

from productSystem import Catalog, InsufficientStockError, Product, ProductNotFoundError


class ProductTests(unittest.TestCase):
    def test_reserve_and_release_at_stock_boundaries(self) -> None:
        product = Product("pen", "Pen", "Office", "0.10", 3)

        product.reserve(3)
        stock_after_reserving = product.available_stock
        product.release(3)

        self.assertEqual(stock_after_reserving, 0)
        self.assertEqual(product.available_stock, 3)
        self.assertIsInstance(product.price, Decimal)
        self.assertEqual(product.price, Decimal("0.10"))

    def test_reserving_from_zero_stock_reports_requested_and_available(self) -> None:
        product = Product("pen", "Pen", "Office", "0.10", 0)

        with self.assertRaises(InsufficientStockError) as raised:
            product.reserve(1)

        self.assertIn("requested 1", str(raised.exception))
        self.assertIn("available 0", str(raised.exception))
        self.assertEqual(product.available_stock, 0)

    def test_over_release_preserves_existing_reservation(self) -> None:
        product = Product("pen", "Pen", "Office", "0.10", 5)
        product.reserve(2)

        with self.assertRaises(ValueError) as raised:
            product.release(3)

        self.assertIn("Cannot release 3", str(raised.exception))
        self.assertIn("only 2 reserved", str(raised.exception))
        self.assertEqual(product.available_stock, 3)

    def test_invalid_reservation_and_release_quantities_preserve_stock(self) -> None:
        product = Product("pen", "Pen", "Office", "0.10", 5)
        product.reserve(2)

        for operation in (product.reserve, product.release):
            for quantity in (0, -1, True, 1.5, "1"):
                with self.subTest(operation=operation.__name__, quantity=quantity):
                    with self.assertRaisesRegex(ValueError, "whole number"):
                        operation(quantity)
                    self.assertEqual(product.available_stock, 3)

    def test_invalid_product_fields_are_rejected(self) -> None:
        valid_fields = dict(product_id="pen", name="Pen", category="Office", price="1", stock_quantity=2)
        invalid_fields = [
            ("product_id", " ", ValueError), ("name", "", ValueError),
            ("category", None, ValueError), ("stock_quantity", -1, ValueError),
            ("stock_quantity", True, ValueError), ("stock_quantity", 1.5, ValueError),
            ("price", "free", ValueError), ("price", "-0.01", ValueError),
            ("price", "NaN", ValueError), ("price", "Infinity", ValueError),
            ("price", 0.1, TypeError), ("price", True, TypeError),
        ]

        for field, value, expected_error in invalid_fields:
            with self.subTest(field=field, value=value):
                fields = {**valid_fields, field: value}
                with self.assertRaises(expected_error):
                    Product(**fields)


class CatalogTests(unittest.TestCase):
    def setUp(self) -> None:
        self.catalog = Catalog()
        self.pen = Product("pen", "Pen", "Office", "1.50", 4)
        self.book = Product("book", "Notebook", "Office", "2.00", 4)
        self.cup = Product("cup", "Cup", "Kitchen", "1.50", 4)
        for product in (self.pen, self.book, self.cup):
            self.catalog.register(product)

    def test_browse_applies_optional_filters_and_includes_price_boundary(self) -> None:
        cases = [
            (None, None, [self.pen, self.book, self.cup]),
            ("OFFICE", None, [self.pen, self.book]),
            (None, "1.50", [self.pen, self.cup]),
            ("office", Decimal("1.50"), [self.pen]),
            ("Kitchen", 0, []),
        ]
        for category, max_price, expected in cases:
            with self.subTest(category=category, max_price=max_price):
                matches = self.catalog.browse(category, max_price)

                self.assertEqual(matches, expected)

    def test_zero_price_filter_includes_free_product(self) -> None:
        sample = Product("sample", "Sample", "Office", 0, 0)
        self.catalog.register(sample)

        matches = self.catalog.browse(max_price=0)

        self.assertEqual(matches, [sample])

    def test_duplicate_id_preserves_original_lookup(self) -> None:
        replacement = Product("pen", "Second Pen", "Office", "0.50", 2)

        with self.assertRaisesRegex(ValueError, "pen"):
            self.catalog.register(replacement)

        self.assertIs(self.catalog.lookup("pen"), self.pen)

    def test_unknown_product_lookup_reports_its_id(self) -> None:
        unknown_id = "missing"

        with self.assertRaises(ProductNotFoundError) as raised:
            self.catalog.lookup(unknown_id)

        self.assertIn(unknown_id, str(raised.exception))

    def test_invalid_catalog_inputs_are_rejected(self) -> None:
        with self.assertRaisesRegex(TypeError, "Product"):
            self.catalog.register("pen")
        with self.assertRaisesRegex(ValueError, "Product ID"):
            self.catalog.lookup(" ")
        with self.assertRaisesRegex(ValueError, "Category"):
            self.catalog.browse(category=" ")
        with self.assertRaisesRegex(ValueError, "Maximum price"):
            self.catalog.browse(max_price="-1")
