"""
Autonomous end-to-end test harness for the ERP co-pilot.

Data (erp.db) = source of truth. For each question we compute the correct
answer with raw SQL, run the question through the real ask() pipeline, and
assert the user-facing answer contains the right value/entity (and intent).

Run:  PYTHONIOENCODING=utf-8 python scripts/run_tests.py
"""

import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.query_engine import ask          # noqa: E402
from app.memory import clear              # noqa: E402

DB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "erp.db")
_con = sqlite3.connect(DB)


def q1(sql):
    cur = _con.execute(sql)
    row = cur.fetchone()
    return row[0] if row else None


def inr(n):
    n = float(n)
    if abs(n) >= 1e7:
        return f"{n/1e7:.2f} crore"
    if abs(n) >= 1e5:
        return f"{n/1e5:.2f} lakh"
    return f"{n:,.0f}"


# ---------- ground truth ----------
N_CUST = q1("SELECT COUNT(*) FROM customers")
N_SUP = q1("SELECT COUNT(*) FROM suppliers")
N_PROD = q1("SELECT COUNT(*) FROM products")
SURAT = q1("SELECT COUNT(*) FROM customers WHERE City='Surat'")
LOWSTOCK = q1("SELECT COUNT(*) FROM v_low_stock")  # canonical: low + out = items needing reorder
TOPCUST = q1("SELECT Customer_Name FROM (SELECT Customer_ID, MAX(Customer_Name) Customer_Name, SUM(Revenue) r FROM v_sales_enriched GROUP BY Customer_ID ORDER BY r DESC LIMIT 1)")
TOPPROD = q1("SELECT name FROM (SELECT p.Product_Name name, SUM(s.Revenue) r FROM sales s JOIN products p ON p.Product_ID=s.Product_ID GROUP BY s.Product_ID ORDER BY r DESC LIMIT 1)")
TOPPROD_REV = q1("SELECT r FROM (SELECT SUM(s.Revenue) r FROM sales s GROUP BY s.Product_ID ORDER BY r DESC LIMIT 1)")
TOPBRAND_PROFIT = q1("SELECT Brand FROM v_sales_enriched GROUP BY Brand ORDER BY SUM(Profit) DESC LIMIT 1")
OUTSTANDING = q1("SELECT SUM(Outstanding) FROM v_outstanding")
TOP_OUT_CUST = q1("SELECT Customer_Name FROM (SELECT MAX(Customer_Name) Customer_Name, SUM(Outstanding) s FROM v_outstanding GROUP BY Customer_ID ORDER BY s DESC LIMIT 1)")
# city of the actual top revenue customer (for follow-up 'uska city' — must be ONE city, not multiple)
TOPCUST_CITY = q1("SELECT City FROM (SELECT MAX(City) City, SUM(Revenue) r FROM v_sales_enriched GROUP BY Customer_ID ORDER BY r DESC LIMIT 1)")
TOPSUP = q1("SELECT name FROM (SELECT MAX(s.Supplier_Name) name, SUM(p.Cost) c FROM purchases p JOIN suppliers s ON s.Supplier_ID=p.Supplier_ID GROUP BY p.Supplier_ID ORDER BY c DESC LIMIT 1)")

