from __future__ import annotations

import calendar
import math
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Literal

import pandas as pd


PaymentType = Literal["Аннуитетный", "Дифференцированный"]
IncomeLoadLevel = Literal["Комфортно", "Допустимо", "Высокая нагрузка", "Не указан"]

CENT = Decimal("0.01")
COMFORTABLE_LOAD_PERCENT = 30.0
HIGH_LOAD_PERCENT = 40.0


@dataclass(frozen=True)
class MortgageInput:
    property_price: float
    down_payment: float
    annual_rate: float
    term_years: int
    payment_type: PaymentType
    first_payment_date: date = field(default_factory=date.today)
    monthly_income: float = 0.0  # 0 means "не указан"


@dataclass(frozen=True)
class MortgageSummary:
    loan_amount: float
    first_payment: float
    min_payment: float
    max_payment: float
    last_payment: float
    total_interest: float
    total_paid: float
    overpayment_percent_of_loan: float
    overpayment_percent_of_property: float
    first_payment_date: date
    monthly_income: float
    payment_for_income_check: float
    payment_to_income_percent: float
    min_payment_to_income_percent: float
    income_load_level: IncomeLoadLevel

    @property
    def monthly_payment(self) -> float:
        """Обратная совместимость: аннуитетный платёж или первый платёж."""
        return self.first_payment

    @property
    def overpayment_percent(self) -> float:
        """Обратная совместимость: переплата относительно суммы кредита."""
        return self.overpayment_percent_of_loan


class ValidationError(ValueError):
    """Raised when user input is invalid."""


def _to_decimal(value: float | int | Decimal) -> Decimal:
    return value if isinstance(value, Decimal) else Decimal(str(value))


def _money(value: Decimal) -> Decimal:
    """Round to kopecks using banker's-independent half-up rounding."""
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def _sum_money(values: pd.Series) -> Decimal:
    return sum((_to_decimal(value) for value in values), Decimal("0"))


def assess_income_load(percent: float) -> IncomeLoadLevel:
    """Assess payment burden: <=30% comfortable, 30-40% acceptable, >40% high."""
    if percent <= COMFORTABLE_LOAD_PERCENT:
        return "Комфортно"
    if percent <= HIGH_LOAD_PERCENT:
        return "Допустимо"
    return "Высокая нагрузка"


