"""Zephyrlink Fibre Interactive BI Dashboard — Workora Data Analytics Task 5.

Author: Prathamesh Sakharam Kaskar

Run locally:
    pip install -r requirements.txt
    streamlit run app.py
"""
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

DATA = Path(__file__).parent / 'data'
st.set_page_config(
    page_title='Zephyrlink Fibre | Interactive BI Dashboard',
    page_icon='📶',
    layout='wide',
)


def inr(value: float) -> str:
    """Format number using Indian digit grouping: 65807202 -> 6,58,07,202."""
    whole = f'{value:.0f}'
    if len(whole) <= 3:
        return whole
    head, tail = whole[:-3], whole[-3:]
    parts = []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    return ','.join(([head] if head else []) + parts + [tail])


@st.cache_data
def load_data() -> pd.DataFrame:
    bills = pd.read_csv(DATA / 'monthly_bills.csv')
    customers = pd.read_csv(DATA / 'customers.csv', parse_dates=['SignupDate', 'ChurnDate'])
    plans = pd.read_csv(DATA / 'plans.csv')
    cities = pd.read_csv(DATA / 'cities.csv')

    customers = customers.merge(cities[['City', 'State', 'Region']], on='City', how='left')
    df = (
        bills.merge(
            customers[['CustomerID', 'City', 'State', 'Region', 'ContractType', 'PaymentMethod', 'AgeBand', 'ChurnDate']],
            on='CustomerID',
            how='left',
        )
        .merge(plans[['PlanID', 'PlanName', 'PlanCategory', 'SpeedMbps']], on='PlanID', how='left')
    )
    df['LeftThisMonth'] = df['ChurnDate'].dt.strftime('%Y-%m') == df['BillMonth']
    return df


def month_label(month: str) -> str:
    return pd.Timestamp(month + '-01').strftime('%b %Y')


bills = load_data()
months = sorted(bills['BillMonth'].unique().tolist())

# ---- Header --------------------------------------------------------------------------------
st.title('Zephyrlink Fibre: Customers & Revenue Dashboard')
st.caption('Prathamesh Sakharam Kaskar · Workora Data Analytics, Task 5 · Made-up practice data (Dec 2025 – Nov 2026)')

# ---- Interactive Filters -------------------------------------------------------------------
with st.container(border=True):
    f1, f2, f3 = st.columns([2, 1, 1])
    start, end = f1.select_slider(
        'Date Range (Bill Month)',
        options=months,
        value=(months[0], months[-1]),
        format_func=month_label,
    )
    all_regions = sorted(bills['Region'].dropna().unique().tolist())
    regions = f2.multiselect('Region', all_regions, placeholder='All regions')

    cat_order = ['Basic', 'Standard', 'Premium', 'Ultra']
    categories = f3.multiselect('Plan Category', cat_order, placeholder='All categories')

view = bills[(bills['BillMonth'] >= start) & (bills['BillMonth'] <= end)].copy()
if regions:
    view = view[view['Region'].isin(regions)]
if categories:
    view = view[view['PlanCategory'].isin(categories)]

if view.empty:
    st.warning('No bills match the selected filters. Please adjust or clear a filter.')
    st.stop()

# ---- KPI Summary Cards ---------------------------------------------------------------------
revenue = view['AmountINR'].sum()
active_users = view.loc[view['BillMonth'] == end, 'CustomerID'].nunique()
billed_users = view['CustomerID'].nunique()
churned_users = view.loc[view['LeftThisMonth'], 'CustomerID'].nunique()
churn_pct = (churned_users / billed_users * 100) if billed_users else 0.0
avg_ticket = (revenue / len(view)) if len(view) else 0.0

k1, k2, k3, k4 = st.columns(4)
k1.metric('Total Revenue', f'₹{inr(revenue)}')
k2.metric(f'Active Users ({month_label(end)})', inr(active_users))
k3.metric('Churn %', f'{churn_pct:.2f}%')
k4.metric('Avg Ticket Size', f'₹{avg_ticket:,.0f}')

st.caption(
    'Churn % = customers who left in the selected months ÷ unique customers billed in them. '
    'Avg Ticket Size = total revenue ÷ total number of bills.'
)

