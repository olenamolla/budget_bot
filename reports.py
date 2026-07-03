from datetime import datetime

from sheets import (
    _money,
    get_transactions,
    get_recurring,
    get_savings_balance,
    get_budget,
)


def report_today() -> str:
    rows = get_transactions("today")
    now = datetime.now()
    due_today = [r for r in get_recurring() if int(r["Day"]) == now.day]

    lines = [f"📅 *Today — {now.strftime('%B %d, %Y')}*\n"]

    if rows:
        income = sum(float(r["Amount"]) for r in rows if r["Type"] == "income")
        expenses = sum(float(r["Amount"]) for r in rows if r["Type"] == "expense")
        if income:
            lines.append(f"💚 Income: `{_money(income)}`")
        if expenses:
            lines.append(f"🔴 Spent: `{_money(expenses)}`")
        lines.append("\n*Transactions:*")
        for r in rows:
            icon = "💚" if r["Type"] == "income" else "🔴"
            lines.append(f"  {icon} {r['Description']} — `{_money(r['Amount'])}` _{r['User']}_")
    else:
        lines.append("No transactions yet today.")

    if due_today:
        lines.append("\n*Recurring payments due today:*")
        for r in due_today:
            lines.append(f"  📌 {r['Name']} — `{_money(r['Amount'])}`")

    return "\n".join(lines)


def report_month() -> str:
    now = datetime.now()
    rows = get_transactions("month")
    budget = get_budget()

    income = sum(float(r["Amount"]) for r in rows if r["Type"] == "income")
    expenses = sum(float(r["Amount"]) for r in rows if r["Type"] == "expense")
    balance = income - expenses

    lines = [f"📊 *{now.strftime('%B %Y')} Report*\n"]
    lines.append(f"💚 Income: `{_money(income)}`")
    lines.append(f"🔴 Spent: `{_money(expenses)}`")

    if balance < 0:
        savings = get_savings_balance()
        lines.append(f"🚨 Balance: `-{_money(abs(balance))}` DEFICIT")
        lines.append(f"💰 Savings available: `{_money(savings)}`")
        if savings >= abs(balance):
            lines.append(f"_Tip: `/use_savings {int(abs(balance))} cover deficit`_")
    else:
        lines.append(f"✅ Balance: `+{_money(balance)}`")

    by_cat: dict[str, float] = {}
    for r in rows:
        if r["Type"] == "expense":
            by_cat[r["Category"]] = by_cat.get(r["Category"], 0) + float(r["Amount"])

    if by_cat:
        lines.append("\n*Budget vs Spent:*")
        for cat, spent in sorted(by_cat.items(), key=lambda x: -x[1]):
            alloc = budget.get(cat)
            if alloc:
                pct = spent / alloc * 100
                filled = min(int(pct / 10), 10)
                bar = f"{'█' * filled}{'░' * (10 - filled)} {pct:.0f}%"
                flag = " 🚨" if pct >= 100 else (" ⚠️" if pct >= 80 else "")
                lines.append(f"  *{cat}*: `{_money(spent)}` / `{_money(alloc)}`{flag}")
                lines.append(f"    {bar}")
            else:
                lines.append(f"  *{cat}*: `{_money(spent)}`")

    by_user: dict[str, float] = {}
    for r in rows:
        if r["Type"] == "expense":
            by_user[r["User"]] = by_user.get(r["User"], 0) + float(r["Amount"])
    if by_user:
        lines.append("\n*By person:*")
        for user, spent in sorted(by_user.items(), key=lambda x: -x[1]):
            lines.append(f"  👤 {user}: `{_money(spent)}`")

    recurring = get_recurring()
    if recurring:
        lines.append("\n*Recurring this month:*")
        total_r = sum(float(r["Amount"]) for r in recurring)
        for r in sorted(recurring, key=lambda x: int(x["Day"])):
            icon = "✅" if now.day > int(r["Day"]) else "📌"
            lines.append(f"  {icon} {r['Name']}: `{_money(r['Amount'])}` (day {r['Day']})")
        lines.append(f"  _Total: `{_money(total_r)}`_")

    return "\n".join(lines)


def report_year() -> str:
    now = datetime.now()
    rows = get_transactions("year")

    income = sum(float(r["Amount"]) for r in rows if r["Type"] == "income")
    expenses = sum(float(r["Amount"]) for r in rows if r["Type"] == "expense")
    balance = income - expenses

    lines = [f"📈 *{now.year} Summary*\n"]
    lines.append(f"💚 Total income: `{_money(income)}`")
    lines.append(f"🔴 Total spent: `{_money(expenses)}`")
    icon = "✅" if balance >= 0 else "🚨"
    sign = "+" if balance >= 0 else ""
    lines.append(f"{icon} Net: `{sign}{_money(balance)}`")

    by_month: dict[str, dict] = {}
    for r in rows:
        m = str(r["Month"])
        if m not in by_month:
            by_month[m] = {"income": 0.0, "expense": 0.0}
        if r["Type"] == "income":
            by_month[m]["income"] += float(r["Amount"])
        else:
            by_month[m]["expense"] += float(r["Amount"])

    if by_month:
        lines.append("\n*Month by month:*")
        for m in sorted(by_month):
            d = by_month[m]
            flag = "✅" if d["income"] >= d["expense"] else "🔴"
            try:
                label = datetime.strptime(m, "%Y-%m").strftime("%b")
            except ValueError:
                label = m
            lines.append(f"  {flag} {label}: in `{_money(d['income'])}` / out `{_money(d['expense'])}`")

    return "\n".join(lines)


def budget_alert(category: str, new_amount: float) -> str | None:
    budget = get_budget()
    if category not in budget:
        return None
    rows = get_transactions("month")
    spent = sum(
        float(r["Amount"]) for r in rows
        if r["Category"] == category and r["Type"] == "expense"
    )
    spent += new_amount
    limit = budget[category]
    pct = spent / limit * 100
    if pct >= 100:
        return f"🚨 *Over budget!* {category}: `{_money(spent)}` / `{_money(limit)}` ({pct:.0f}%)"
    if pct >= 80:
        return (
            f"⚠️ *Heads up!* {category}: `{_money(spent)}` / `{_money(limit)}` ({pct:.0f}%)"
            f" — `{_money(limit - spent)}` left"
        )
    return None
