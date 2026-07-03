import os
import json
from datetime import datetime, timedelta
from anthropic import Anthropic

from sheets import _today

EXPENSE_CATEGORIES = [
    "food", "transport", "dining out", "entertainment",
    "clothing", "health", "utilities", "subscriptions", "home", "other",
]

_client = Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])


def parse_message(text: str) -> dict | None:
    today = _today()
    yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")

    prompt = f"""You are a financial transaction parser. Today is {today}.

User wrote: "{text}"

Return ONLY valid JSON — no explanation, no markdown fences:
{{
  "amount": <positive number>,
  "type": "expense" or "income",
  "category": <one of {EXPENSE_CATEGORIES} for expenses, or "income" for income>,
  "description": "<short label>",
  "date": "<YYYY-MM-DD>"
}}

Rules:
- "salary", "got paid", "received", "earned", "paycheck" → type: "income", category: "income"
- No date mentioned → use {today}
- "yesterday" → {yesterday}
- "last [weekday]" → calculate correct past date
- Cannot identify a financial transaction → return {{"error": "not recognized"}}"""

    resp = _client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=200,
        messages=[{"role": "user", "content": prompt}],
    )
    raw = resp.content[0].text.strip().replace("```json", "").replace("```", "").strip()
    try:
        return json.loads(raw)
    except Exception:
        return None