st.divider()

# ---- Row 1: Revenue Trend & Revenue by Region ----------------------------------------------
c1, c2 = st.columns([3, 2])

with c1:
    monthly = (
        view.groupby('BillMonth', as_index=False)
        .agg(Revenue=('AmountINR', 'sum'), ActiveCustomers=('CustomerID', 'nunique'))
    )
    monthly['Month'] = pd.to_datetime(monthly['BillMonth'] + '-01')
    fig_trend = px.line(
        monthly,
        x='Month',
        y='Revenue',
        markers=True,
        title='Monthly Revenue Trend (₹)',
        labels={'Revenue': 'Revenue (₹)', 'Month': 'Billing Month'},
        color_discrete_sequence=['#0072B2'],
    )
    fig_trend.update_layout(height=360, hovermode='x unified', margin=dict(l=20, r=20, t=50, b=20))
    st.plotly_chart(fig_trend, use_container_width=True)

with c2:
    by_region = (
        view.groupby('Region', as_index=False)['AmountINR']
        .sum()
        .sort_values('AmountINR', ascending=True)
    )
    fig_region = px.bar(
        by_region,
        x='AmountINR',
        y='Region',
        orientation='h',
        title='Revenue by Region (₹)',
        labels={'AmountINR': 'Revenue (₹)', 'Region': 'Region'},
        text_auto='.2s',
        color_discrete_sequence=['#009E73'],
    )
    fig_region.update_layout(height=360, margin=dict(l=20, r=20, t=50, b=20))
    st.plotly_chart(fig_region, use_container_width=True)

# ---- Row 2: Churn % by Plan Category & Top 10 Cities ---------------------------------------
c3, c4 = st.columns(2)

with c3:
    cat_stats = (
        view.groupby('PlanCategory', as_index=False)
        .apply(
            lambda g: pd.Series({
                'Billed': g['CustomerID'].nunique(),
                'Churned': g.loc[g['LeftThisMonth'], 'CustomerID'].nunique(),
                'Revenue': g['AmountINR'].sum(),
            }),
            include_groups=False,
        )
    )
    cat_stats['ChurnPct'] = cat_stats['Churned'] / cat_stats['Billed'] * 100
    cat_stats = cat_stats.sort_values('ChurnPct', ascending=False)
    fig_churn = px.bar(
        cat_stats,
        x='PlanCategory',
        y='ChurnPct',
        title='Churn % by Plan Category',
        labels={'PlanCategory': 'Plan Category', 'ChurnPct': 'Churn Rate (%)'},
        text=cat_stats['ChurnPct'].map(lambda x: f'{x:.1f}%'),
        color='ChurnPct',
        color_continuous_scale='OrRd',
    )
    fig_churn.update_layout(height=360, coloraxis_showscale=False, margin=dict(l=20, r=20, t=50, b=20))
    st.plotly_chart(fig_churn, use_container_width=True)

with c4:
    top_cities = (
        view.groupby('City', as_index=False)['AmountINR']
        .sum()
        .nlargest(10, 'AmountINR')
        .sort_values('AmountINR', ascending=True)
    )
    fig_cities = px.bar(
        top_cities,
        x='AmountINR',
        y='City',
        orientation='h',
        title='Top 10 Cities by Revenue (₹)',
        labels={'AmountINR': 'Revenue (₹)', 'City': 'City'},
        text_auto='.2s',
        color_discrete_sequence=['#56B4E9'],
    )
    fig_cities.update_layout(height=360, margin=dict(l=20, r=20, t=50, b=20))
    st.plotly_chart(fig_cities, use_container_width=True)

# ---- Expandable Data Table -----------------------------------------------------------------
with st.expander('View Filtered Summary by Region & Plan Category'):
    summary = (
        view.groupby(['Region', 'PlanCategory'], as_index=False)
        .agg(
            Bills=('InvoiceID', 'count'),
            UniqueCustomers=('CustomerID', 'nunique'),
            RevenueINR=('AmountINR', 'sum'),
        )
        .sort_values('RevenueINR', ascending=False)
    )
    st.dataframe(summary, use_container_width=True, hide_index=True)
