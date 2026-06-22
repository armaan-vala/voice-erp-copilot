"""
ERP Business Co-Pilot — Synthetic Dataset Generator
B2B Electrical Wire & Cable business (Polycab, Anchor, Finolex, etc.)

Generates 7 CSV files that act as the TRUE DATA SOURCE for the ERP co-pilot:
  products.csv, suppliers.csv, customers.csv, inventory.csv,
  sales.csv, purchases.csv, payments.csv

Deterministic (seeded) => re-running gives identical data.
Designed for: sales/profit/revenue analysis, customer & product ranking,
supplier analysis, payment aging, business-health, and forecasting.
"""

import csv
import os
import random
from datetime import date, timedelta

SEED = 42
random.seed(SEED)

OUT = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(OUT, "data")
os.makedirs(DATA_DIR, exist_ok=True)

# ----------------------------------------------------------------------------
# Reference pools (realistic B2B electrical market)
# ----------------------------------------------------------------------------
START = date(2024, 1, 1)
END = date(2026, 6, 19)          # = "today" in the project context
TOTAL_DAYS = (END - START).days

GUJ_CITIES = [
    ("Surat", "Gujarat"), ("Ahmedabad", "Gujarat"), ("Rajkot", "Gujarat"),
    ("Vadodara", "Gujarat"), ("Bhavnagar", "Gujarat"), ("Jamnagar", "Gujarat"),
    ("Junagadh", "Gujarat"), ("Gandhinagar", "Gujarat"), ("Anand", "Gujarat"),
    ("Mumbai", "Maharashtra"), ("Pune", "Maharashtra"), ("Nashik", "Maharashtra"),
    ("Indore", "Madhya Pradesh"), ("Jaipur", "Rajasthan"), ("Delhi", "Delhi"),
]

# brand -> which product families it sells, with market weight
BRANDS = {
    "Polycab":   {"weight": 26, "families": ["House Wire", "Flexible Cable", "Armoured Cable", "Fan", "LED Light"]},
    "Anchor":    {"weight": 20, "families": ["Switch & Socket", "MCB", "House Wire", "Conduit Pipe"]},
    "Finolex":   {"weight": 16, "families": ["House Wire", "Flexible Cable", "Armoured Cable", "Conduit Pipe"]},
    "Havells":   {"weight": 14, "families": ["House Wire", "MCB", "Fan", "LED Light", "Switch & Socket"]},
    "KEI":       {"weight": 9,  "families": ["House Wire", "Flexible Cable", "Armoured Cable"]},
    "RR Kabel":  {"weight": 7,  "families": ["House Wire", "Flexible Cable"]},
    "V-Guard":   {"weight": 4,  "families": ["House Wire", "Fan", "Stabilizer"]},
    "Goldmedal": {"weight": 2,  "families": ["Switch & Socket", "MCB", "LED Light"]},
    "Legrand":   {"weight": 2,  "families": ["Switch & Socket", "MCB"]},
}

# family -> (category, unit, base purchase price range, margin% range, sizes)
FAMILY = {
    "House Wire":      ("Wire",        "Coil",  (650, 4200),  (10, 22), ["0.75 sqmm","1.0 sqmm","1.5 sqmm","2.5 sqmm","4.0 sqmm","6.0 sqmm"]),
    "Flexible Cable":  ("Cable",       "Coil",  (900, 6500),  (9, 18),  ["2 core 1.5","2 core 2.5","3 core 1.5","3 core 2.5","3 core 4.0"]),
    "Armoured Cable":  ("Cable",       "Meter", (120, 950),   (8, 16),  ["3.5C x 25","3.5C x 35","3.5C x 50","4C x 6","4C x 10"]),
    "Switch & Socket": ("Accessories", "Piece", (35, 480),    (15, 30), ["6A","16A","Modular","2 Module","4 Module"]),
    "MCB":             ("Protection",  "Piece", (110, 720),   (12, 25), ["6A SP","16A SP","32A DP","40A DP","63A DP"]),
    "Conduit Pipe":    ("Conduit",     "Piece", (40, 260),    (14, 28), ["20mm","25mm","32mm","Heavy 25mm"]),
    "Fan":             ("Appliance",   "Piece", (950, 3200),  (10, 20), ["1200mm","1400mm","Decorative","BLDC"]),
    "LED Light":       ("Lighting",    "Piece", (60, 1100),   (16, 32), ["9W","12W","18W","Panel 15W","Batten 20W"]),
    "Stabilizer":      ("Appliance",   "Piece", (1200, 4500), (9, 16),  ["4kVA","5kVA","Digital"]),
}

