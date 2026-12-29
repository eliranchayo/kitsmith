"""Rough currency conversion so stores in different countries can be compared.

Brick Owl prices come in each store's base currency. These rates are an ESTIMATE (snapshot 28.12.26),
good enough to rank stores; every total built from them is labelled as an estimate.
"""

from __future__ import annotations

RATES_DATE = "28.12.26"
USD_PER = {  # 1 unit of currency = this many USD (approximate)
    "USD": 1.0, "EUR": 1.08, "GBP": 1.27, "ILS": 0.27, "CAD": 0.73, "AUD": 0.66, "NZD": 0.60, "CHF": 1.13,
    "DKK": 0.145, "SEK": 0.095, "NOK": 0.093, "PLN": 0.25, "CZK": 0.043, "HUF": 0.0027, "JPY": 0.0066,
    "SGD": 0.74, "HKD": 0.128, "MYR": 0.22, "ZAR": 0.054, "BRL": 0.18, "MXN": 0.055, "RON": 0.22,
}
COUNTRY_CURRENCY = {
    "IL": "ILS", "US": "USD", "GB": "GBP", "CA": "CAD", "AU": "AUD", "NZ": "NZD", "CH": "CHF", "DK": "DKK",
    "SE": "SEK", "NO": "NOK", "PL": "PLN", "CZ": "CZK", "HU": "HUF", "JP": "JPY", "SG": "SGD", "HK": "HKD",
    "MY": "MYR", "ZA": "ZAR", "BR": "BRL", "MX": "MXN", "RO": "RON",
}
EURO = {"AT", "BE", "CY", "DE", "EE", "ES", "FI", "FR", "GR", "HR", "IE", "IT", "LT", "LU", "LV", "MT", "NL", "PT",
        "SI", "SK"}


def home_currency(country: str) -> str:
    c = country.upper()
    return "EUR" if c in EURO else COUNTRY_CURRENCY.get(c, "USD")


def to_home(amount: float, currency: str, home: str) -> float | None:
    """`amount` in `currency`, expressed in `home`; None when a rate is unknown."""
    if currency == home:
        return amount
    a, b = USD_PER.get(currency.upper()), USD_PER.get(home.upper())
    if a is None or b is None:
        return None
    return amount * a / b
