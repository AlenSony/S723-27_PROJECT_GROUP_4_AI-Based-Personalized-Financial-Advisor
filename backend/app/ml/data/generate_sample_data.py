"""Rebuild the synthetic Indian statement corpus. No customer data is used."""

import csv
from pathlib import Path
import random
import re
import sys

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from app.ml.normalize import normalize_merchant


OUTPUT = Path(__file__).with_name("sample_transactions.csv")
# Keep spelling variants, bank truncations and references for one business
# type in the same evaluation group. Names and locations span categories.
NAMES = (
    "Malabar", "Nila", "Lotus", "Green Valley", "Sunrise", "Sagar", "Deccan",
    "Kaveri", "Hill View", "New City", "Marina", "Silver Oak", "Asha", "Konkan",
    "Peacock", "Jasmine", "Mango", "North Gate", "Blue Bell", "Royal", "Pioneer",
    "Ganga", "Coastal", "Triveni", "Palm", "Horizon", "Classic", "Southern",
)
CITIES = ("KOCHI", "BLR", "CHENNAI", "PUNE", "KOTTAYAM", "MUMBAI", "DELHI", "HYD")
BANKS = ("SBIN", "HDFC", "ICIC", "FDRL", "YESB", "SIBL", "UTIB", "KKBK")
HANDLES = ("ybl", "okaxis", "oksbi", "paytm", "okicici", "ibl")
GATEWAYS = ("Razorpay", "Cashfree", "PayU", "Billdesk", "CCAvenue", "PhonePe")

