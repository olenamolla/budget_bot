import os
import json
import base64
from datetime import datetime
import gspread
from google.oauth2.service_account import Credentials

GOOGLE_SHEET_ID = os.environ["GOOGLE_SHEET_ID"]

DEFAULT_BUDGET = {
    "food": 650,
    "transport": 8000,
    "dining out": 8000,
    "entertainment": 10000,
    "clothing": 15000,
    "health": 10000,
    "utilities": 8000,
    "subscriptions": 5000,
    "home": 5000,
    "other": 10000,
}

_sh = None


def _today() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def _money(amount) -> str:
    return f"{float(amount):,.0f}"


def _get_creds():
    scopes = [
        "https://spreadsheets.google.com/feeds",
        "https://www.googleapis.com/auth/drive",
    ]
    b64 = os.environ.get("GOOGLE_SERVICE_ACCOUNT_B64")
    if b64:
        info = json.loads(base64.b64decode(b64).decode())
        return Credentials.from_service_account_info(info, scopes=scopes)
    return Credentials.from_service_account_file("service_account.json", scopes=scopes)


def get_sheet():
    global _sh
    if _sh is None:
        gc = gspread.authorize(_get_creds())
        _sh = gc.open_by_key(GOOGLE_SHEET_ID)
    return _sh


def setup_sheets():
    sh = get_sheet()
    existing = {ws.title for ws in sh.worksheets()}

    if "Transactions" not in existing:
        ws = sh.add_worksheet("Transactions", 10000, 8)
        ws.append_row(["Date", "Amount", "Type", "Category", "Description", "User", "Month", "Year"])

    if "Budget" not in existing:
        ws = sh.add_worksheet("Budget", 100, 3)
        ws.append_row(["Category", "Allocated", "Updated"])
        for cat, amt in DEFAULT_BUDGET.items():
            ws.append_row([cat, amt, _today()])

    if "Recurring" not in existing:
        ws = sh.add_worksheet("Recurring", 200, 5)
        ws.append_row(["Name", "Amount", "Day", "Category", "Active"])

    if "Savings" not in existing:
        ws = sh.add_worksheet("Savings", 1000, 4)
        ws.append_row(["Date", "Change", "Balance", "Note"])
        ws.append_row([_today(), 0, 0, "Initial balance"])

    if "Cards" not in existing:
        ws = sh.add_worksheet("Cards", 50, 3)
        ws.append_row(["Card", "Balance", "Updated"])


# ─── TRANSACTIONS ─────────────────────────────────────────────────────────────

def add_transaction(date, amount, tx_type, category, description, user):
    ws = get_sheet().worksheet("Transactions")
    dt = datetime.strptime(date, "%Y-%m-%d")
    ws.append_row([
        date, float(amount), tx_type, category, description, user,
        dt.strftime("%Y-%m"), str(dt.year),
    ])


def get_transactions(period="month"):
    ws = get_sheet().worksheet("Transactions")
    rows = ws.get_all_records()
    now = datetime.now()

    if period == "today":
        return [r for r in rows if r["Date"] == _today()]
    if period == "month":
        m = now.strftime("%Y-%m")
        return [r for r in rows if str(r["Month"]) == m]
    if period == "year":
        return [r for r in rows if str(r["Year"]) == str(now.year)]
    return rows


# ─── BUDGET ───────────────────────────────────────────────────────────────────

def get_budget():
    ws = get_sheet().worksheet("Budget")
    return {r["Category"]: float(r["Allocated"]) for r in ws.get_all_records()}


def set_budget_item(category, amount):
    ws = get_sheet().worksheet("Budget")
    rows = ws.get_all_records()
    for i, r in enumerate(rows, start=2):
        if r["Category"].lower() == category.lower():
            ws.update(f"B{i}:C{i}", [[amount, _today()]])
            return
    ws.append_row([category, amount, _today()])


def delete_budget_item(category):
    ws = get_sheet().worksheet("Budget")
    rows = ws.get_all_records()
    for i, r in enumerate(rows, start=2):
        if r["Category"].lower() == category.lower():
            ws.delete_rows(i)
            return True
    return False


# ─── RECURRING ────────────────────────────────────────────────────────────────

def get_recurring():
    ws = get_sheet().worksheet("Recurring")
    return [r for r in ws.get_all_records() if str(r.get("Active", "")).upper() == "TRUE"]


def add_recurring(name, amount, day, category):
    ws = get_sheet().worksheet("Recurring")
    ws.append_row([name, float(amount), int(day), category, "TRUE"])


def delete_recurring(name):
    ws = get_sheet().worksheet("Recurring")
    rows = ws.get_all_records()
    for i, r in enumerate(rows, start=2):
        if r["Name"].lower() == name.lower():
            ws.update(f"E{i}", [["FALSE"]])
            return True
    return False


# ─── SAVINGS ──────────────────────────────────────────────────────────────────

def get_savings_balance():
    ws = get_sheet().worksheet("Savings")
    rows = ws.get_all_records()
    return float(rows[-1]["Balance"]) if rows else 0.0


def get_savings_log(limit=5):
    ws = get_sheet().worksheet("Savings")
    rows = ws.get_all_records()
    return [r for r in rows if float(r.get("Change", 0)) != 0][-limit:]


def update_savings(change, note):
    ws = get_sheet().worksheet("Savings")
    rows = ws.get_all_records()
    current = float(rows[-1]["Balance"]) if rows else 0.0
    new_balance = current + change
    ws.append_row([_today(), change, new_balance, note])
    return new_balance


# ─── CARDS ────────────────────────────────────────────────────────────────────

def get_cards():
    ws = get_sheet().worksheet("Cards")
    return ws.get_all_records()


def upsert_card(name, balance):
    ws = get_sheet().worksheet("Cards")
    rows = ws.get_all_records()
    for i, r in enumerate(rows, start=2):
        if r["Card"].lower() == name.lower():
            ws.update(f"B{i}:C{i}", [[float(balance), _today()]])
            return
    ws.append_row([name, float(balance), _today()])
