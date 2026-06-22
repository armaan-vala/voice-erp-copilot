"""
COMPREHENSIVE user-perspective test suite for the ERP co-pilot.

Covers what a real shop owner would ask: counts, filters, time-based, profit,
averages, comparisons, suppliers, inventory, payments, intent (chat/health),
GUARDRAILS (out-of-scope must NOT hallucinate DB data), and deep CONTEXT chains.

Data (erp.db) = source of truth. Validates the user-facing answer end-to-end.
Run:  PYTHONIOENCODING=utf-8 python scripts/test_suite.py
"""

import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.query_engine import ask          # noqa: E402
from app.memory import clear              # noqa: E402

DB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "erp.db")
_con = sqlite3.connect(DB)


def q1(sql, *a):
    r = _con.execute(sql, a).fetchone()
    return r[0] if r else None


def inr(n):
    n = float(n)
    if abs(n) >= 1e7:
        return f"{n/1e7:.2f} crore"
    if abs(n) >= 1e5:
        return f"{n/1e5:.2f} lakh"
    return f"{n:,.0f}"


# ---------------- ground truth ----------------
N_CUST = q1("SELECT COUNT(*) FROM customers")
N_SUP = q1("SELECT COUNT(*) FROM suppliers")
N_PROD = q1("SELECT COUNT(*) FROM products")
N_SALES = q1("SELECT COUNT(*) FROM sales")
SURAT = q1("SELECT COUNT(*) FROM customers WHERE City='Surat'")
WHOLESALERS = q1("SELECT COUNT(*) FROM customers WHERE Customer_Type='Wholesaler'")
POLY_PROD = q1("SELECT COUNT(*) FROM products WHERE Brand='Polycab'")
LOWSTOCK = q1("SELECT COUNT(*) FROM v_low_stock")
OUTOFSTOCK = q1("SELECT COUNT(*) FROM inventory WHERE Stock_Status='Out of Stock'")
TOTAL_REV = q1("SELECT SUM(Revenue) FROM sales")
TOTAL_PROFIT = q1("SELECT SUM(Profit) FROM sales")
OUTSTANDING = q1("SELECT SUM(Outstanding) FROM v_outstanding")
OVERDUE = q1("SELECT SUM(Outstanding) FROM v_outstanding WHERE Status='Overdue'")

TOPCUST = q1("SELECT Customer_Name FROM (SELECT MAX(Customer_Name) Customer_Name, SUM(Revenue) r FROM v_sales_enriched GROUP BY Customer_ID ORDER BY r DESC LIMIT 1)")
TOPCUST_CITY = q1("SELECT City FROM (SELECT MAX(City) City, SUM(Revenue) r FROM v_sales_enriched GROUP BY Customer_ID ORDER BY r DESC LIMIT 1)")
TOPPROD = q1("SELECT name FROM (SELECT p.Product_Name name, SUM(s.Revenue) r FROM sales s JOIN products p ON p.Product_ID=s.Product_ID GROUP BY s.Product_ID ORDER BY r DESC LIMIT 1)")
TOPBRAND_REV = q1("SELECT Brand FROM v_sales_enriched GROUP BY Brand ORDER BY SUM(Revenue) DESC LIMIT 1")
TOPBRAND_PROFIT = q1("SELECT Brand FROM v_sales_enriched GROUP BY Brand ORDER BY SUM(Profit) DESC LIMIT 1")
TOPSUP = q1("SELECT name FROM (SELECT MAX(Supplier_Name) name, SUM(Cost) c FROM v_purchases_enriched GROUP BY Supplier_ID ORDER BY c DESC LIMIT 1)")
TOP_OUT_CUST = q1("SELECT Customer_Name FROM (SELECT MAX(Customer_Name) Customer_Name, SUM(Outstanding) s FROM v_outstanding GROUP BY Customer_ID ORDER BY s DESC LIMIT 1)")
import calendar  # noqa: E402
_BM = q1("SELECT substr(Date,1,7) m FROM sales GROUP BY m ORDER BY SUM(Revenue) DESC LIMIT 1")
BEST_MONTH = calendar.month_abbr[int(_BM[5:7])].lower()  # e.g. 'oct' (LLM humanizes the month)
YR2025_REV = q1("SELECT SUM(Revenue) FROM sales WHERE substr(Date,1,4)='2025'")
# a UNIQUE-named customer (with sales) for an unambiguous specific-lookup test
SPEC_CUST = q1("""SELECT c.Customer_Name FROM customers c JOIN sales s ON s.Customer_ID=c.Customer_ID
  WHERE c.Customer_Name IN (SELECT Customer_Name FROM customers GROUP BY Customer_Name HAVING COUNT(*)=1)
  GROUP BY c.Customer_Name ORDER BY SUM(s.Revenue) DESC LIMIT 1""")
