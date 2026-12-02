"""Sample file with NO known issues — a clean reference.

Used to show what a good score looks like and to verify the reviewer
does not raise false positives on tidy code.
"""

import os


def load_config(path):
    """Return the config file path if it exists, else the default."""
    if os.path.exists(path):
        return path
    return "config.default.json"


def line_total(price, quantity):
    """Price for one line, with a bulk discount for large quantities."""
    total = price * quantity
    if quantity >= 10:
        total *= 0.95
    return round(total, 2)


def order_total(items, tax_rate=0.18):
    """Total for an order: lines + tax, rounded to 2 decimals."""
    subtotal = sum(line_total(item["price"], item["quantity"]) for item in items)
    return round(subtotal * (1 + tax_rate), 2)


def summarise_order(order):
    """One-line human-readable summary of an order."""
    total = order_total(order["items"])
    return f"Order {order['id']} for {order['customer']}: ${total:.2f}"


if __name__ == "__main__":
    sample = {
        "id": 1,
        "customer": "Asha",
        "items": [{"price": 25.0, "quantity": 2}],
    }
    print(summarise_order(sample))
