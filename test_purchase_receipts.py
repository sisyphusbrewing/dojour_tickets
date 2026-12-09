"""Checks for purchase_receipts.py: what it keeps from an order email."""

import datetime as dt
import unittest

import purchase_receipts as pr

NOW = dt.datetime.now(dt.timezone.utc)

EMAIL = """Your Orders https://www.amazon.com/gp/css/order-history?ref_=x   Your Account https://www.amazon.com/your-account
Samuel, thanks for your order!

Order #
112-1234567-7654321
https://www.amazon.com/gp/your-account/order-details?orderID=112-1234567-7654321

Bar towels, 24 pack
Quantity: 2
19.99 USD

Grand Total:
43.07 USD
"""


class Row(unittest.TestCase):
    def row(self, text=EMAIL, subject='Ordered: "Bar towels..."'):
        return pr.receipt_row("amazon", 77, {"subject": subject, "text": text, "date": NOW})

    def test_it_keeps_the_order_number_the_total_and_the_day(self):
        r = self.row()
        self.assertEqual(r["key"], "amazon:77")
        self.assertEqual(r["order_ids"], "112-1234567-7654321")
        self.assertEqual(r["total"], 43.07)
        self.assertEqual(r["sent_at"], NOW.isoformat())

    def test_the_words_are_kept_and_the_links_are_not(self):
        body = self.row()["body"]
        self.assertIn("Bar towels, 24 pack", body)
        self.assertNotIn("http", body)

    def test_an_email_with_no_total_still_saves(self):
        r = self.row("Your package was delivered.")
        self.assertIsNone(r["total"])
        self.assertIsNone(r["order_ids"])

    def test_a_long_email_is_cut(self):
        self.assertLessEqual(len(self.row("word " * 5000)["body"]), pr.BODY_MAX)

    def test_a_dollar_sign_total_is_read_too(self):
        self.assertEqual(self.row("Item Subtotal: $39.98\nGrand Total: $43.07")["total"], 43.07)

    def test_an_item_price_is_not_taken_for_the_total(self):
        self.assertIsNone(self.row("Bar towels\nQuantity: 2\n19.99 USD")["total"])

    def test_thousands_are_read_as_one_number(self):
        self.assertEqual(self.row("Order Total: $1,204.50")["total"], 1204.50)


if __name__ == "__main__":
    unittest.main()