# Amounts are for the sample CSV only. The model sees normalized descriptions.
MERCHANTS = {
    "Food & Delivery": (50, 2200, [
        ("Tea Stall", "Tea Shop"), ("Family Restaurant", "Family Rest"),
        ("Bakery", "Bakers"), ("Coffee House", "Coffee Bar"),
        ("Biryani House", "Biriyani Hut"), ("Cafe", "Cafe Kitchen"),
        ("Food Court", "Food Corner"), ("Pizza Corner", "Pizza Hub"),
        ("Ice Cream Parlour", "Ice Creams"), ("Vegetarian Meals", "Veg Meals"),
        ("Tiffin Centre", "Tiffin Service"), ("Juice Centre", "Fresh Juices"),
        ("Dosa Point", "Dosa Kitchen"), ("Restaurant", "Restauran"),
        ("Lunch Home", "Lunch Box"), ("Fast Food", "Fast Foods"),
    ]),
    "Groceries": (80, 5500, [
        ("Supermarket", "Super Market"), ("Kirana Store", "Kirana"),
        ("Grocery Store", "Grocers"), ("Fresh Vegetables", "Veg Market"),
        ("Provision Stores", "Provisions"), ("Fruit Market", "Fruits"),
        ("Dairy Farm", "Milk Dairy"), ("Fish Market", "Fresh Fish"),
        ("Rice Depot", "Rice Traders"), ("Meat Shop", "Fresh Meats"),
        ("Hypermarket", "Hyper Market"), ("Poultry Farm", "Poultry Shop"),
        ("Milk Booth", "Milk Supply"), ("Fresh Mart", "Daily Mart"),
    ]),
    "Transport": (20, 4500, [
        ("Taxi Service", "Taxi Fare"), ("City Cabs", "Cab Ride"),
        ("Auto Rickshaw", "Auto Fare"), ("Metro Recharge", "Metro Card"),
        ("Bus Pass", "City Bus Fare"), ("Petrol Pump", "Petrol Bunk"),
        ("Fuel Station", "Fuels"), ("Parking Fee", "Car Parking"),
        ("Toll Plaza", "Toll Payment"), ("EV Charging", "EV Charge Station"),
        ("Scooter Rental", "Bike Rental"), ("Bus Depot", "Bus Ticket"),
    ]),
    "Shopping": (100, 15000, [
        ("Electronics Store", "Electronics"), ("Fashion Hub", "Fashions"),
        ("Footwear", "Shoe Store"), ("Mobile Shop", "Mobiles"),
        ("Book Store", "Bookshop"), ("Furniture", "Furnishings"),
        ("Textiles", "Textile Showroom"), ("Jewellers", "Jewellery"),
        ("Sports Goods", "Sports Store"), ("Toy Shop", "Toys"),
        ("Garments", "Garment Store"), ("Home Decor", "Home Furnishings"),
        ("Department Store", "Dept Stores"), ("Hardware Store", "Hardware Mart"),
    ]),
    "Healthcare": (80, 12000, [
        ("Medical Store", "Medicals"), ("Dental Care", "Dental Centre"),
        ("Diagnostic Lab", "Diagnostics"), ("Pharmacy", "Pharma"),
        ("Hospital", "Hospitals"), ("Eye Care", "Eye Hospital"),
        ("Pathology Lab", "Path Labs"), ("Health Clinic", "Clinic"),
        ("Medicines", "Medicine Shop"), ("Physiotherapy", "Physio Centre"),
        ("Scan Centre", "MRI Scan"), ("Chemist", "Chemists"),
    ]),
    "Education": (250, 65000, [
        ("Public School", "School Fees"), ("College Fees", "College Tuition"),
        ("Tuition Centre", "Tuition Fee"), ("Coaching Centre", "Coaching Classes"),
        ("Online Course", "Course Fees"), ("University Fees", "University Exam"),
        ("Exam Fee", "Examination Fees"), ("Music Academy", "Music Classes"),
        ("Learning Centre", "Learning Academy"), ("Driving School", "Driving Classes"),
        ("Preschool", "Pre School"), ("Training Institute", "Training Course"),
    ]),
    "Entertainment": (90, 4000, [
        ("Cinemas", "Cinema Tickets"), ("Movie Theatre", "Movie Tickets"),
        ("Multiplex", "Multiplex Cinema"), ("Amusement Park", "Theme Park"),
        ("Concert Tickets", "Live Concert"), ("Bowling Alley", "Bowling"),
        ("Game Zone", "Gaming Arcade"), ("Water Park", "Waterpark"),
        ("Comedy Show", "Comedy Club"), ("Theatre Tickets", "Stage Show"),
    ]),
    "Travel": (350, 50000, [
        ("Airlines", "Airways"), ("Flight Booking", "Flight Tickets"),
        ("Railway Booking", "Train Tickets"), ("Hotel Booking", "Hotel Stay"),
        ("Holiday Resort", "Resorts"), ("Travel Agency", "Travels"),
        ("Tour Package", "Tours"), ("Homestay", "Home Stay"),
        ("Holiday Rentals", "Vacation Rental"), ("Lodge", "Lodging"),
    ]),
    "Utilities": (100, 5500, [
        ("Electricity Board", "Electricity Bill"), ("Water Authority", "Water Bill"),
        ("Gas Agency", "Gas Cylinder"), ("Mobile Recharge", "Phone Recharge"),
        ("Broadband Bill", "Broadband"), ("Internet Service", "Internet Bill"),
        ("Cable TV", "Cable Network"), ("Power Supply", "Power Bill"),
        ("Postpaid Bill", "Postpaid Mobile"), ("LPG Refill", "LPG Distributor"),
        ("Fibre Internet", "Fiber Broadband"), ("DTH Recharge", "DTH Bill"),
    ]),
    "Subscriptions": (50, 3000, [
        ("Music Subscription", "Music Premium"), ("Gym Membership", "Gym Monthly"),
        ("Video Streaming", "Streaming Plan"), ("Cloud Storage", "Cloud Renewal"),
        ("OTT Subscription", "OTT Renewal"), ("Monthly Membership", "Membership Renewal"),
        ("News Subscription", "Digital Subscription"), ("Annual Subscription", "Subscription Renewal"),
    ]),
    "Insurance": (300, 40000, [
        ("Life Insurance", "Life Premium"), ("Health Insurance", "Health Cover Premium"),
        ("Motor Insurance", "Motor Policy"), ("Term Insurance", "Term Plan Premium"),
        ("General Insurance", "General Ins"), ("Mediclaim Premium", "Mediclaim Policy"),
        ("Policy Renewal", "Insurance Renewal"), ("Car Insurance", "Vehicle Insurance"),
    ]),
    "Investments": (500, 50000, [
        ("Mutual Fund", "Mutual Funds"), ("Index Fund", "Index SIP"),
        ("SIP Instalment", "SIP Debit"), ("Securities", "Stock Brokers"),
        ("Pension Fund", "NPS Contribution"), ("Equity Fund", "Equity SIP"),
        ("Asset Management", "MF Purchase"), ("PPF Deposit", "PPF Contribution"),
    ]),
    "Loan/EMI": (1000, 50000, [
        ("Home Loan", "Housing Loan"), ("Car Loan", "Vehicle Loan"),
        ("Loan Repayment", "Loan Instalment"), ("EMI Collection", "EMI Debit"),
        ("Education Loan", "Student Loan"), ("Personal Loan", "Personal EMI"),
        ("Bike Loan", "Two Wheeler Loan"), ("Gold Loan", "Gold Loan EMI"),
    ]),
    "Rent": (3000, 45000, [
        ("House Rent", "Monthly Rent"), ("Flat Rent", "Apartment Rent"),
        ("Hostel Rent", "Hostel Room Rent"), ("PG Rent", "Paying Guest Rent"),
        ("Room Rent", "Room Rental"), ("Rental Payment", "Rental Charges"),
    ]),
}