SPEC_CUST_BUY = q1("SELECT SUM(s.Revenue) FROM sales s JOIN customers c ON c.Customer_ID=s.Customer_ID WHERE c.Customer_Name=?", SPEC_CUST)

# (question, must_contain[], intent|None, must_not[])
TESTS = [
    # --- counts / filters ---
    ("Total kitne customers hain?", [str(N_CUST)], "data", []),
    ("Kitne suppliers hain?", [str(N_SUP)], "data", []),
    ("Catalogue me kitne products hain?", [str(N_PROD)], "data", []),
    ("Surat me kitne customers hain?", [str(SURAT)], "data", []),
    ("Kitne wholesaler customers hain?", [str(WHOLESALERS)], "data", []),
    ("Polycab ke kitne products hain?", [str(POLY_PROD)], "data", []),
    # --- rankings ---
    ("Top customer kaun hai?", [TOPCUST], "data", []),
    ("Sabse zyada bikne wala product kaunsa hai?", [TOPPROD], "data", []),
    ("Sabse zyada revenue kis brand ka hai?", [TOPBRAND_REV], "data", []),
    ("Sabse zyada profit kis brand ne diya?", [TOPBRAND_PROFIT], "data", []),
    ("Sabse zyada purchase kis supplier se hua?", [TOPSUP], "data", []),
    # --- aggregations ---
    ("Total revenue kitna raha?", [inr(TOTAL_REV)], "data", []),
    ("Total profit kitna hua?", [inr(TOTAL_PROFIT)], "data", []),
    ("Kitne orders/sales hue total?", [str(N_SALES)], "data", []),
    # --- time-based ---
    ("2025 me total sales kitni hui?", [inr(YR2025_REV)], "data", []),
    ("Kaunsa mahina sabse best raha sales me?", [BEST_MONTH], "data", []),
    # --- payments ---
    ("Total outstanding kitna hai?", [inr(OUTSTANDING)], "data", []),
    ("Total overdue amount kitna hai?", [inr(OVERDUE)], "data", []),
    ("Sabse zyada outstanding kis customer ka hai?", [TOP_OUT_CUST], "data", []),
    # --- inventory ---
    ("Kitne items low stock me hain?", [str(LOWSTOCK)], "data", []),
    ("Kitne products out of stock hain?", [str(OUTOFSTOCK)], "data", []),
    # --- specific entity lookup ---
    (f"{SPEC_CUST} ne ab tak kitna maal khareeda?", [inr(SPEC_CUST_BUY)], "data", []),
    # --- intent: chat ---
    ("Tum kaun ho?", ["co-pilot"], "chat", []),
    ("Tum kya kya kar sakte ho?", [], "chat", []),
    ("Thank you", [], "chat", []),
    ("Namaste bhai", [], "chat", []),
    # --- intent: health ---
    ("Business ka status bata", [], "health", []),
    ("Aaj business kaisa chal raha hai?", [], "health", []),
    # --- GUARDRAILS: out-of-scope must route to chat, NOT hallucinate data ---
    ("Aaj mausam kaisa hai?", [], "chat", ["crore", "lakh"]),
    ("Mujhe ek joke sunao", [], "chat", ["crore", "lakh"]),
    ("Modi ji kaun hai?", [], "chat", ["crore", "lakh"]),
    ("Cricket ka score kya hai?", [], "chat", ["crore", "lakh"]),
    # --- robustness: typos / short ---
    ("sbse zyada profit kis brand ne diya", [TOPBRAND_PROFIT], "data", []),
    ("top custmer kaun hai", [TOPCUST], "data", []),
]

