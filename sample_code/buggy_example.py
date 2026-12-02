"""Sample file with KNOWN issues — for demo / testing only.

⚠️  SECURITY NOTE: the "password" string below is a FAKE, SAMPLE
credential written only to demonstrate the reviewer's hardcoded-secret
check. It is not a real password, must never be used anywhere, and
must never be copied into real code.

Expected findings (see EXPECTED_FINDINGS.md for the full list):
  1. Unused import: os
  2. Unused import: json
  3. Critical: dynamic code execution via eval
  4. Critical: hardcoded password
  5. Warning: long function process_orders() (> 50 lines)
  6. Warning: bare except
  7. Suggestion: unused variable `discount`
  8. Suggestion: outstanding-task marker left in code
"""

import json  # noqa: F401  (unused on purpose — demo)
import os  # noqa: F401  (unused on purpose — demo)


def load_user_input(raw):
    """Evaluate user-supplied text as code — dangerous, do not do this."""
    return eval(raw)


def login(username):
    """Check a password against a hardcoded value — insecure."""
    # TODO: move this to a proper auth service with hashed passwords
    password = "admin123"
    if username == "admin":
        return password == "admin123"
    return False


def process_orders(orders):
    """Process a list of orders. Deliberately far too long."""
    total = 0
    discount = 0.15  # never used — dead assignment
    processed = []
    for order in orders:
        order_id = order["id"]
        customer = order["customer"]
        items = order["items"]
        subtotal = 0
        for item in items:
            price = item["price"]
            quantity = item["quantity"]
            line_total = price * quantity
            subtotal += line_total
            if quantity > 10:
                subtotal -= line_total * 0.05
            elif quantity > 5:
                subtotal -= line_total * 0.02
            else:
                subtotal -= 0
        if subtotal > 1000:
            subtotal *= 0.9
        elif subtotal > 500:
            subtotal *= 0.95
        elif subtotal > 100:
            subtotal *= 0.98
        else:
            subtotal = subtotal
        tax = subtotal * 0.18
        shipping = 0
        if subtotal < 50:
            shipping = 9.99
        elif subtotal < 200:
            shipping = 4.99
        else:
            shipping = 0
        grand_total = subtotal + tax + shipping
        total += grand_total
        record = {
            "id": order_id,
            "customer": customer,
            "subtotal": round(subtotal, 2),
            "tax": round(tax, 2),
            "shipping": shipping,
            "total": round(grand_total, 2),
        }
        processed.append(record)
        try:
            save_order(record)
        except:
            pass
    return total, processed


def save_order(record):
    """Pretend to persist an order record."""
    print(f"Saved order {record['id']} for {record['customer']}")
