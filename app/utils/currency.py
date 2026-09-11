COMMON_CURRENCIES: dict[str, str] = {
    "USD": "US Dollar",
    "EUR": "Euro",
    "GBP": "British Pound",
    "JPY": "Japanese Yen",
    "CNY": "Chinese Yuan",
    "SGD": "Singapore Dollar",
    "HKD": "Hong Kong Dollar",
    "AUD": "Australian Dollar",
    "CAD": "Canadian Dollar",
    "CHF": "Swiss Franc",
    "INR": "Indian Rupee",
    "KRW": "South Korean Won",
    "NZD": "New Zealand Dollar",
    "SEK": "Swedish Krona",
    "NOK": "Norwegian Krone",
    "DKK": "Danish Krone",
    "THB": "Thai Baht",
    "MYR": "Malaysian Ringgit",
    "IDR": "Indonesian Rupiah",
    "PHP": "Philippine Peso",
    "VND": "Vietnamese Dong",
    "AED": "UAE Dirham",
    "SAR": "Saudi Riyal",
    "ZAR": "South African Rand",
    "BRL": "Brazilian Real",
    "MXN": "Mexican Peso",
}


def is_valid_currency(code: str) -> bool:
    return code.upper() in COMMON_CURRENCIES


def search_currencies(query: str, limit: int = 25) -> list[tuple[str, str]]:
    query = query.strip().upper()
    matches = [
        (code, name)
        for code, name in COMMON_CURRENCIES.items()
        if query in code or query.upper() in name.upper()
    ]
    return matches[:limit]
