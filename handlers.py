import os
import logging
from datetime import datetime, timedelta
from telegram import Update
from telegram.ext import ContextTypes

from sheets import (
    _money,
    add_transaction, get_transactions,
    get_budget, set_budget_item, delete_budget_item,
    get_recurring, add_recurring, delete_recurring,
    get_savings_balance, get_savings_log, update_savings,
    get_cards, upsert_card,
)
from claude_parser import parse_message
from reports import report_today, report_month, report_year, budget_alert

logger = logging.getLogger(__name__)

ALLOWED_USERS = [int(x) for x in os.environ.get("ALLOWED_USERS", "").split(",") if x]


def allowed(update: Update) -> bool:
    if not ALLOWED_USERS:
        return True
    return update.effective_user.id in ALLOWED_USERS


# ─── GENERAL ──────────────────────────────────────────────────────────────────

async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not allowed(update):
        return
    await update.message.reply_text(
        "👋 *Family Budget Bot*\n\n"
        "Type expenses or income in plain text:\n"
        "• `coffee 300`\n"
        "• `groceries 3200 yesterday`\n"
        "• `salary 150000`\n"
        "• `taxi to airport 800 last friday`\n\n"
        "*Reports:*\n"
        "/today — today's transactions\n"
        "/month — this month's full report\n"
        "/year — yearly summary\n\n"
        "*Budget:*\n"
        "/budget — spending vs budget\n"
        "/set\\_budget food 25000\n\n"
        "*Recurring payments:*\n"
        "/payments — list all\n"
        "/add\\_payment Netflix 999 15 subscriptions\n"
        "/del\\_payment Netflix\n\n"
        "*Savings:*\n"
        "/savings — balance and history\n"
        "/save 5000 bonus\n"
        "/use\\_savings 3000 covered rent\n\n"
        "*Credit cards:*\n"
        "/cards — balances\n"
        "/add\\_card Visa 45000",
        parse_mode="Markdown",
    )


# ─── REPORTS ──────────────────────────────────────────────────────────────────

