from __future__ import annotations

from datetime import date

import streamlit as st

from mortgage_calculator import (
    MortgageInput,
    ValidationError,
    calculate_mortgage,
    collect_validation_errors,
)
from utils import dataframe_to_csv_bytes, format_currency, format_percent, prepare_display_schedule
from visualizations import (
    build_balance_chart,
    build_payment_structure_chart,
    build_payment_trend_chart,
    build_total_breakdown_chart,
)


st.set_page_config(
    page_title="Ипотечный калькулятор с дашбордом",
    page_icon="🏠",
    layout="wide",
)


def apply_theme(theme_label: str) -> str:
    """Apply light/dark theme via Streamlit theme config hints and CSS."""
    is_dark = theme_label == "Тёмная"
    theme_key = "dark" if is_dark else "light"

    if is_dark:
        bg = "#0E1117"
        card_bg = "#1A1F2B"
        text = "#F5F7FA"
        muted = "#C2C8D0"
        border = "#2D3748"
        accent = "#4DA3FF"
    else:
        bg = "#F7F9FC"
        card_bg = "#FFFFFF"
        text = "#1F2937"
        muted = "#4B5563"
        border = "#D7DFEA"
        accent = "#1F6FEB"

    st.markdown(
        f"""
        <style>
        .stApp {{
            background-color: {bg};
            color: {text};
        }}
        .block-container {{
            padding-top: 1.5rem;
            padding-bottom: 2rem;
        }}
        .metric-card {{
            background: {card_bg};
            border: 1px solid {border};
            border-radius: 12px;
            padding: 14px 16px;
            min-height: 96px;
        }}
        .metric-label {{
            color: {muted};
            font-size: 0.85rem;
            margin-bottom: 0.25rem;
        }}
        .metric-value {{
            color: {text};
            font-size: 1.35rem;
            font-weight: 700;
            line-height: 1.3;
        }}
        .metric-note {{
            color: {accent};
            font-size: 0.8rem;
            margin-top: 0.35rem;
        }}
        .small-caption {{
            color: {muted};
            font-size: 0.9rem;
        }}
        /* Make dataframe blend better */
        [data-testid="stDataFrame"] {{
            border: 1px solid {border};
            border-radius: 8px;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )
    return theme_key


def render_metric_card(label: str, value: str, note: str = "") -> None:
    note_html = f'<div class="metric-note">{note}</div>' if note else ""
    st.markdown(
        f"""
        <div class="metric-card">
            <div class="metric-label">{label}</div>
            <div class="metric-value">{value}</div>
            {note_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def main() -> None:
    with st.sidebar:
        st.header("Параметры ипотеки")
        theme_label = st.radio("Тема интерфейса", ["Светлая", "Тёмная"], horizontal=True)
        st.divider()

        property_price = st.number_input(
            "Стоимость недвижимости, ₽",
            min_value=0.0,
            value=8_000_000.0,
            step=100_000.0,
            format="%.2f",
            help="Полная стоимость объекта недвижимости.",
        )
        down_payment = st.number_input(
            "Первоначальный взнос, ₽",
            min_value=0.0,
            value=1_600_000.0,
            step=50_000.0,
            format="%.2f",
            help="Сумма, которую вы вносите сразу. Должна быть меньше стоимости недвижимости.",
        )
        annual_rate = st.number_input(
            "Процентная ставка, % годовых",
            min_value=0.0,
            max_value=200.0,
            value=16.0,
            step=0.1,
            format="%.2f",
        )
        term_years = st.number_input(
            "Срок кредита, лет",
            min_value=1,
            max_value=50,
            value=20,
            step=1,
        )
        first_payment_date = st.date_input(
            "Дата первого платежа",
            value=date.today(),
            help="Следующие платежи будут в тот же день каждого месяца. Если дня нет, используется последний день месяца.",
        )
        monthly_income = st.number_input(
            "Ежемесячный доход, ₽",
            min_value=0.0,
            value=250_000.0,
            step=10_000.0,
            format="%.2f",
            help="Доход после налогов. Используется для оценки долговой нагрузки. Укажите 0, если доход не известен.",
        )
        payment_type = st.selectbox("Тип платежа", ["Аннуитетный", "Дифференцированный"])

        st.caption(
            "Подсказка: при аннуитетном платеже сумма фиксирована, при дифференцированном — уменьшается со временем. "
            "Комфортная долговая нагрузка — до 30 % дохода, допустимая — 30–40 %, выше 40 % — рискованно."
        )

    theme_key = apply_theme(theme_label)

    st.title("🏠 Ипотечный калькулятор с дашбордом")
    st.markdown(
        '<p class="small-caption">Рассчитайте ипотеку, изучите график платежей и визуализируйте структуру выплат.</p>',
        unsafe_allow_html=True,
    )

    # Единая валидация: одни и те же правила для UI и расчётов.
    data = MortgageInput(
        property_price=float(property_price),
        down_payment=float(down_payment),
        annual_rate=float(annual_rate),
        term_years=int(term_years),
        payment_type=payment_type,  # type: ignore[arg-type]
        first_payment_date=first_payment_date,
        monthly_income=float(monthly_income),
    )
    input_errors = collect_validation_errors(data)
    if input_errors:
        st.error("Проверьте введённые значения:")
        for msg in input_errors:
            st.write(f"- {msg}")
        st.stop()

    try:
        summary, schedule = calculate_mortgage(data)
    except ValidationError as exc:
        st.error("Не удалось выполнить расчёт. Проверьте введённые значения:")
        for line in str(exc).splitlines():
            st.write(f"- {line}")
        st.stop()
    except Exception:
        st.error("Произошла непредвиденная ошибка при расчёте. Проверьте входные данные и попробуйте снова.")
        st.stop()

    # Summary metrics
    st.subheader("Итоговые показатели")
    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        render_metric_card("Сумма кредита", format_currency(summary.loan_amount))
    with c2:
        if payment_type == "Аннуитетный":
            render_metric_card("Ежемесячный платёж", format_currency(summary.first_payment), "Фиксированный платёж")
        else:
            render_metric_card("Первый платёж", format_currency(summary.first_payment), f"Последний: {format_currency(summary.last_payment)}")
    with c3:
        render_metric_card(
            "Переплата (проценты)",
            format_currency(summary.total_interest),
            f"{format_percent(summary.overpayment_percent_of_loan)} от суммы кредита",
        )
    with c4:
        render_metric_card("Общая сумма выплат", format_currency(summary.total_paid), "Тело кредита + проценты")
    with c5:
        render_metric_card(
            "Срок кредита",
            f"{int(term_years) * 12} мес.",
            f"С {summary.first_payment_date.strftime('%d.%m.%Y')}",
        )

    st.caption(
        f"Переплата: {format_percent(summary.overpayment_percent_of_loan)} от суммы кредита "
        f"({format_currency(summary.loan_amount)}) и "
        f"{format_percent(summary.overpayment_percent_of_property)} от стоимости недвижимости "
        f"({format_currency(float(property_price))})."
    )
    if payment_type == "Дифференцированный":
        st.caption(
            f"Диапазон ежемесячных платежей: от {format_currency(summary.min_payment)} "
            f"до {format_currency(summary.max_payment)}."
        )

    # Debt burden
    st.subheader("Долговая нагрузка")
    load_col1, load_col2, load_col3 = st.columns([1.2, 1.2, 2.2])
    payment_pct = (
        format_percent(summary.payment_to_income_percent)
        if summary.monthly_income > 0
        else "—"
    )
    with load_col1:
        render_metric_card(
            "Платёж как % от дохода",
            payment_pct,
            summary.income_load_level,
        )
    with load_col2:
        render_metric_card(
            "Доход",
            format_currency(summary.monthly_income) if summary.monthly_income > 0 else "Не указан",
            f"Проверяемый платёж: {format_currency(summary.payment_for_income_check)}",
        )
    with load_col3:
        if summary.monthly_income > 0:
            st.progress(min(summary.payment_to_income_percent / 100, 1.0))
            st.caption(f"Нагрузка: {format_percent(summary.payment_to_income_percent)} от дохода")
            if summary.income_load_level == "Комфортно":
                st.success("До 30 % дохода — комфортная нагрузка.")
            elif summary.income_load_level == "Допустимо":
                st.warning("30–40 % дохода — допустимо, но запас прочности невелик.")
            else:
                st.error("Более 40 % дохода — высокая нагрузка.")
            if payment_type == "Дифференцированный":
                st.caption(
                    f"Минимальный платёж: {format_percent(summary.min_payment_to_income_percent)} от дохода."
                )
        else:
            st.info("Укажите ежемесячный доход в сайдбаре, чтобы оценить нагрузку.")

    # Charts
    st.subheader("Интерактивные графики")
    chart_col1, chart_col2 = st.columns(2)
    with chart_col1:
        st.plotly_chart(
            build_balance_chart(schedule, theme=theme_key),
            use_container_width=True,
        )
        st.plotly_chart(
            build_total_breakdown_chart(summary.total_interest, summary.loan_amount, theme=theme_key),
            use_container_width=True,
        )
    with chart_col2:
        st.plotly_chart(
            build_payment_structure_chart(schedule, theme=theme_key),
            use_container_width=True,
        )
        st.plotly_chart(
            build_payment_trend_chart(schedule, theme=theme_key),
            use_container_width=True,
        )

    # Schedule table + export
    st.subheader("График платежей")
    display_schedule = prepare_display_schedule(schedule)

    left, right = st.columns([3, 1])
    with left:
        st.dataframe(display_schedule, use_container_width=True, hide_index=True, height=420)
    with right:
        st.markdown("**Экспорт данных**")
        csv_bytes = dataframe_to_csv_bytes(display_schedule)
        st.download_button(
            label="Скачать CSV",
            data=csv_bytes,
            file_name="mortgage_schedule.csv",
            mime="text/csv",
            use_container_width=True,
        )
        st.caption("Файл содержит таблицу платежей по месяцам.")

    with st.expander("Как читать результаты"):
        st.markdown(
            """
- **Сумма кредита** — стоимость недвижимости минус первоначальный взнос.
- **Проценты** — часть платежа, которая уходит банку за пользование кредитом.
- **Тело кредита** — часть платежа, уменьшающая основной долг.
- **Аннуитетный** платёж одинаков каждый месяц (в начале больше процентов).
- **Дифференцированный** платёж уменьшается со временем (тело кредита фиксировано).
- **Переплата в процентах** указана от суммы кредита; для наглядности также приведена доля от стоимости недвижимости.
- **Дата платежа** рассчитывается от выбранной даты первого платежа: сохраняется число месяца, а если такого дня нет — берётся последний день месяца.
- **Платёж как % от дохода** — для аннуитета это фиксированный платёж, для дифференцированного — максимальный (первый) платёж. До 30 % — комфортно, 30–40 % — допустимо, выше 40 % — высокая нагрузка.
- Каждый платёж округляется до копеек, поэтому последний платёж может незначительно отличаться от остальных.
            """
        )


if __name__ == "__main__":
    main()
