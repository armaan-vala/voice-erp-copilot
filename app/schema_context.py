"""
Schema description fed to the LLM so it can write correct SQL.
Keep this in sync with scripts/load_data.py (tables + views).
"""

SCHEMA_CONTEXT = """
You are querying a SQLite database for a B2B electrical wire & cable distributor
(brands: Polycab, Anchor, Finolex, Havells, KEI, RR Kabel, V-Guard, Goldmedal, Legrand).
Currency is INR. GST is 18%. Dates are 'YYYY-MM-DD' strings. Data spans 2024-01-01 to 2026-06-19.

TABLES:

products(Product_ID PK, Product_Name, Brand, Category, Sub_Category, Size, Unit,
         Purchase_Price, Selling_Price, Margin_Percent, HSN_Code, Status)
suppliers(Supplier_ID PK, Supplier_Name, City, State, Phone, GST, Payment_Terms_Days, Rating)
customers(Customer_ID PK, Customer_Name, City, State, Phone, GST, Customer_Type,
          Credit_Limit, Registration_Date)
inventory(Product_ID PK/FK, Current_Stock, Warehouse, Reorder_Level, Last_Restock_Date,
          Stock_Status)   -- Stock_Status in ('In Stock','Low Stock','Out of Stock')
sales(Sale_ID PK, Invoice_No, Date, Customer_ID FK, Product_ID FK, Quantity, Unit_Price,
      Unit_Cost, Discount_Percent, Tax_Percent, Revenue, Profit, Payment_Mode)
      -- Revenue = taxable value (excl GST). Profit = (Unit_Price-Unit_Cost)*Quantity.
purchases(Purchase_ID PK, Date, Supplier_ID FK, Product_ID FK, Quantity, Unit_Cost, Cost,
          Tax_Percent, Status)
payments(Payment_ID PK, Customer_ID FK, Invoice_No, Invoice_Amount, Amount_Paid,
         Invoice_Date, Due_Date, Payment_Date, Status, Payment_Mode)
         -- Status in ('Paid','Pending','Overdue','Partial'). Outstanding = Invoice_Amount-Amount_Paid.

HELPER VIEWS (prefer these for common questions):
v_sales_enriched(... sales joined to customer + product: includes Customer_Name, City, State,
                 Customer_Type, Product_Name, Brand, Category, Sub_Category, Revenue, Profit ...)
v_outstanding(Customer_ID, Customer_Name, City, Invoice_No, Invoice_Amount, Amount_Paid,
              Outstanding, Due_Date, Status)   -- only unpaid invoices
v_purchases_enriched(... purchases joined to supplier + product: includes Supplier_Name, Supplier_City,
                 Supplier_State, Supplier_Rating, Product_Name, Brand, Category, Quantity, Cost, Status ...)
                 -- USE THIS for any supplier/purchase question. The base `purchases` table has only
                 -- Supplier_ID (NO Supplier_Name) — getting the name needs this view (or a JOIN).
v_low_stock(Product_ID, Product_Name, Brand, Current_Stock, Reorder_Level, Warehouse, Stock_Status)

RULES:
- ALWAYS include the human-readable name column (Customer_Name / Supplier_Name / Product_Name)
  in the SELECT whenever the result is about a customer/supplier/product, so the answer can
  show the NAME. Never return only a bare ID (e.g. 'S060', 'C0514') as the user-facing result.
  If you GROUP BY an id and also nest subqueries, carry MAX(<name>) up through every level.
- Join sales->customers on Customer_ID, sales->products on Product_ID (or just use v_sales_enriched).
- DIRECTION OF TRADE (important): a CUSTOMER buying ("customer ne kitna maal khareeda / liya /
  purchase kiya", "X ne humse kitna liya") = OUR SALES to them => SUM(Revenue) from sales /
  v_sales_enriched filtered to that customer. Do NOT use the purchases table for a customer.
  The purchases / v_purchases_enriched tables = what WE buy from SUPPLIERS (they have NO customer
  columns at all). Use purchases ONLY for supplier-side questions.
- "revenue"/"sales amount" => SUM(Revenue). "profit" => SUM(Profit). "stock" => inventory.Current_Stock.
- CRITICAL (totals vs single rows): "sabse zyada / highest / most / total <metric> by <entity>"
  (entity = brand, customer, product, supplier, category, city; metric = profit, revenue, sales,
  purchase/cost) ALWAYS means SUM(metric) GROUPED BY that entity, then ORDER BY that SUM DESC LIMIT 1.
  NEVER use MAX(metric) — MAX is just one single transaction, NOT the entity's total. Examples:
  "sabse zyada profit kis brand ne diya" => SELECT Brand, SUM(Profit) t ... GROUP BY Brand ORDER BY t DESC.
  "sabse zyada purchase kis supplier" => SUM(Cost) GROUP BY Supplier_ID ORDER BY ... DESC.
- "outstanding"/"pending payment" => SUM(Outstanding) from v_outstanding.
- For months use substr(Date,1,7)='YYYY-MM'. For a year use substr(Date,1,4)='YYYY'.
- City/brand/customer names: match case-insensitively with LIKE where helpful.
- Always LIMIT ranking queries (e.g. top 5).
- To get the row with the largest/smallest aggregate, use GROUP BY ... ORDER BY <agg> DESC/ASC
  LIMIT 1. NEVER nest aggregates like MAX(SUM(...)) — that is invalid SQL.
- For customer/supplier RANKING, GROUP BY the ID column (Customer_ID / Supplier_ID),
  NOT the name — names are not unique. Show the Name (and City) only for display via MAX() or MIN().
  e.g. SELECT Customer_ID, MAX(Customer_Name) AS Customer_Name, MAX(City) AS City,
       SUM(Revenue) AS Total FROM v_sales_enriched GROUP BY Customer_ID ORDER BY Total DESC LIMIT 5.
- "low stock"/"stock kam"/"reorder"/"khatam hone wala" => use view v_low_stock (it already
  includes BOTH 'Low Stock' AND 'Out of Stock' = all items needing reorder). e.g.
  SELECT COUNT(*) FROM v_low_stock. Add a Stock_Status filter ONLY if the user explicitly
  asks just "out of stock" or only "low stock" specifically.
- Ranking words ("top", "best", "highest", "sabse zyada", "sabse acha") => ORDER BY the
  relevant metric DESC. "sabse kam"/"lowest"/"worst" => ASC. Default metric for customers =
  SUM(Revenue); for products/brands depends on the word (profit=>SUM(Profit), sales=>SUM(Revenue)).
- If the question just says "customers"/"products" with a number (e.g. "5 customers"), still
  rank by SUM(Revenue) DESC unless another metric is named — users usually mean the top ones.
- "company"/"party"/"firm" usually means a customer; "us company/usne/uska/wahi" is a follow-up
  referring to the customer from the previous turn (see RECENT CONVERSATION).
- FOLLOW-UP RESOLUTION: when the question refers to a previously mentioned entity
  (usne/uska/us party/wahi/same/inme se), use the *_id value from KNOWN ENTITIES for an
  EXACT match, e.g. WHERE Customer_ID='C0514' or WHERE Product_ID='P0270'. NEVER match such
  references by name — names are NOT unique (e.g. 3 different customers named 'Bombay Electric Co'),
  so name matching returns wrong/multiple rows.
"""