HSN = {"Wire": "85444900", "Cable": "85444900", "Accessories": "85365090",
       "Protection": "85362000", "Conduit": "39172390", "Fan": "84145110",
       "Lighting": "94054090", "Appliance": "85044090"}

CUST_TYPES = [("Retailer", 0.45), ("Wholesaler", 0.18), ("Contractor", 0.25), ("Distributor", 0.12)]
PAY_MODES = ["UPI", "Bank Transfer", "Cheque", "Cash", "Credit"]

# Indian-flavoured name parts for businesses
BIZ_PREFIX = ["Shree","Maa","Jai","New","National","Royal","Star","Krishna","Om","Sai","Bombay",
              "Gujarat","Metro","Super","Perfect","Unique","Galaxy","Power","Bright","Hi-Tech",
              "Amul","Patel","Shah","Mehta","Radhe","Ganesh","Laxmi","Balaji","Universal","Capital"]
BIZ_CORE = ["Electricals","Electric Stores","Trading Co","Enterprise","Agency","Sales","Cables",
            "Electric Co","Hardware","Power Solutions","Distributors","Marketing","Electricals & Hardware",
            "Wire House","Switchgear","Electric Works","Traders","Lighting House"]

def weighted_choice(pairs):
    r = random.random()
    c = 0.0
    for item, w in pairs:
        c += w
        if r <= c:
            return item
    return pairs[-1][0]

def rdate():
    return START + timedelta(days=random.randint(0, TOTAL_DAYS))

def gst_no(state_code="24"):
    # 15-char GST: 2 state + 10 PAN-ish + 1Z + 1 check
    pan = "".join(random.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ") for _ in range(5)) \
        + "".join(random.choice("0123456789") for _ in range(4)) \
        + random.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ")
    return f"{state_code}{pan}1Z{random.choice('0123456789ABCDEFGHIJ')}"

def phone():
    return f"+91 {random.choice('6789')}{''.join(random.choice('0123456789') for _ in range(9))}"

def write_csv(name, header, rows):
    path = os.path.join(DATA_DIR, name)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    print(f"  {name:16s} {len(rows):>6d} rows")
    return path

# ----------------------------------------------------------------------------
# 1. PRODUCTS (500)
# ----------------------------------------------------------------------------
print("Generating dataset...")
N_PRODUCTS = 500
brand_pairs = [(b, d["weight"]) for b, d in BRANDS.items()]
# normalise weights
tot = sum(w for _, w in brand_pairs)
brand_pairs = [(b, w / tot) for b, w in brand_pairs]

products = []
prod_index = {}   # product_id -> dict for later use
for i in range(1, N_PRODUCTS + 1):
    brand = weighted_choice(brand_pairs)
    fam = random.choice(BRANDS[brand]["families"])
    category, unit, (plo, phi), (mlo, mhi), sizes = FAMILY[fam]
    size = random.choice(sizes)
    purchase = round(random.uniform(plo, phi), 2)
    margin = round(random.uniform(mlo, mhi), 1)
    selling = round(purchase * (1 + margin / 100), 2)
    pid = f"P{i:04d}"
    name = f"{brand} {fam} {size}"
    status = "Active" if random.random() > 0.06 else "Discontinued"
    products.append([pid, name, brand, category, fam, size, unit,
                     purchase, selling, margin, HSN[category], status])
    prod_index[pid] = {"brand": brand, "fam": fam, "cat": category, "unit": unit,
                       "purchase": purchase, "selling": selling, "status": status}

write_csv("products.csv",
          ["Product_ID","Product_Name","Brand","Category","Sub_Category","Size","Unit",
           "Purchase_Price","Selling_Price","Margin_Percent","HSN_Code","Status"],
          products)

# ----------------------------------------------------------------------------
# 2. SUPPLIERS (100)
# ----------------------------------------------------------------------------
N_SUP = 100
suppliers = []
sup_ids = []
for i in range(1, N_SUP + 1):
    sid = f"S{i:03d}"
    city, state = random.choice(GUJ_CITIES)
    name = f"{random.choice(BIZ_PREFIX)} {random.choice(['Cables','Industries','Electricals','Distributors','Wires','Agency','Trading'])}"
    terms = random.choice([0, 7, 15, 30, 45, 60])
    rating = round(random.uniform(3.0, 5.0), 1)
    suppliers.append([sid, name, city, state, phone(), gst_no(), terms, rating])
    sup_ids.append(sid)

write_csv("suppliers.csv",
          ["Supplier_ID","Supplier_Name","City","State","Phone","GST","Payment_Terms_Days","Rating"],
          suppliers)

