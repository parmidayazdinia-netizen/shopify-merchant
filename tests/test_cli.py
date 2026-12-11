import unittest
from contextlib import redirect_stdout
from io import StringIO
from unittest.mock import patch

from productSystem import main


class ShoppingSessionTests(unittest.TestCase):
    def test_customer_can_recover_from_invalid_input_and_finish_session(self) -> None:
        commands = [
            "browse", "Stationery", "1.25",
            "add", "P2", "two",
            "add", "P2", "2",
            "update", "P2", "10",
            "cart", "remove", "P2", "cart", "quit",
        ]
        output = StringIO()

        with patch("builtins.input", side_effect=commands), redirect_stdout(output):
            main()

        transcript = output.getvalue()
        self.assertIn("Pen", transcript)
        self.assertNotIn("Notebook", transcript)
        self.assertIn("Quantity must be a positive whole number", transcript)
        self.assertIn("available 6", transcript)
        totals = [line for line in transcript.splitlines() if line.startswith("Total:")]
        self.assertEqual(totals, ["Total: 2.50", "Total: 0.00"])
