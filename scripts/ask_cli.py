"""
Quick terminal tester for the query engine (no web server needed).

Usage:
    python scripts/ask_cli.py "Top 5 customers bata"
    python scripts/ask_cli.py            # interactive loop
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.query_engine import ask  # noqa: E402


def show(q: str):
    res = ask(q)
    print("\n" + "=" * 60)
    print("Q :", q)
    print("SQL:", res.get("sql"))
    if res.get("error"):
        print("ERR:", res["error"])
    print("\nANSWER:\n" + res.get("answer", ""))
    print("=" * 60)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        show(" ".join(sys.argv[1:]))
    else:
        print("ERP Co-Pilot CLI — type a question (or 'exit')")
        while True:
            try:
                q = input("\n> ").strip()
            except (EOFError, KeyboardInterrupt):
                break
            if q.lower() in {"exit", "quit", "q"}:
                break
            if q:
                show(q)