# single-tests: (question, [must_contain...], intent or None)
TESTS = [
    # counts
    ("Total kitne customers hain?", [str(N_CUST)], "data"),
    ("Humare paas kitne suppliers hain?", [str(N_SUP)], "data"),
    ("Kitne products hain catalogue me?", [str(N_PROD)], "data"),
    ("Surat me kitne customers hain?", [str(SURAT)], "data"),
    # rankings
    ("Top customer kaun hai revenue ke hisaab se?", [TOPCUST], "data"),
    ("Sabse zyada revenue wala product kaunsa hai?", [TOPPROD], "data"),
    ("Sabse zyada profit kis brand ne diya?", [TOPBRAND_PROFIT], "data"),
    ("Sabse zyada purchase kis supplier se hua?", [TOPSUP], "data"),
    # payments
    ("Total outstanding payment kitna hai?", [inr(OUTSTANDING)], "data"),
    ("Sabse zyada outstanding kis customer ka hai?", [TOP_OUT_CUST], "data"),
    # inventory
    ("Kitne items low stock me hain?", [str(LOWSTOCK)], "data"),
    # currency correctness (the bug we fixed)
    ("Sabse zyada revenue wale product ka revenue kitna hai?", [inr(TOPPROD_REV)], "data"),
    # intent: chat
    ("Tum kaun ho?", ["co-pilot"], "chat"),
    ("Thank you bhai", [], "chat"),
    ("Namaste", [], "chat"),
    # intent: health
    ("Business ka status bata", ["health", "sales"], "health"),  # loose; checked via intent
    # edge: nonexistent
    ("ZZZ Nonexistent Company ka outstanding kitna hai?", [], "data"),
]

# other cities the top-customer NAME maps to (must NOT appear in 'uska city' answer)
TOPCUST_OTHER_CITIES = [
    r[0] for r in _con.execute(
        "SELECT DISTINCT City FROM customers WHERE Customer_Name=?", (TOPCUST,)
    ).fetchall() if r[0] != TOPCUST_CITY
]

# follow-up chains: list of (question, must_contain[], must_not[]) in one session
CHAINS = [
    [
        ("Top customer kaun hai?", [TOPCUST], []),
        ("Uska city kya hai?", [TOPCUST_CITY], TOPCUST_OTHER_CITIES),   # exact, no ambiguity
        ("Usne humse sabse zyada profit kis brand me diya?", [], []),
    ],
    [
        ("Sabse zyada outstanding kis party ka hai?", [TOP_OUT_CUST], []),
        ("Us party ka phone number kya hai?", [], []),
    ],
]


def check(ans, must, intent_exp, intent_got, must_not=None):
    a = (ans or "").lower()
    problems = []
    if intent_exp and intent_got != intent_exp:
        problems.append(f"intent={intent_got} (exp {intent_exp})")
    for m in must:
        if m and m.lower() not in a:
            problems.append(f"missing '{m}'")
    for m in (must_not or []):
        if m and m.lower() in a:
            problems.append(f"should NOT contain '{m}' (ambiguous)")
    return problems


def main():
    passed = failed = 0
    print("=" * 70)
    print("SINGLE TESTS")
    print("=" * 70)
    for i, (q, must, intent) in enumerate(TESTS, 1):
        clear("t")
        r = ask(q, session_id="t")
        probs = check(r["answer"], must, intent, r.get("intent"))
        ok = not probs
        passed += ok
        failed += not ok
        flag = "PASS" if ok else "FAIL"
        print(f"[{flag}] {q}")
        if not ok:
            print(f"        SQL: {(r.get('sql') or '')[:90]}")
            print(f"        ANS: {r['answer'][:140]}")
            print(f"        WHY: {probs}")

    print("\n" + "=" * 70)
    print("FOLLOW-UP CHAINS (memory)")
    print("=" * 70)
    for ci, chain in enumerate(CHAINS, 1):
        sid = f"chain{ci}"
        clear(sid)
        print(f"\n-- chain {ci} --")
        for q, must, must_not in chain:
            r = ask(q, session_id=sid)
            probs = check(r["answer"], must, None, r.get("intent"), must_not)
            # for follow-ups, also flag the generic failure message
            if "dikkat aa rahi hai" in r["answer"].lower() or "data nahi mila" in r["answer"].lower():
                probs.append("FAILED to answer follow-up")
            ok = not probs
            passed += ok
            failed += not ok
            flag = "PASS" if ok else "FAIL"
            print(f"  [{flag}] {q}")
            print(f"         -> {r['answer'][:130]}")
            if not ok:
                print(f"         SQL: {(r.get('sql') or '')[:90]}  WHY: {probs}")

    print("\n" + "=" * 70)
    print(f"RESULT:  {passed} passed,  {failed} failed,  total {passed+failed}")
    print("=" * 70)


if __name__ == "__main__":
    main()
