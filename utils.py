from __future__ import annotations

import pandas as pd


def format_currency(value: float) -> str:
    """Format a numeric value as a human-readable currency string."""
    return f"{value:,.2f} ₽".replace(",", " ")


def format_percent(value: float) -> str:
    return f"{value:.2f} %"


def dataframe_to_csv_bytes(df: pd.DataFrame) -> bytes:
    """Export dataframe to CSV bytes (UTF-8 with BOM for Excel compatibility)."""
    return df.to_csv(index=False).encode("utf-8-sig")


def prepare_display_schedule(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy formatted for display (dates and rounded values)."""
    display = df.copy()
    if "Дата платежа" in display.columns:
        display["Дата платежа"] = pd.to_datetime(display["Дата платежа"]).dt.strftime("%d.%m.%Y")
    for col in ["Платеж", "Проценты", "Тело кредита", "Остаток долга"]:
        display[col] = display[col].round(2)
    return display
