"""
Business Health Mode — ek command me poora business snapshot.

Reliable deterministic SQL (LLM se ek bada query nahi). "As of" reference ke
liye dataset ka latest sale date use karta hai, taaki numbers hamesha
meaningful rahein chahe aap kabhi bhi run karo.
"""

from app.database import run_query


def _scalar(sql: str, default=0):
    rows = run_query(sql)
    if not rows:
        return default
    val = list(rows[0].values())[0]
    return default if val is None else val


def _prev_month(month: str) -> str:
    y, m = int(month[:4]), int(month[5:7])
    return f"{y - 1}-12" if m == 1 else f"{y}-{m - 1:02d}"


def snapshot() -> dict:
    """Return a structured business-health snapshot."""
    ref = _scalar("SELECT MAX(Date) FROM sales", default=None)  # 'YYYY-MM-DD'
    if not ref:
        return {"error": "no sales data"}
    month = ref[:7]
    day = ref[8:10]            # for fair month-to-date comparison
    pm = _prev_month(month)

    # Current month-to-date vs previous month SAME date range (apples to apples).
    month_sales = _scalar(f"SELECT SUM(Revenue) FROM sales WHERE substr(Date,1,7)='{month}'")
    prev_sales = _scalar(
        f"SELECT SUM(Revenue) FROM sales WHERE substr(Date,1,7)='{pm}' AND substr(Date,9,2)<='{day}'"
    )
    growth = round((month_sales - prev_sales) / prev_sales * 100, 1) if prev_sales else None

    top_prod = run_query(
        f"SELECT p.Product_Name AS name, ROUND(SUM(s.Revenue)) AS rev "
        f"FROM sales s JOIN products p ON p.Product_ID=s.Product_ID "
        f"WHERE substr(s.Date,1,7)='{month}' GROUP BY s.Product_ID ORDER BY rev DESC LIMIT 1"
    )
    top_cust = run_query(
        f"SELECT MAX(Customer_Name) AS name, MAX(City) AS city, ROUND(SUM(Revenue)) AS rev "
        f"FROM v_sales_enriched WHERE substr(Date,1,7)='{month}' "
        f"GROUP BY Customer_ID ORDER BY rev DESC LIMIT 1"
    )

    return {
        "as_of": ref,
        "month": month,
        "today_sales": round(_scalar(f"SELECT SUM(Revenue) FROM sales WHERE Date='{ref}'")),
        "month_sales": round(month_sales),
        "month_profit": round(_scalar(f"SELECT SUM(Profit) FROM sales WHERE substr(Date,1,7)='{month}'")),
        "prev_month_sales_same_period": round(prev_sales),
        "growth_pct_mtd": growth,
        "top_product": top_prod[0] if top_prod else None,
        "top_customer": top_cust[0] if top_cust else None,
        "outstanding": round(_scalar("SELECT SUM(Outstanding) FROM v_outstanding")),
        "overdue": round(_scalar("SELECT SUM(Outstanding) FROM v_outstanding WHERE Status='Overdue'")),
        "low_stock_items": _scalar("SELECT COUNT(*) FROM v_low_stock"),
        "active_customers_month": _scalar(
            f"SELECT COUNT(DISTINCT Customer_ID) FROM sales WHERE substr(Date,1,7)='{month}'"
        ),
    }