# ----------------------------------------------------------------------------
# 3. CUSTOMERS (1000)
# ----------------------------------------------------------------------------
N_CUST = 1000
customers = []
cust_ids = []
cust_meta = {}
used_names = set()
for i in range(1, N_CUST + 1):
    cid = f"C{i:04d}"
    # ensure mostly-unique business names
    for _ in range(5):
        nm = f"{random.choice(BIZ_PREFIX)} {random.choice(BIZ_CORE)}"
        if nm not in used_names:
            break
    used_names.add(nm)
    city, state = random.choice(GUJ_CITIES)
    ctype = weighted_choice(CUST_TYPES)
    credit = {"Retailer": (20000, 150000), "Wholesaler": (150000, 600000),
              "Contractor": (50000, 300000), "Distributor": (300000, 1200000)}[ctype]
    credit_limit = round(random.uniform(*credit), -3)
    reg = START - timedelta(days=random.randint(0, 1400))  # some registered before window
    customers.append([cid, nm, city, state, phone(), gst_no(), ctype, credit_limit, reg.isoformat()])
    cust_ids.append(cid)
    cust_meta[cid] = {"type": ctype, "city": city}

write_csv("customers.csv",
          ["Customer_ID","Customer_Name","City","State","Phone","GST","Customer_Type",
           "Credit_Limit","Registration_Date"],
          customers)

# Customer purchasing "power" weights (some customers buy a LOT — Pareto-ish)
cust_weights = []
for cid in cust_ids:
    base = {"Retailer": 1.0, "Wholesaler": 4.0, "Contractor": 1.8, "Distributor": 7.0}[cust_meta[cid]["type"]]
    cust_weights.append(base * random.uniform(0.3, 2.5))
cw_total = sum(cust_weights)
cust_weights = [w / cw_total for w in cust_weights]
cust_pairs = list(zip(cust_ids, cust_weights))

# Product popularity weights (Pareto: few SKUs drive most sales)
active_pids = [p for p in prod_index if prod_index[p]["status"] == "Active"]
prod_weights = [random.uniform(0.2, 3.0) ** 2 for _ in active_pids]
pw_total = sum(prod_weights)
prod_pairs = list(zip(active_pids, [w / pw_total for w in prod_weights]))

# ----------------------------------------------------------------------------
# Seasonality helper (festive Oct-Nov high, monsoon Jul-Aug low, mild yearly growth)
# ----------------------------------------------------------------------------
MONTH_SEASON = {1:1.00,2:0.95,3:1.10,4:1.05,5:0.95,6:0.90,
                7:0.80,8:0.82,9:1.05,10:1.35,11:1.30,12:1.15}

def seasonal_date():
    """Pick a date weighted by month seasonality + slight upward trend over years."""
    for _ in range(8):
        d = rdate()
        # trend: later dates slightly more likely
        trend = 0.85 + 0.30 * ((d - START).days / TOTAL_DAYS)
        if random.random() <= (MONTH_SEASON[d.month] / 1.35) * trend:
            return d
    return d

# ----------------------------------------------------------------------------
# 4. SALES (25000)  -> also feeds invoices for payments
# ----------------------------------------------------------------------------
N_SALES = 25000
sales = []
invoices = []   # (invoice_no, customer_id, date, gross_total) for payment linkage
inv_counter = 1000
for i in range(1, N_SALES + 1):
    sid = f"SA{i:05d}"
    cid = weighted_choice(cust_pairs)
    pid = weighted_choice(prod_pairs)
    p = prod_index[pid]
    d = seasonal_date()
    # qty depends on unit type / customer type
    cust_type = cust_meta[cid]["type"]
    if p["unit"] in ("Coil",):
        qty = random.randint(1, 12 if cust_type in ("Wholesaler","Distributor") else 5)
    elif p["unit"] == "Meter":
        qty = random.choice([50,100,150,200,250,300,500]) if cust_type in ("Wholesaler","Distributor") else random.choice([20,30,50,100])
    else:  # Piece
        qty = random.randint(1, 80 if cust_type in ("Wholesaler","Distributor") else 20)

    unit_cost = p["purchase"]
    list_price = p["selling"]
    # discount: bigger customers negotiate more, BUT never deeper than the
    # product's own margin (keeps the sale profitable; rare thin deals allowed)
    prod_margin = (list_price - unit_cost) / list_price * 100  # margin on selling price
    type_cap = {"Retailer":6,"Contractor":8,"Wholesaler":12,"Distributor":15}[cust_type]
    disc_cap = max(0.0, min(type_cap, prod_margin * 0.75))
    disc = round(random.uniform(0, disc_cap), 1)
    unit_price = round(list_price * (1 - disc / 100), 2)
    tax = 18.0
    net = round(unit_price * qty, 2)                 # taxable value
    gross = round(net * (1 + tax / 100), 2)          # invoice value incl GST
    profit = round((unit_price - unit_cost) * qty, 2)
    pay_mode = random.choice(PAY_MODES)
    inv_no = f"INV{inv_counter}"
    inv_counter += 1
    sales.append([sid, inv_no, d.isoformat(), cid, pid, qty, unit_price, unit_cost,
                  disc, tax, net, profit, pay_mode])
    invoices.append((inv_no, cid, d, gross, pay_mode))

