"""
Load the 7 CSV files (true data source) into a SQLite database `erp.db`.

Idempotent: re-running drops & rebuilds all tables, indexes and views.
Usage (from project root, with conda env active):
    python scripts/load_data.py
"""

import os
import sqlite3
import sys

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
DB = os.path.join(ROOT, "erp.db")

# table_name -> (csv_file, [date columns to parse])
TABLES = {
    "products":  ("products.csv",  []),
    "suppliers": ("suppliers.csv", []),
    "customers": ("customers.csv", ["Registration_Date"]),
    "inventory": ("inventory.csv", ["Last_Restock_Date"]),
    "sales":     ("sales.csv",     ["Date"]),
    "purchases": ("purchases.csv", ["Date"]),
    "payments":  ("payments.csv",  ["Invoice_Date", "Due_Date", "Payment_Date"]),
}

# Indexes for fast joins / filters
INDEXES = [
    ("ix_sales_customer",   "sales",     "Customer_ID"),
    ("ix_sales_product",    "sales",     "Product_ID"),
    ("ix_sales_date",       "sales",     "Date"),
    ("ix_sales_invoice",    "sales",     "Invoice_No"),
    ("ix_purchases_sup",    "purchases", "Supplier_ID"),
    ("ix_purchases_prod",   "purchases", "Product_ID"),
    ("ix_purchases_date",   "purchases", "Date"),
    ("ix_payments_customer","payments",  "Customer_ID"),
    ("ix_payments_invoice", "payments",  "Invoice_No"),
    ("ix_payments_status",  "payments",  "Status"),
    ("ix_inventory_prod",   "inventory", "Product_ID"),
    ("ix_products_brand",   "products",  "Brand"),
    ("ix_customers_city",   "customers", "City"),
]

# Convenience views the LLM/query-engine can lean on
VIEWS = {
    # one wide sales row with brand / customer / city already joined
    "v_sales_enriched": """
        CREATE VIEW v_sales_enriched AS
        SELECT s.Sale_ID, s.Invoice_No, s.Date, s.Customer_ID, c.Customer_Name,
               c.City, c.State, c.Customer_Type, s.Product_ID, p.Product_Name,
               p.Brand, p.Category, p.Sub_Category, s.Quantity, s.Unit_Price,
               s.Unit_Cost, s.Discount_Percent, s.Revenue, s.Profit, s.Payment_Mode
        FROM sales s
        JOIN customers c ON c.Customer_ID = s.Customer_ID
        JOIN products  p ON p.Product_ID  = s.Product_ID
    """,
    # outstanding (unpaid) money per invoice
    "v_outstanding": """
        CREATE VIEW v_outstanding AS
        SELECT pay.Payment_ID, pay.Customer_ID, c.Customer_Name, c.City,
               pay.Invoice_No, pay.Invoice_Amount, pay.Amount_Paid,
               (pay.Invoice_Amount - pay.Amount_Paid) AS Outstanding,
               pay.Due_Date, pay.Status
        FROM payments pay
        JOIN customers c ON c.Customer_ID = pay.Customer_ID
        WHERE pay.Status != 'Paid'
    """,
    # one wide purchase row with supplier + product already joined
    "v_purchases_enriched": """
        CREATE VIEW v_purchases_enriched AS
        SELECT pu.Purchase_ID, pu.Date, pu.Supplier_ID, su.Supplier_Name, su.City AS Supplier_City,
               su.State AS Supplier_State, su.Rating AS Supplier_Rating, pu.Product_ID,
               p.Product_Name, p.Brand, p.Category, pu.Quantity, pu.Unit_Cost, pu.Cost,
               pu.Status
        FROM purchases pu
        JOIN suppliers su ON su.Supplier_ID = pu.Supplier_ID
        JOIN products  p  ON p.Product_ID  = pu.Product_ID
    """,
    # low / out of stock items with brand
    "v_low_stock": """
        CREATE VIEW v_low_stock AS
        SELECT i.Product_ID, p.Product_Name, p.Brand, i.Current_Stock,
               i.Reorder_Level, i.Warehouse, i.Stock_Status
        FROM inventory i
        JOIN products p ON p.Product_ID = i.Product_ID
        WHERE i.Stock_Status IN ('Low Stock', 'Out of Stock')
    """,
}


def main():
    # verify all CSVs exist first
    missing = [f for f, _ in TABLES.values() if not os.path.exists(os.path.join(DATA, f))]
    if missing:
        sys.exit(f"ERROR: missing CSV files in {DATA}: {missing}\nRun generate_dataset.py first.")

    con = sqlite3.connect(DB)
    print(f"Building database: {DB}\n")

    for table, (csv_file, date_cols) in TABLES.items():
        df = pd.read_csv(os.path.join(DATA, csv_file))
        for col in date_cols:
            df[col] = pd.to_datetime(df[col], errors="coerce").dt.strftime("%Y-%m-%d")
        df.to_sql(table, con, if_exists="replace", index=False)
        print(f"  table {table:11s} <- {csv_file:16s} {len(df):>6d} rows, {len(df.columns)} cols")

    cur = con.cursor()

    print("\n  creating indexes...")
    for name, table, col in INDEXES:
        cur.execute(f"DROP INDEX IF EXISTS {name}")
        cur.execute(f"CREATE INDEX {name} ON {table}({col})")

    print("  creating views...")
    for name, ddl in VIEWS.items():
        cur.execute(f"DROP VIEW IF EXISTS {name}")
        cur.execute(ddl)

    con.commit()

    # quick smoke test
    print("\n  smoke test:")
    checks = {
        "Total revenue (Cr)": "SELECT ROUND(SUM(Revenue)/1e7, 2) FROM sales",
        "Total profit  (Cr)": "SELECT ROUND(SUM(Profit)/1e7, 2) FROM sales",
        "Outstanding (Lakh)": "SELECT ROUND(SUM(Outstanding)/1e5, 2) FROM v_outstanding",
        "Low/out stock cnt ": "SELECT COUNT(*) FROM v_low_stock",
        "Top brand revenue ": "SELECT Brand FROM v_sales_enriched GROUP BY Brand ORDER BY SUM(Revenue) DESC LIMIT 1",
    }
    for label, q in checks.items():
        cur.execute(q)
        print(f"    {label}: {cur.fetchone()[0]}")

    con.close()
    print(f"\nDone. Database ready at {DB}")


if __name__ == "__main__":
    main()
