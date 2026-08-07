"""
Generates a synthetic labeled dataset of transaction descriptions for training
the expense categorizer. In production this file is replaced by real (anonymized)
user-corrected transaction history - this is only a bootstrap dataset so the
classifier has something to learn on before real data accumulates.
"""
import csv
import os
import random

random.seed(42)

TEMPLATES = {
    "Food & Delivery": [
        "SWIGGY*ORDER{n} BLR IN", "ZOMATO ONLINE PAYMENT {n}", "UPI-DOMINOS PIZZA-{n}",
        "MCDONALDS INDIA {n}", "restaurant bill split ravi", "cafe coffee day {n}",
        "starbucks india {n}", "food court payment", "biryani house {n}",
    ],
    "Transport": [
        "UBER *TRIP HELP.UBER.COM {n}", "OLA CABS {n}", "RAPIDO BIKE {n}",
        "INDIAN OIL PETROL PUMP {n}", "HPCL FUEL STATION {n}", "metro card recharge",
        "parking fee {n}", "toll payment fastag {n}",
    ],
    "Shopping": [
        "AMAZON*RETAIL{n} IN", "AMZN MKTP IN {n}", "FLIPKART INTERNET {n}",
        "MYNTRA DESIGNS {n}", "AJIO ONLINE {n}", "NYKAA FASHION {n}",
        "local mobile shop purchase", "electronics store {n}",
    ],
    "Subscriptions": [
        "NETFLIX.COM {n}", "SPOTIFY INDIA {n}", "HOTSTAR DISNEY {n}",
        "YOUTUBE PREMIUM {n}", "amazon prime video membership", "gym membership monthly",
    ],
    "Rent": [
        "UPI-RENT PAYMENT-{n}", "IMPS RENT LANDLORD {n}", "monthly rent transfer",
        "rent to owner via upi", "house rent {n}",
    ],
    "Utilities": [
        "AIRTEL PAYMENTS BANK {n}", "JIO RECHARGE {n}", "BSNL BROADBAND BILL {n}",
        "ACT FIBERNET {n}", "electricity board payment {n}", "water bill municipal {n}",
    ],
    "Healthcare": [
        "APOLLO PHARMACY {n}", "MEDPLUS HEALTH {n}", "PRACTO CONSULTATION {n}",
        "hospital opd payment {n}", "diagnostic lab test {n}", "local clinic visit",
    ],
    "Investments": [
        "ZERODHA SECURITIES {n}", "GROWW INVESTMENTS {n}", "UPSTOX SIP DEBIT {n}",
        "mutual fund sip auto debit", "sip installment {n}",
    ],
    "Salary/Income": [
        "SALARY CREDIT COMPANY XYZ {n}", "NEFT SALARY {n}", "freelance client payment upi",
        "monthly salary credit", "consulting fee received {n}",
    ],
    "Miscellaneous": [
        "ATM WITHDRAWAL {n}", "cash withdrawal {n}", "bank charges {n}",
        "gift to friend upi", "miscellaneous payment {n}", "unknown merchant {n}",
    ],
}


def generate_rows(n_per_category=25):
    rows = []
    for category, templates in TEMPLATES.items():
        for _ in range(n_per_category):
            template = random.choice(templates)
            desc = template.format(n=random.randint(1000, 99999))
            amount = round(random.uniform(50, 5000), 2)
            rows.append({"description": desc, "amount": amount, "category": category})
    random.shuffle(rows)
    return rows


if __name__ == "__main__":
    rows = generate_rows()
    out_path = os.path.join(os.path.dirname(__file__), "sample_transactions.csv")
    with open(out_path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["description", "amount", "category"])
        writer.writeheader()
        writer.writerows(rows)
    print(f"Generated {len(rows)} rows -> {out_path}")
