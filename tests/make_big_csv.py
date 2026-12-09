#!/usr/bin/env python3
"""Make a big CSV of made-up sales for the Iteration 3 step 5 test. Deterministic: same seed, same file.

    python3 tests/make_big_csv.py <output path> [rows]

Columns: date, product, category, units, price, region. About 0.2% of rows have a blank region, so the
profile's missing-value count has something to find.
"""
import csv
import datetime
import random
import sys

SEED = 20261207
PRODUCTS = {
    "Coffee": [("Latte", 4.75), ("Espresso", 3.25), ("Cappuccino", 4.50), ("Cold Brew", 5.00), ("Mocha", 5.25)],
    "Tea": [("Green Tea", 3.50), ("Chai Latte", 4.95), ("Earl Grey", 3.25), ("Matcha", 5.75)],
    "Bakery": [("Croissant", 3.75), ("Blueberry Muffin", 3.50), ("Bagel", 2.95), ("Cinnamon Roll", 4.25),
               ("Scone", 3.25)],
    "Food": [("Breakfast Sandwich", 7.50), ("Avocado Toast", 8.95), ("Yogurt Parfait", 5.95), ("Oatmeal", 4.75)],
    "Merch": [("Mug", 14.00), ("Tote Bag", 18.00), ("Coffee Beans 1lb", 16.50)],
}
REGIONS = ["North", "South", "East", "West"]


def main(path, rows=100_000):
    rng = random.Random(SEED)
    flat = [(p, cat, price) for cat, items in PRODUCTS.items() for p, price in items]
    weights = [rng.uniform(0.3, 3.0) for _ in flat]       # some products sell much more than others
    start = datetime.date(2026, 1, 1)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["date", "product", "category", "units", "price", "region"])
        for _ in range(rows):
            product, category, base = rng.choices(flat, weights)[0]
            day = start + datetime.timedelta(days=rng.randrange(365))
            units = rng.randint(1, 12)
            price = round(base * rng.choice([1.0, 1.0, 1.0, 0.9, 0.85]), 2)
            region = "" if rng.random() < 0.002 else rng.choice(REGIONS)
            w.writerow([day.isoformat(), product, category, units, f"{price:.2f}", region])


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 100_000)