# Bank codes and peer transfers have their own narration formats. A person,
# recurring payment or incoming UPI transfer alone does not establish income.
BANK_ENTRIES = {
    "Salary/Income": (18000, 180000, [
        "NEFT/{ref}/{name} SYSTEMS/SALARY CREDIT", "PAYROLL {name} PVT LTD {ref}",
        "SALARY FOR {month} {name} INDUSTRIES", "NEFT CR {bank} {name} SERVICES STIPEND",
        "IMPS/{ref}/SALARY/{name} TECHNOLOGIES",
    ]),
    "Bank Charges & Fees": (5, 750, [
        "SMS CHG {month} {bank}", "DC ANNUAL FEE {bank} {month}",
        "GST ON CHG {bank} {month}", "MIN BAL CHG {bank} {month}",
        "BANK CHARGES {bank} {month}", "ATM CARD AMC {bank} {month}",
    ]),
    "ATM & Cash Withdrawal": (100, 20000, [
        "ATM WDL/{bank}/{city}/{ref}", "CASH WITHDRAWAL {bank} {city}",
        "ATM CASH/{ref}/{city}/{bank}", "ATM WITHDRAWAL {bank} {city}",
        "ATM WDL AT {name} ROAD {city}",
    ]),
    "Cash Deposit": (500, 45000, [
        "CASH DEPOSIT {name} BRANCH {city}", "CDM/{bank}/{city}/{ref}",
        "ATM CASH DEP {bank} {city}", "CSH DEP {name} ROAD {city}",
        "CASH DEP BY SELF {bank} {city}",
    ]),
    "Interest & Cashback": (5, 1200, [
        "INT CR {bank} {month}", "INTEREST CREDITED {bank} {month}",
        "CASHBACK {gateway} {month}", "UPI CASHBACK {bank} {gateway}",
        "INTEREST CREDIT {month} {name} BRANCH",
    ]),
    "UPI Reversal": (10, 9500, [
        "UPI/REV/{ref}/{name}/{bank}", "DEP TFR UPI REVERSAL {gateway} {bank}",
        "UPI REV {name} {city}", "UPI REVERSAL REF {ref} {bank} {city}",
        "UPI/REV/{ref}/{bank}/{gateway}/FAILED",
    ]),
    "Transfer": (10, 25000, [
        "UPI/DR/{ref}/{person}/{bank}/{vpa}/{memo}", "UPI/CR/{ref}/{person}/{bank}/{vpa}/UPI",
        "WDL TFR UPI/DR/{ref}/{person}/{bank}/{handle}/NO R", "IMPS/P2A/{ref}/{person}/{bank}",
        "NEFT/{ref}/{person}/{bank}", "UPI-P2P-{person}-{vpa}-{ref}",
        "IMPS/{ref}/{bank}/{person}/Transfer", "UPI/{ref}/{person}/{vpa}",
        "UPI/DR/{ref}/{person}/{bank}/{handle}/{memo}",
        "UPI/{person}/{memo}/{ref}", "NEFT/{ref}/{person}/{memo}",
    ]),
    "Uncategorized": (10, 8500, [
        "BANK PAYMENT {bank} {city}", "{gateway} BILL {month} {ref}",
        "CASH ADJUSTMENT {bank} {month}", "MONTHLY PAYMENT {gateway} {bank}",
        "FEE {gateway} {month}", "CARD PURCHASE {name} STORE {city}",
        "CREDIT ADJUSTMENT {bank} {city}", "{gateway} REFUND {name} {month}",
        "POS/{name} TRADERS/{city}", "PURCHASE AT {name} ENTERPRISES {city}",
        "CARD PAYMENT {bank} {month}", "ONLINE PAYMENT {gateway} {city}",
        # A generic bill or store name gives no reliable spending category.
        "BBPS/{ref}/BILL PAYMENT/{bank}/{gateway}", "BILL PAID VIA {gateway} {city}",
        "UPI/DR/{ref}/{name} STORE/{bank}/{vpa}/UPI", "{gateway}*IN {name} STORE {ref}",
    ]),
}

