# Family Budget Bot

A private Telegram bot for two people to track spending, income, savings, credit cards, and recurring bills — all stored in Google Sheets.

---

## What it does

- **Log transactions** in plain text: `coffee 300`, `groceries 1500 yesterday`, `salary 150000`
- **Know who spent what** — uses your Telegram first name automatically
- **Budget limits** per category with alerts at 80% and 100%
- **Recurring payments** (rent, Netflix, etc.) with reminders 3 days before due
- **Savings tracking** — add to savings, use savings to cover a deficit
- **Credit card balances** — list all cards, update any balance
- **Reports** for today, this month, or the full year
- **Deficit detection** — alerts when spending exceeds income, suggests using savings

---

## Google Sheets structure

The bot auto-creates 5 tabs on first run:

| Sheet | Contents |
|---|---|
| Transactions | Every expense and income entry |
| Budget | Category limits |
| Recurring | Monthly bills with day of month |
| Savings | Running log of deposits and withdrawals |
| Cards | Credit card balances |

---

## Setup

### Step 1 — Telegram bot (5 min)

1. Message **@BotFather** → `/newbot`
2. Copy the **TELEGRAM_TOKEN**
3. Get your Telegram ID: message **@userinfobot** → copy the `id`
4. Ask your partner to do the same

### Step 2 — Google Sheets (10 min)

1. Go to [console.cloud.google.com](https://console.cloud.google.com)
2. Create a project (e.g. `BudgetBot`)
3. Enable **Google Sheets API** and **Google Drive API**
4. Go to **IAM & Admin → Service Accounts → Create**
   - Name it `budget-bot`, skip roles, click Done
   - Open the account → **Keys → Add Key → JSON**
   - Save the downloaded file as `service_account.json` next to `bot.py`
5. Create a Google Sheet at [sheets.google.com](https://sheets.google.com)
6. Copy the sheet ID from the URL:
   `https://docs.google.com/spreadsheets/d/THIS_PART/edit`
7. Share the sheet with the email from `service_account.json` → Editor

### Step 3 — Anthropic API key (2 min)

1. Go to [console.anthropic.com](https://console.anthropic.com)
2. **API Keys → Create Key**
3. Copy the **ANTHROPIC_API_KEY**

### Step 4 — Run locally

```bash
pip install -r requirements.txt

cp .env.example .env
# Edit .env and fill in all four values

python bot.py
```

---

## Deploy to Railway (free, always-on)

1. Push this folder to a GitHub repo
2. Go to [railway.app](https://railway.app) → New Project → Deploy from GitHub
3. Add environment variables in **Variables**:
   - `TELEGRAM_TOKEN`
   - `ANTHROPIC_API_KEY`
   - `GOOGLE_SHEET_ID`
   - `ALLOWED_USERS`
   - `GOOGLE_SERVICE_ACCOUNT_B64` — encode your JSON file:
     ```bash
     base64 -i service_account.json | tr -d '\n'
     ```
     Paste the output as the variable value.
4. Railway will use the `Procfile` and start `python bot.py`

---

## Commands

### Add a transaction (just type it)
```
coffee 300
groceries 3200 yesterday
salary 150000
taxi to airport 800 last friday
dentist 2500
```

### Reports
```
/today   — today's transactions and recurring payments due
/month   — full monthly report: income, spending, budget bars, who spent what
/year    — yearly summary with month-by-month breakdown
```

### Budget
```
/budget                    — see all categories, spent vs allocated
/set_budget food 25000     — change a category limit
```

### Recurring payments
```
/payments                                  — list all with days until due
/add_payment Netflix 999 15 subscriptions  — name, amount, day of month, category
/del_payment Netflix                       — remove
```

### Savings
```
/savings                          — balance and recent history
/save 5000 bonus                  — add money to savings
/use_savings 3000 covered rent    — withdraw from savings
```

### Credit cards
```
/cards                  — all cards and balances
/add_card Visa 45000    — add new card or update balance
```

---

## Alerts

- ⚠️ At 80% of any budget category
- 🚨 When a category goes over budget
- ⚠️ When monthly spending exceeds income (with savings tip if available)
- 📅 Daily 9 AM reminder for recurring payments due in the next 3 days

---

## Default budget categories and limits

| Category | Monthly limit |
|---|---|
| food | 20,000 |
| transport | 8,000 |
| dining out | 8,000 |
| entertainment | 10,000 |
| clothing | 15,000 |
| health | 10,000 |
| utilities | 8,000 |
| subscriptions | 5,000 |
| home | 5,000 |
| other | 10,000 |

Change any with `/set_budget category amount`.