write_csv("sales.csv",
          ["Sale_ID","Invoice_No","Date","Customer_ID","Product_ID","Quantity",
           "Unit_Price","Unit_Cost","Discount_Percent","Tax_Percent","Revenue","Profit","Payment_Mode"],
          sales)

# ----------------------------------------------------------------------------
# 5. PURCHASES (10000)
# ----------------------------------------------------------------------------
N_PUR = 10000
purchases = []
for i in range(1, N_PUR + 1):
    pid_ = f"PU{i:05d}"
    pr = random.choice(active_pids)
    p = prod_index[pr]
    sup = random.choice(sup_ids)
    d = seasonal_date()
    if p["unit"] == "Coil":
        qty = random.randint(10, 120)
    elif p["unit"] == "Meter":
        qty = random.choice([500,1000,1500,2000,3000,5000])
    else:
        qty = random.randint(50, 600)
    # purchase price fluctuates ±6% (copper price movement)
    unit_cost = round(p["purchase"] * random.uniform(0.94, 1.06), 2)
    tax = 18.0
    cost = round(unit_cost * qty, 2)
    status = weighted_choice([("Received", 0.88), ("In Transit", 0.08), ("Ordered", 0.04)])
    purchases.append([pid_, d.isoformat(), sup, pr, qty, unit_cost, cost, tax, status])

write_csv("purchases.csv",
          ["Purchase_ID","Date","Supplier_ID","Product_ID","Quantity",
           "Unit_Cost","Cost","Tax_Percent","Status"],
          purchases)

# ----------------------------------------------------------------------------
# 6. INVENTORY (one row per product = 500)
# ----------------------------------------------------------------------------
inventory = []
WAREHOUSES = ["Surat-Main", "Surat-Godown 2", "Ahmedabad-WH", "Rajkot-WH"]
for pid, p in prod_index.items():
    if p["unit"] == "Coil":
        stock = random.randint(0, 350)
        reorder = random.choice([30, 40, 50, 75])
    elif p["unit"] == "Meter":
        stock = random.randint(0, 6000)
        reorder = random.choice([500, 800, 1000])
    else:
        stock = random.randint(0, 1200)
        reorder = random.choice([80, 120, 200])
    if p["status"] == "Discontinued":
        stock = random.randint(0, 20)
    last_restock = END - timedelta(days=random.randint(1, 180))
    if stock == 0:
        st = "Out of Stock"
    elif stock <= reorder:
        st = "Low Stock"
    else:
        st = "In Stock"
    inventory.append([pid, stock, random.choice(WAREHOUSES), reorder,
                      last_restock.isoformat(), st])

write_csv("inventory.csv",
          ["Product_ID","Current_Stock","Warehouse","Reorder_Level","Last_Restock_Date","Stock_Status"],
          inventory)

# ----------------------------------------------------------------------------
# 7. PAYMENTS (5000) — linked to real sales invoices (credit aging)
# ----------------------------------------------------------------------------
N_PAY = 5000
# pick credit-heavy invoices preferentially
sample_invoices = random.sample(invoices, N_PAY)
payments = []
for i, (inv_no, cid, idate, gross, pmode) in enumerate(sample_invoices, start=1):
    payid = f"PAY{i:05d}"
    due = idate + timedelta(days=random.choice([15, 30, 45, 60]))
    # status depends on whether due date has passed relative to END
    overdue = due < END
    status = weighted_choice([
        ("Paid", 0.58), ("Pending", 0.18), ("Overdue", 0.16), ("Partial", 0.08)
    ])
    if status == "Paid":
        amount = gross
        pay_date = (idate + timedelta(days=random.randint(1, 70))).isoformat()
    elif status == "Partial":
        amount = round(gross * random.uniform(0.3, 0.7), 2)
        pay_date = (idate + timedelta(days=random.randint(5, 80))).isoformat()
    else:  # Pending / Overdue -> nothing paid yet
        amount = 0.0
        pay_date = ""
    payments.append([payid, cid, inv_no, gross, amount, idate.isoformat(),
                     due.isoformat(), pay_date, status, pmode])

write_csv("payments.csv",
          ["Payment_ID","Customer_ID","Invoice_No","Invoice_Amount","Amount_Paid",
           "Invoice_Date","Due_Date","Payment_Date","Status","Payment_Mode"],
          payments)

print(f"\nAll CSVs written to: {DATA_DIR}")
