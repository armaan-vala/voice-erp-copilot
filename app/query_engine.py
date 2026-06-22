"""
Business Query Engine for the ERP voice co-pilot.

Flow:
  1. PLAN: one LLM call decides intent ('data' vs 'chat') and, for data
     questions, writes a single read-only SQL SELECT.
  2. For 'data': validate (SELECT-only), run it (with one self-correction retry).
  3. ANSWER: turn the rows into a short, consistent Hinglish business answer.
  For 'chat' (greetings / "tum kaun ho" / thanks / help): reply directly, no SQL.
"""

import re

from app.database import run_query
from app.llm import chat, chat_json, chat_stream
from app.memory import add_turn, extract_entities, history_as_text, set_entities
from app.schema_context import SCHEMA_CONTEXT

# --- assistant identity (used for chit-chat / meta questions) ---
IDENTITY = (
    "You are 'Vyapaar Co-Pilot', a voice business assistant for a B2B electrical "
    "wire & cable distributor. You answer business questions (sales, profit, customers, "
    "stock, payments, suppliers) from the company database, like a smart business analyst."
)

# --- one consistent answer style, used everywhere ---
STYLE = (
    "STYLE RULES (follow strictly):\n"
    "- Reply ONLY in Hinglish using ROMAN/Latin script (e.g. 'aaj ki sales'), NEVER Devanagari.\n"
    "- Tone: professional, warm, concise — like a sharp analyst. NO slang like 'arre bhai'.\n"
    "- Keep it 1-3 short sentences.\n"
    "- MONEY (revenue, profit, cost, price, amount, outstanding) => use ₹ with lakh/crore.\n"
    "- COUNTS / quantities (number of orders, customers, items, products, suppliers, stock units)"
    " => plain exact integer, NO ₹, NO lakh/crore. e.g. 25000 orders = '25,000 orders' (NOT '₹25 lakh').\n"
    "- Never invent numbers; use only the data given."
)

# Block anything that can mutate the DB
_FORBIDDEN = re.compile(
    r"\b(insert|update|delete|drop|alter|create|replace|truncate|attach|pragma)\b", re.I
)


def _is_safe_select(sql: str) -> bool:
    s = sql.strip().strip(";").lower()
    if not s.startswith("select") and not s.startswith("with"):
        return False
    if _FORBIDDEN.search(s):
        return False
    if ";" in sql.strip().rstrip(";"):  # no multiple statements
        return False
    return True


def generate_plan(question: str, context: str = "", error_feedback: str = "") -> dict:
    """One LLM call -> {intent, sql, reply, explanation}.

    intent == 'data' -> sql holds a SQLite SELECT.
    intent == 'chat' -> reply holds a short conversational answer (no DB).
    """
    ctx_block = ""
    if context:
        ctx_block = (
            "\n\nRECENT CONVERSATION (you DO have this history — USE it; NEVER reply that you"
            " lack memory/history. Resolve references like 'usne','uska','us party','wahi','inme se',"
            " 'same' from this, preferring the *_id entity for an exact match):\n" + context
        )
    fix_block = ""
    if error_feedback:
        fix_block = "\n\nYour previous SQL FAILED. Fix it:\n" + error_feedback

    system = (
        IDENTITY
        + "\n\n" + SCHEMA_CONTEXT
        + ctx_block
        + fix_block
        + "\n\nDecide the intent of the user's message:\n"
        "- 'health' = overall business status/health/summary ('business kaisa chal raha hai',"
        " 'business ka status/health bata', 'aaj ka business', 'overall summary', 'report do').\n"
        "- 'data' = a SPECIFIC database question (sales, profit, revenue, customers, stock,"
        " payments, suppliers, rankings, counts, trends...). A follow-up asking for an ATTRIBUTE"
        " (phone, city, GST, credit limit, rating, type, address) of a previously-mentioned"
        " customer/supplier is ALSO 'data' — look it up using the KNOWN ENTITIES *_id. NEVER route"
        " such a follow-up to 'chat' and NEVER say you lack history.\n"
        "- 'chat' = greetings, 'tum kaun ho / aapka naam', thanks, help/what-can-you-do,"
        " or anything NOT in the database (weather, jokes, general knowledge).\n"
        "For 'data': write a single SQLite SELECT in `sql`.\n"
        "For 'chat': write a short friendly reply in `reply` (Roman Hinglish) and leave `sql` empty.\n"
        "For 'health': leave sql and reply empty (handled separately).\n"
        + STYLE
        + '\n\nReturn ONLY JSON: {"intent":"health|data|chat","sql":"","reply":"","explanation":""}.'
    )
    out = chat_json([{"role": "system", "content": system}, {"role": "user", "content": question}])
    return {
        "intent": (out.get("intent") or "data").strip().lower(),
        "sql": (out.get("sql") or "").strip(),
        "reply": (out.get("reply") or "").strip(),
        "explanation": out.get("explanation", ""),
    }


