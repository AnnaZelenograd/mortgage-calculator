from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


def _template(theme: str) -> str:
    return "plotly_dark" if theme == "dark" else "plotly_white"


def build_balance_chart(schedule: pd.DataFrame, theme: str = "light") -> go.Figure:
    fig = px.area(
        schedule,
        x="Месяц",
        y="Остаток долга",
        title="Динамика остатка долга",
        labels={"Месяц": "Месяц", "Остаток долга": "Остаток, ₽"},
        template=_template(theme),
    )
    fig.update_traces(line_color="#4C78A8")
    fig.update_layout(hovermode="x unified", margin=dict(l=20, r=20, t=50, b=20))
    return fig


def build_payment_structure_chart(schedule: pd.DataFrame, theme: str = "light") -> go.Figure:
    melted = schedule.melt(
        id_vars=["Месяц"],
        value_vars=["Тело кредита", "Проценты"],
        var_name="Компонент",
        value_name="Сумма",
    )
    fig = px.bar(
        melted,
        x="Месяц",
        y="Сумма",
        color="Компонент",
        title="Структура платежей по месяцам",
        labels={"Сумма": "Сумма, ₽", "Месяц": "Месяц"},
        template=_template(theme),
        barmode="stack",
        color_discrete_map={"Тело кредита": "#59A14F", "Проценты": "#E45756"},
    )
    fig.update_layout(hovermode="x unified", margin=dict(l=20, r=20, t=50, b=20))
    return fig


def build_payment_trend_chart(schedule: pd.DataFrame, theme: str = "light") -> go.Figure:
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=schedule["Месяц"],
            y=schedule["Платеж"],
            mode="lines",
            name="Платеж",
            line=dict(color="#F2A900", width=2),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=schedule["Месяц"],
            y=schedule["Проценты"],
            mode="lines",
            name="Проценты",
            line=dict(color="#E45756", width=2),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=schedule["Месяц"],
            y=schedule["Тело кредита"],
            mode="lines",
            name="Тело кредита",
            line=dict(color="#59A14F", width=2),
        )
    )
    fig.update_layout(
        title="Платёж и его составляющие",
        xaxis_title="Месяц",
        yaxis_title="Сумма, ₽",
        template=_template(theme),
        hovermode="x unified",
        margin=dict(l=20, r=20, t=50, b=20),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    return fig


def build_total_breakdown_chart(total_interest: float, loan_amount: float, theme: str = "light") -> go.Figure:
    fig = go.Figure(
        data=[
            go.Pie(
                labels=["Тело кредита", "Проценты"],
                values=[loan_amount, total_interest],
                hole=0.55,
                marker=dict(colors=["#59A14F", "#E45756"]),
                textinfo="label+percent",
            )
        ]
    )
    fig.update_layout(
        title="Соотношение тела кредита и переплаты",
        template=_template(theme),
        margin=dict(l=20, r=20, t=50, b=20),
    )
    return fig