def _add_months(start: date, months: int) -> date:
    """Add months keeping the day of month, clamped to the last valid day."""
    total_months = start.year * 12 + (start.month - 1) + months
    year, month_index = divmod(total_months, 12)
    month = month_index + 1
    day = min(start.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def collect_validation_errors(data: MortgageInput) -> list[str]:
    """Return all validation messages for the given input."""
    errors: list[str] = []

    numeric_fields = [
        ("Стоимость недвижимости", data.property_price),
        ("Первоначальный взнос", data.down_payment),
        ("Процентная ставка", data.annual_rate),
        ("Срок кредита", data.term_years),
        ("Ежемесячный доход", data.monthly_income),
    ]
    for label, value in numeric_fields:
        try:
            finite = math.isfinite(float(value))
        except (TypeError, ValueError):
            finite = False
        if not finite:
            errors.append(f"Поле «{label}» должно быть конечным числом.")

    if errors:
        return errors

    if data.first_payment_date is None:
        errors.append("Укажите дату первого платежа.")
    if data.property_price <= 0:
        errors.append("Стоимость недвижимости должна быть больше 0.")
    if data.down_payment < 0:
        errors.append("Первоначальный взнос не может быть отрицательным.")
    if data.down_payment >= data.property_price:
        errors.append("Первоначальный взнос должен быть меньше стоимости недвижимости.")
    if data.annual_rate < 0:
        errors.append("Процентная ставка не может быть отрицательной.")
    if data.annual_rate > 200:
        errors.append("Процентная ставка выглядит некорректно (слишком большая).")
    if data.term_years <= 0:
        errors.append("Срок кредита должен быть больше 0 лет.")
    if data.term_years > 50:
        errors.append("Срок кредита выглядит некорректно (максимум 50 лет).")
    if data.monthly_income < 0:
        errors.append("Ежемесячный доход не может быть отрицательным.")
    if data.payment_type not in ("Аннуитетный", "Дифференцированный"):
        errors.append("Выбран неизвестный тип платежа.")

    return errors


def validate_input(data: MortgageInput) -> None:
    errors = collect_validation_errors(data)
    if errors:
        raise ValidationError("\n".join(errors))


def calculate_mortgage(data: MortgageInput) -> tuple[MortgageSummary, pd.DataFrame]:
    """Calculate mortgage summary and payment schedule with kopeck precision."""
    validate_input(data)

    property_price = _to_decimal(data.property_price)
    down_payment = _to_decimal(data.down_payment)
    loan_amount_dec = _money(property_price - down_payment)
    months = data.term_years * 12
    monthly_rate = _to_decimal(data.annual_rate) / Decimal(100) / Decimal(12)

    if data.payment_type == "Аннуитетный":
        schedule = _annuity_schedule(loan_amount_dec, monthly_rate, months)
    else:
        schedule = _differentiated_schedule(loan_amount_dec, monthly_rate, months)

    first_payment_date = data.first_payment_date or date.today()
    schedule.insert(
        1,
        "Дата платежа",
        [_add_months(first_payment_date, offset) for offset in range(months)],
    )

    loan_amount = float(loan_amount_dec)
    total_paid = float(_sum_money(schedule["Платеж"]))
    total_interest = float(_sum_money(schedule["Проценты"]))
    overpayment_of_loan = (total_interest / loan_amount * 100) if loan_amount > 0 else 0.0
    overpayment_of_property = (
        (total_interest / float(property_price) * 100) if property_price > 0 else 0.0
    )

    payments = schedule["Платеж"]
    first_payment = float(payments.iloc[0])
    min_payment = float(payments.min())
    max_payment = float(payments.max())
    last_payment = float(payments.iloc[-1])

    income = float(data.monthly_income)
    payment_for_income_check = max_payment  # для дифференцированного — самый тяжелый платёж
    if income > 0:
        payment_to_income_percent = payment_for_income_check / income * 100
        min_payment_to_income_percent = min_payment / income * 100
        income_load_level = assess_income_load(payment_to_income_percent)
    else:
        payment_to_income_percent = 0.0
        min_payment_to_income_percent = 0.0
        income_load_level = "Не указан"

    summary = MortgageSummary(
        loan_amount=loan_amount,
        first_payment=first_payment,
        min_payment=min_payment,
        max_payment=max_payment,
        last_payment=last_payment,
        total_interest=total_interest,
        total_paid=total_paid,
        overpayment_percent_of_loan=overpayment_of_loan,
        overpayment_percent_of_property=overpayment_of_property,
        first_payment_date=first_payment_date,
        monthly_income=income,
        payment_for_income_check=payment_for_income_check,
        payment_to_income_percent=payment_to_income_percent,
        min_payment_to_income_percent=min_payment_to_income_percent,
        income_load_level=income_load_level,
    )
    return summary, schedule


def _annuity_schedule(loan_amount: Decimal, monthly_rate: Decimal, months: int) -> pd.DataFrame:
    if monthly_rate == 0:
        payment = _money(loan_amount / Decimal(months))
    else:
        factor = (Decimal(1) + monthly_rate) ** months
        payment = _money(loan_amount * monthly_rate * factor / (factor - Decimal(1)))

    rows = []
    balance = loan_amount
    for month in range(1, months + 1):
        interest = _money(balance * monthly_rate)
        if month == months:
            principal = balance
        else:
            principal = min(_money(payment - interest), balance)
            principal = max(principal, Decimal("0"))
        payment_actual = _money(interest + principal)
        balance_after = (
            Decimal("0")
            if month == months
            else max(Decimal("0"), _money(balance - principal))
        )
        rows.append(
            {
                "Месяц": month,
                "Платеж": float(payment_actual),
                "Проценты": float(interest),
                "Тело кредита": float(principal),
                "Остаток долга": float(balance_after),
            }
        )
        balance = balance_after

    return pd.DataFrame(rows)


def _differentiated_schedule(loan_amount: Decimal, monthly_rate: Decimal, months: int) -> pd.DataFrame:
    principal_part = _money(loan_amount / Decimal(months))
    rows = []
    balance = loan_amount
    for month in range(1, months + 1):
        interest = _money(balance * monthly_rate)
        if month == months:
            principal = balance
        else:
            principal = min(principal_part, balance)
        payment = _money(interest + principal)
        balance_after = (
            Decimal("0")
            if month == months
            else max(Decimal("0"), _money(balance - principal))
        )
        rows.append(
            {
                "Месяц": month,
                "Платеж": float(payment),
                "Проценты": float(interest),
                "Тело кредита": float(principal),
                "Остаток долга": float(balance_after),
            }
        )
        balance = balance_after

    return pd.DataFrame(rows)