def _inr(n) -> str:
    """Format a rupee amount in Indian lakh/crore."""
    n = float(n)
    if abs(n) >= 1e7:
        return f"{n / 1e7:.2f} crore"
    if abs(n) >= 1e5:
        return f"{n / 1e5:.2f} lakh"
    return f"{n:,.0f}"


def _money_hints(obj) -> dict:
    """Walk a dict/list and pre-compute lakh/crore for every large number,
    so the LLM never does the (error-prone) conversion itself."""
    hints: dict = {}

    def walk(x):
        if isinstance(x, dict):
            for v in x.values():
                walk(v)
        elif isinstance(x, (list, tuple)):
            for v in x:
                walk(v)
        elif isinstance(x, (int, float)) and not isinstance(x, bool) and abs(x) >= 1e5:
            hints[x] = "₹" + _inr(x)

    walk(obj)
    return hints


def _summarize_messages(question: str, rows: list[dict]) -> list[dict]:
    total = len(rows)
    preview = rows[:50]
    hints = _money_hints(preview)
    hint_txt = ""
    if hints:
        hint_txt = (
            "\n\nCURRENCY: use EXACTLY these conversions, do NOT compute your own "
            "lakh/crore (raw number -> text):\n" + str(hints)
        )
    return [
        {
            "role": "system",
            "content": (
                IDENTITY
                + "\nAnswer the user's question using ONLY the data rows provided.\n"
                + f"\nIMPORTANT: {total} row(s) match the query"
                + (" (only first 50 shown as sample)." if total > 50 else ".")
                + " If asked 'how many/kitne', the count is "
                + f"{total}. NEVER infer counts or totals from the sample size.\n"
                + STYLE
                + "\nIf rows are empty, politely say data nahi mila — do NOT ramble."
            ),
        },
        {"role": "user", "content": f"Question: {question}\n\nData rows (JSON): {preview}{hint_txt}"},
    ]


def summarize(question: str, rows: list[dict]) -> str:
    """Turn query rows into a consistent Hinglish answer (non-streaming)."""
    return chat(_summarize_messages(question, rows), temperature=0.2)


def _phrase_health(data: dict) -> str:
    """Turn a business-health snapshot dict into a crisp Hinglish summary."""
    if data.get("error"):
        return "Abhi business data available nahi hai."
    return chat(_health_messages(data), temperature=0.2)


def _health_messages(data: dict) -> list[dict]:
    hints = _money_hints(data)
    hint_txt = ""
    if hints:
        hint_txt = (
            "\n\nCURRENCY: use EXACTLY these conversions, do NOT compute your own:\n" + str(hints)
        )
    return [
        {
            "role": "system",
            "content": (
                IDENTITY
                + "\nUser ne business ka overall status maanga hai. Niche diye snapshot se ek "
                "crisp health summary do. Order: is mahine ki sales (+growth same-period vs pichhla "
                "mahina), profit, top product, top customer, pending/outstanding (overdue alag se), "
                "low-stock items, aur ek line 'Overall Health' (Good/Average/Needs attention) "
                "growth+outstanding+stock dekh ke. Note: mahina abhi chal raha hai (month-to-date).\n"
                + STYLE
                + "\nThoda point-wise / readable rakho (5-6 short lines), zyada lamba nahi."
            ),
        },
        {"role": "user", "content": f"Snapshot (JSON): {data}{hint_txt}"},
    ]