# deep context chains: (question, must[], must_not[])
CHAINS = [
    [
        ("Top customer kaun hai?", [TOPCUST], []),
        ("Uska city kya hai?", [TOPCUST_CITY], []),
        ("Usne sabse zyada profit kis brand me diya?", [], []),
        ("Uska phone number kya hai?", [], []),
    ],
    [
        ("Sabse zyada outstanding kis party ka hai?", [TOP_OUT_CUST], []),
        ("Uska phone number kya hai?", [], []),
        ("Uski credit limit kitni hai?", [], []),
    ],
    [
        ("Sabse zyada profit kis brand ne diya?", [TOPBRAND_PROFIT], []),
        ("Top customer kaun hai?", [TOPCUST], []),   # topic switch — must NOT confuse with brand
    ],
]


def check(ans, must, intent_exp, intent_got, must_not):
    # normalise commas so '1000' matches the answer's '1,000'
    a = (ans or "").lower().replace(",", "")
    p = []
    if intent_exp and intent_got != intent_exp:
        p.append(f"intent={intent_got}(exp {intent_exp})")
    for m in must:
        if m and m.lower().replace(",", "") not in a:
            p.append(f"missing '{m}'")
    for m in must_not:
        if m and m.lower().replace(",", "") in a:
            p.append(f"hallucinated '{m}'")
    return p


def main():
    passed = failed = 0
    fails = []
    print("=" * 72)
    print("SINGLE TESTS")
    print("=" * 72)
    for q, must, intent, mnot in TESTS:
        clear("t")
        r = ask(q, session_id="t")
        p = check(r["answer"], must, intent, r.get("intent"), mnot)
        ok = not p
        passed += ok
        failed += not ok
        print(f"[{'PASS' if ok else 'FAIL'}] {q}")
        if not ok:
            fails.append((q, r, p))
            print(f"        intent={r.get('intent')} sql={(r.get('sql') or '')[:70]}")
            print(f"        ANS: {r['answer'][:130]}")
            print(f"        WHY: {p}")

    print("\n" + "=" * 72)
    print("CONTEXT CHAINS")
    print("=" * 72)
    for ci, chain in enumerate(CHAINS, 1):
        sid = f"c{ci}"
        clear(sid)
        print(f"\n-- chain {ci} --")
        for q, must, mnot in chain:
            r = ask(q, session_id=sid)
            p = check(r["answer"], must, None, r.get("intent"), mnot)
            low = r["answer"].lower()
            if any(k in low for k in ["dikkat aa rahi", "pehli baar", "history nahi",
                                       "memory nahi", "koi history", "lack"]):
                p.append("FAILED/refused follow-up")
            ok = not p
            passed += ok
            failed += not ok
            print(f"  [{'PASS' if ok else 'FAIL'}] {q}  ->  {r['answer'][:90]}")
            if not ok:
                fails.append((q, r, p))
                print(f"         WHY: {p}")

    print("\n" + "=" * 72)
    print(f"RESULT: {passed} passed, {failed} failed, total {passed+failed}")
    print("=" * 72)
    if fails:
        print("\nFAILED SUMMARY:")
        for q, r, p in fails:
            print(f"  - {q}  |  {p}")


if __name__ == "__main__":
    main()
