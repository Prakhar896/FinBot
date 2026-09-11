import secrets
from typing import Iterable


def generate_expense_id(existing_ids: Iterable[str]) -> str:
    existing = set(existing_ids)
    for _ in range(100):
        candidate = secrets.token_hex(4)
        if candidate not in existing:
            return candidate
    raise RuntimeError("Failed to generate a unique expense ID after 100 attempts.")