def _try_run(sql: str) -> tuple[list[dict] | None, str | None]:
    """Run SQL if safe. Returns (rows, error_message)."""
    if not _is_safe_select(sql):
        return None, "generated text is not a safe single SELECT query"
    try:
        return run_query(sql), None
    except Exception as e:  # noqa: BLE001
        return None, str(e)


def ask_stream(question: str, session_id: str = "default"):
    """Generator version of the pipeline — yields agent-step events for a live UI.

    Event shapes (each a dict with 'type'):
      {"type":"intent","intent":...}            -> routing decided
      {"type":"step","label":"..."}             -> human-readable progress line
      {"type":"sql","sql":"..."}                -> the query being run (full-agent-steps mode)
      {"type":"answer","text":"..."}            -> final answer text
      {"type":"done","result":{...}}            -> full result dict (same as ask() returns)
    The final yielded event is always 'done'.
    """
    context = history_as_text(session_id)
    yield {"type": "step", "label": "Samajh raha hoon..."}
    plan = generate_plan(question, context=context)
    yield {"type": "intent", "intent": plan["intent"]}

    # --- business health ---
    if plan["intent"] == "health":
        yield {"type": "step", "label": "Business ka pura snapshot nikal raha hoon..."}
        from app.business_health import snapshot
        data = snapshot()
        if data.get("error"):
            ans = "Abhi business data available nahi hai."
            yield {"type": "answer", "text": ans}
        else:
            ans = ""
            for tok in chat_stream(_health_messages(data)):
                ans += tok
                yield {"type": "token", "text": tok}
            yield {"type": "answer", "text": ans}
        add_turn(session_id, question, ans, "")
        yield {"type": "done", "result": {
            "question": question, "intent": "health", "sql": "",
            "row_count": 0, "rows": [], "answer": ans, "health": data, "error": None}}
        return

    # --- chit-chat / meta ---
    if plan["intent"] == "chat":
        ans = plan["reply"] or "Ji bataiye, main aapke business ke baare me kya help karu?"
        add_turn(session_id, question, ans, "")
        yield {"type": "answer", "text": ans}
        yield {"type": "done", "result": {
            "question": question, "intent": "chat", "sql": "",
            "row_count": 0, "rows": [], "answer": ans, "error": None}}
        return

    # --- data question ---
    sql = plan["sql"]
    yield {"type": "sql", "sql": sql}
    yield {"type": "step", "label": "Data nikal raha hoon..."}
    rows, err = _try_run(sql)

    if err is not None:                       # one self-correction retry
        yield {"type": "step", "label": "Query theek kar raha hoon..."}
        plan2 = generate_plan(question, context=context, error_feedback=f"SQL: {sql}\nError: {err}")
        if plan2["sql"] and plan2["sql"] != sql:
            sql = plan2["sql"]
            yield {"type": "sql", "sql": sql}
            rows, err = _try_run(sql)
            plan["explanation"] = plan2.get("explanation", plan["explanation"])

    if err is not None:
        ans = "Is sawaal ka jawab nikalne me dikkat aa rahi hai. Thoda alag tarike se poochho."
        add_turn(session_id, question, ans, sql)
        yield {"type": "answer", "text": ans}
        yield {"type": "done", "result": {
            "question": question, "intent": "data", "sql": sql,
            "row_count": 0, "rows": [], "answer": ans, "error": err}}
        return

    yield {"type": "step", "label": "Jawab tayaar kar raha hoon..."}
    answer = ""
    for tok in chat_stream(_summarize_messages(question, rows)):
        answer += tok
        yield {"type": "token", "text": tok}
    set_entities(session_id, extract_entities(rows))
    add_turn(session_id, question, answer, sql)
    yield {"type": "answer", "text": answer}
    yield {"type": "done", "result": {
        "question": question, "intent": "data", "sql": sql,
        "explanation": plan["explanation"], "row_count": len(rows),
        "rows": rows[:100], "answer": answer, "error": None}}


def ask(question: str, session_id: str = "default") -> dict:
    """Non-streaming pipeline — drains ask_stream() and returns the final result dict."""
    result = {}
    for ev in ask_stream(question, session_id):
        if ev["type"] == "done":
            result = ev["result"]
    return result