async def cmd_today(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not allowed(update):
        return
    await update.message.reply_text(report_today(), parse_mode="Markdown")


async def cmd_month(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not allowed(update):
        return
    await update.message.reply_text(report_month(), parse_mode="Markdown")


async def cmd_year(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not allowed(update):
        return
    await update.message.reply_text(report_year(), parse_mode="Markdown")


# ─── BUDGET ───────────────────────────────────────────────────────────────────

async def cmd_budget(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not allowed(update):
        return
    budget = get_budget()
    rows = get_transactions("month")

    by_cat: dict[str, float] = {}
    for r in rows:
        if r["Type"] == "expense":
            by_cat[r["Category"]] = by_cat.get(r["Category"], 0) + float(r["Amount"])

    lines = [f"💼 *Budget — {datetime.now().strftime('%B %Y')}*\n"]
    for cat, alloc in budget.items():
        spent = by_cat.get(cat, 0)
        pct = spent / alloc * 100 if alloc else 0
        icon = "🚨" if pct >= 100 else ("⚠️" if pct >= 80 else "✅")
        lines.append(f"{icon} *{cat}*: `{_money(spent)}` / `{_money(alloc)}` ({pct:.0f}%)")

    lines.append("\nChange: `/set_budget food 25000` — Remove: `/del_budget dining out`")
    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


async def cmd_set_budget(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not allowed(update):
        return
    args = context.args
    if len(args) < 2:
        await update.message.reply_text("Usage: `/set_budget food 25000`", parse_mode="Markdown")
        return
    try:
        amount = float(args[-1].replace(",", ""))
        category = " ".join(args[:-1]).lower()
    except ValueError:
        await update.message.reply_text("Amount must be a number.", parse_mode="Markdown")
        return
    set_budget_item(category, amount)
    await update.message.reply_text(
        f"✅ Budget for *{category}*: `{_money(amount)}`", parse_mode="Markdown"
    )


async def cmd_del_budget(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not allowed(update):
        return
    if not context.args:
        await update.message.reply_text("Usage: `/del_budget dining out`", parse_mode="Markdown")
        return
    category = " ".join(context.args).lower()
    if delete_budget_item(category):
        await update.message.reply_text(f"✅ Removed budget category *{category}*", parse_mode="Markdown")
    else:
        await update.message.reply_text(f"❌ Category '{category}' not found", parse_mode="Markdown")


# ─── RECURRING PAYMENTS ───────────────────────────────────────────────────────

async def cmd_payments(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not allowed(update):
        return
    recurring = get_recurring()
    if not recurring:
        await update.message.reply_text(
            "No recurring payments yet.\n\n"
            "Add one:\n`/add_payment Netflix 999 15 subscriptions`",
            parse_mode="Markdown",
        )
        return

    now = datetime.now()
    lines = ["📌 *Recurring Payments*\n"]
    for r in sorted(recurring, key=lambda x: int(x.get("Day", 0))):
        day = int(r["Day"])
        if day >= now.day:
            days_left = day - now.day
        else:
            next_month = (now.replace(day=1) + timedelta(days=32)).replace(day=1)
            days_left = (next_month.replace(day=day) - now).days
        soon = " ⏰" if 0 <= days_left <= 3 else ""
        lines.append(f"  *{r['Name']}* — `{_money(r['Amount'])}` on day {day} [{r['Category']}]{soon}")

    total = sum(float(r["Amount"]) for r in recurring)
    lines.append(f"\nTotal/month: `{_money(total)}`")
    lines.append("\nAdd: `/add_payment Netflix 999 15 subscriptions`")
    lines.append("Remove: `/del_payment Netflix`")
    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


async def cmd_add_payment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not allowed(update):
        return
    args = context.args
    # /add_payment <name> <amount> <day> [category]
    if len(args) < 3:
        await update.message.reply_text(
            "Usage: `/add_payment <name> <amount> <day> [category]`\n"
            "Example: `/add_payment Netflix 999 15 subscriptions`",
            parse_mode="Markdown",
        )
        return
    name = args[0]
    try:
        amount = float(args[1].replace(",", ""))
        day = int(args[2])
        if not 1 <= day <= 31:
            raise ValueError
    except ValueError:
        await update.message.reply_text(
            "Amount must be a number and day must be 1–31.", parse_mode="Markdown"
        )
        return
    category = args[3].lower() if len(args) > 3 else "subscriptions"
    add_recurring(name, amount, day, category)
    await update.message.reply_text(
        f"✅ *{name}* — `{_money(amount)}` on day {day} every month",
        parse_mode="Markdown",
    )


async def cmd_del_payment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not allowed(update):
        return
    if not context.args:
        await update.message.reply_text("Usage: `/del_payment Netflix`", parse_mode="Markdown")
        return
    name = " ".join(context.args)
    if delete_recurring(name):
        await update.message.reply_text(f"✅ Removed *{name}*", parse_mode="Markdown")
    else:
        await update.message.reply_text(f"❌ Not found: {name}", parse_mode="Markdown")


# ─── SAVINGS ──────────────────────────────────────────────────────────────────

async def cmd_savings(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not allowed(update):
        return
    balance = get_savings_balance()
    log = get_savings_log()

    lines = [f"💰 *Savings*\n\nBalance: `{_money(balance)}`\n"]
    if log:
        lines.append("*Recent activity:*")
        for r in log:
            change = float(r["Change"])
            sign = "+" if change > 0 else ""
            lines.append(f"  {r['Date']}: `{sign}{_money(change)}` — {r['Note']}")

    lines.append("\nAdd: `/save 5000 bonus`")
    lines.append("Use: `/use_savings 3000 covered rent deficit`")
    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


async def cmd_save(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not allowed(update):
        return
    args = context.args
    if not args:
        await update.message.reply_text("Usage: `/save 5000 note`", parse_mode="Markdown")
        return
    try:
        amount = float(args[0].replace(",", ""))
    except ValueError:
        await update.message.reply_text("Amount must be a number.", parse_mode="Markdown")
        return
    note = " ".join(args[1:]) if len(args) > 1 else "Saved"
    new_balance = update_savings(amount, note)
    await update.message.reply_text(
        f"💰 Added `{_money(amount)}` to savings\nNew balance: `{_money(new_balance)}`",
        parse_mode="Markdown",
    )


async def cmd_use_savings(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not allowed(update):
        return
    args = context.args
    if not args:
        await update.message.reply_text("Usage: `/use_savings 3000 reason`", parse_mode="Markdown")
        return
    try:
        amount = float(args[0].replace(",", ""))
    except ValueError:
        await update.message.reply_text("Amount must be a number.", parse_mode="Markdown")
        return
    current = get_savings_balance()
    if amount > current:
        await update.message.reply_text(
            f"⚠️ Only `{_money(current)}` in savings — not enough to withdraw `{_money(amount)}`.",
            parse_mode="Markdown",
        )
        return
    note = " ".join(args[1:]) if len(args) > 1 else "Withdrawn"
    new_balance = update_savings(-amount, note)
    await update.message.reply_text(
        f"💸 Used `{_money(amount)}` from savings\nRemaining: `{_money(new_balance)}`",
        parse_mode="Markdown",
    )


# ─── CREDIT CARDS ─────────────────────────────────────────────────────────────

async def cmd_cards(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not allowed(update):
        return
    cards = get_cards()
    if not cards:
        await update.message.reply_text(
            "No cards yet.\nAdd one: `/add_card Visa 45000`", parse_mode="Markdown"
        )
        return
    lines = ["💳 *Credit Cards*\n"]
    total = 0.0
    for c in cards:
        balance = float(c.get("Balance", 0))
        total += balance
        lines.append(f"  *{c['Card']}*: `{_money(balance)}` _(updated {c['Updated']})_")
    lines.append(f"\nTotal: `{_money(total)}`")
    lines.append("\nUpdate: `/add_card Visa 45000`")
    await update.message.reply_text("\n".join(lines), parse_mode="Markdown")


async def cmd_add_card(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not allowed(update):
        return
    args = context.args
    if len(args) < 2:
        await update.message.reply_text(
            "Usage: `/add_card <name> <balance>`\nExample: `/add_card Visa 45000`",
            parse_mode="Markdown",
        )
        return
    try:
        balance = float(args[-1].replace(",", ""))
        name = " ".join(args[:-1])
    except ValueError:
        await update.message.reply_text("Balance must be a number.", parse_mode="Markdown")
        return
    upsert_card(name, balance)
    await update.message.reply_text(
        f"💳 *{name}* balance: `{_money(balance)}`", parse_mode="Markdown"
    )


# ─── FREE-TEXT MESSAGE ────────────────────────────────────────────────────────

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not allowed(update):
        return
    text = update.message.text.strip()
    username = update.effective_user.first_name or update.effective_user.username or "Unknown"

    await update.message.chat.send_action("typing")

    parsed = parse_message(text)
    if not parsed or "error" in parsed:
        await update.message.reply_text(
            "🤔 Couldn't parse that. Try:\n"
            "• `coffee 300`\n"
            "• `groceries 1500 yesterday`\n"
            "• `salary 80000`",
            parse_mode="Markdown",
        )
        return

    add_transaction(
        date=parsed["date"],
        amount=parsed["amount"],
        tx_type=parsed["type"],
        category=parsed["category"],
        description=parsed["description"],
        user=username,
    )

    icon = "💚" if parsed["type"] == "income" else "🔴"
    await update.message.reply_text(
        f"{icon} *{parsed['description']}*\n"
        f"Amount: `{_money(parsed['amount'])}`\n"
        f"Category: {parsed['category']}\n"
        f"Date: {parsed['date']}\n"
        f"By: {username}",
        parse_mode="Markdown",
    )

    if parsed["type"] == "expense":
        alert = budget_alert(parsed["category"], float(parsed["amount"]))
        if alert:
            await update.message.reply_text(alert, parse_mode="Markdown")

        rows = get_transactions("month")
        month_income = sum(float(r["Amount"]) for r in rows if r["Type"] == "income")
        month_exp = sum(float(r["Amount"]) for r in rows if r["Type"] == "expense")
        if month_income > 0 and month_exp > month_income:
            deficit = month_exp - month_income
            savings = get_savings_balance()
            msg = f"⚠️ *Monthly deficit: `{_money(deficit)}`*"
            if savings >= deficit:
                msg += (
                    f"\nSavings can cover it (`{_money(savings)}` available)\n"
                    f"_Tip: `/use_savings {int(deficit)} cover month deficit`_"
                )
            elif savings > 0:
                msg += f"\nSavings only partially cover it — `{_money(savings)}` available"
            await update.message.reply_text(msg, parse_mode="Markdown")


# ─── DAILY REMINDER JOB ───────────────────────────────────────────────────────

async def daily_reminder(context: ContextTypes.DEFAULT_TYPE):
    recurring = get_recurring()
    today_day = datetime.now().day

    upcoming = [
        (int(r["Day"]) - today_day, r)
        for r in recurring
        if 0 <= int(r["Day"]) - today_day <= 3
    ]
    if not upcoming:
        return

    lines = ["📅 *Upcoming payments:*\n"]
    for days_left, r in sorted(upcoming):
        label = "TODAY" if days_left == 0 else ("tomorrow" if days_left == 1 else f"in {days_left} days")
        lines.append(f"  📌 *{r['Name']}* `{_money(r['Amount'])}` — {label}")

    msg = "\n".join(lines)
    for uid in ALLOWED_USERS:
        try:
            await context.bot.send_message(uid, msg, parse_mode="Markdown")
        except Exception as e:
            logger.warning(f"Could not send reminder to {uid}: {e}")