# Each pair represents a single merchant, including truncated names and aliases.
MERCHANT_ALIASES = {
    "Food & Delivery": [("Dominos Pizza", "Dominos"), ("Zomato", "Zomato Online"),
                        ("Cafe Coffee Day", "CCD Cafe"), ("Starbucks", "Starbucks India")],
    "Shopping": [("Ajio", "Ajio Online"), ("Flipkart", "FLPKRT Internet"),
                 ("Myntra Designs", "Myntra"), ("Nykaa Fashion", "NYKAA")],
    "Transport": [("Uber Trip", "UBER INDIA"), ("Ola Cabs", "OLA RIDE"),
                  ("Rapido Bike", "Rapido Auto"), ("Indian Oil", "IOCL Petrol Pump")],
    "Subscriptions": [("Spotify India", "SPOTIFY"), ("Netflix", "Netflix.com"),
                      ("YouTube Premium", "YT Premium"), ("Hotstar", "Disney Hotstar")],
    "Groceries": [("BigBasket", "BB Daily"), ("JioMart", "Jio Mart"),
                  ("Blinkit", "Grofers"), ("Dmart", "D Mart")],
    "Utilities": [("Airtel Recharge", "Airtel Prepaid"), ("BSNL", "BSNL Broadband"),
                  ("ACT Fibernet", "ACT Internet")],
    "Healthcare": [("Medplus Health", "MedPlus"), ("Apollo Pharmacy", "Apollo Pharma")],
    "Investments": [("Zerodha Securities", "Zerodha"), ("Groww Investments", "Groww")],
}

FORMATS = (
    "{merchant}",
    "POS/{merchant}/{city}/Card ending {card}",
    "UPI/DR/{ref}/{merchant}/{bank}/{vpa}/Paid",
    "UPI-{merchant}-{vpa}-{ref}",
    "UPI/P2M/{ref}/{merchant}/{bank}/UPI",
    "{gateway}*IN {merchant} {ref}",
    "INB/{gateway}/{merchant}/{city}",
    "DEBIT CARD PURCHASE {merchant} {city} IN",
    "UPI/DR/{ref}/{short}/{bank}/{handle}/NO R",
)
TRANSFER_FORMATS = (
    "NEFT/{ref}/{merchant}/{bank}",
    "IMPS/{ref}/{bank}/{merchant}",
    "STANDING INSTRUCTION {merchant} REF {ref}",
) + FORMATS[2:7] + FORMATS[8:]


def generate_rows():
    rng = random.Random(42)
    seen = {}
    rows = []

    def add(description, category, group, low, high):
        # References and card endings are never the only difference between rows.
        key = re.sub(r"\d+", "#", normalize_merchant(description))
        if key in seen:
            if seen[key] != category:
                raise ValueError(f"Conflicting categories for {key}")
            return
        seen[key] = category
        rows.append({
            "description": description,
            "amount": f"{rng.randint(low * 100, high * 100) / 100:.2f}",
            "category": category,
            "group": group,
        })

    def fields(name):
        handle = name.lower().replace(" ", "")
        return dict(
            name=name, ref=rng.randrange(10**11, 10**12),
            city=rng.choice(CITIES), bank=rng.choice(BANKS),
            gateway=rng.choice(GATEWAYS), handle=handle,
            vpa=f"{handle}@{rng.choice(HANDLES)}",
        )

    def add_merchant(category, merchant, group):
        low, high, _ = MERCHANTS[category]
        formats = TRANSFER_FORMATS if category in {
            "Rent", "Investments", "Loan/EMI", "Insurance"
        } else FORMATS
        for template in formats:
            description = template.format(
                merchant=merchant, short=merchant[:16].rstrip(),
                card=rng.randrange(1000, 10000), **fields(merchant),
            )
            add(description, category, group, low, high)

    for category, (_, _, families) in MERCHANTS.items():
        for variants in families:
            for name in rng.sample(NAMES, 5):
                for variant in variants:
                    add_merchant(category, f"{name} {variant}", variants[0])

    for category, merchants in MERCHANT_ALIASES.items():
        for aliases in merchants:
            for merchant in aliases:
                add_merchant(category, merchant, aliases[0])

    people = ("Asha", "Dev", "Riya", "John", "Kiran", "Maya", "Nitin", "Nisha")
    surnames = ("Rao", "Varma", "Joseph", "Das", "Nair", "Shah", "Singh", "Kumar")
    months = "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split()
    memos = ("Paid", "UPI", "Monthly", "Bill", "Share", "Thanks", "Cash", "Bank", "Payment")
    for category, (low, high, templates) in BANK_ENTRIES.items():
        for index, template in enumerate(templates):
            for _ in range(60):
                person = f"{rng.choice(people)} {rng.choice(surnames)}"
                name = person if category == "Transfer" else rng.choice(NAMES)
                description = template.format(
                    person=person, month=rng.choice(months), memo=rng.choice(memos), **fields(name),
                )
                group = person if category == "Transfer" else f"{category}-{index}"
                add(description, category, group, low, high)
    rng.shuffle(rows)
    return rows


if __name__ == "__main__":
    rows = generate_rows()
    with OUTPUT.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["description", "amount", "category", "group"])
        writer.writeheader()
        writer.writerows(rows)
    print(f"Generated {len(rows)} synthetic transactions in {OUTPUT}")
