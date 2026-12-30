"""State Life plan calculator - Streamlit app.

Rates are read from rate_list.xlsx (sheets: Rates, Plans).
Rate = premium per 1,000 sum assured for the given entry age.
"""
import re
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st
from fpdf import FPDF
from fpdf.enums import XPos, YPos

EXCEL_FILE = Path(__file__).parent / "rate_list.xlsx"

st.set_page_config(page_title="State Life Plan Calculator", page_icon="📊", layout="wide")

# Keep big numbers fully visible: slightly smaller metric text that wraps instead of "..."
st.markdown(
    """
    <style>
    [data-testid="stMetricValue"] { font-size: 1.9rem; }
    [data-testid="stMetricValue"], [data-testid="stMetricValue"] * {
        white-space: normal !important;
        overflow: visible !important;
        text-overflow: clip !important;
        word-break: break-word;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data
def load_data(path):
    rates = pd.read_excel(path, sheet_name="Rates")
    plans = pd.read_excel(path, sheet_name="Plans").set_index("Plan")
    return rates, plans


def pkr(x):
    return f"PKR {x:,.0f}"


def add_years(d, years):
    """Same day and month, `years` later (29 Feb becomes 28 Feb)."""
    try:
        return d.replace(year=d.year + years)
    except ValueError:
        return d.replace(year=d.year + years, day=28)


def fmt_date(d):
    return d.strftime("%d %b %Y")


def latin1(text):
    # Built-in PDF fonts only cover Latin characters
    return str(text).encode("latin-1", "replace").decode("latin-1")


def build_pdf(d):
    """Return a one-page A4 policy illustration as bytes."""
    navy = (31, 78, 121)
    dark = (25, 25, 25)
    grey = (100, 100, 100)

    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(False)
    pdf.add_page()
    margin = 15
    width = pdf.w - 2 * margin

    # Header band
    pdf.set_fill_color(*navy)
    pdf.rect(0, 0, pdf.w, 32, "F")
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 20)
    pdf.set_xy(margin, 8)
    pdf.cell(width, 9, "Policy Illustration")
    pdf.set_font("Helvetica", "", 12)
    pdf.set_xy(margin, 19)
    pdf.cell(width, 7, latin1(d["plan"]))

    # Prepared for / date
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(*grey)
    pdf.set_xy(margin, 40)
    pdf.cell(width / 2, 5, "PREPARED FOR")
    pdf.set_xy(margin + width / 2, 40)
    pdf.cell(width / 2, 5, "DATE", align="R")
    pdf.set_text_color(*dark)
    pdf.set_font("Helvetica", "B", 16)
    pdf.set_xy(margin, 46)
    pdf.cell(width * 0.7, 8, latin1(d["name"]))
    pdf.set_font("Helvetica", "", 11)
    pdf.set_xy(margin + width / 2, 46)
    pdf.cell(width / 2, 8, d["today"], align="R")

    # Three key figures
    y, gap, box_h = 62, 5, 24
    box_w = (width - 2 * gap) / 3
    boxes = [
        ("Sum Assured", d["sum_assured"]),
        ("Yearly Premium", d["premium"]),
        ("Approx Maturity Amount", d["maturity_value"]),
    ]
    for i, (label, value) in enumerate(boxes):
        x = margin + i * (box_w + gap)
        pdf.set_fill_color(234, 241, 248)
        pdf.rect(x, y, box_w, box_h, "F")
        pdf.set_xy(x + 4, y + 4)
        pdf.set_font("Helvetica", "", 9)
        pdf.set_text_color(*grey)
        pdf.cell(box_w - 8, 5, label)
        pdf.set_xy(x + 4, y + 12)
        pdf.set_font("Helvetica", "B", 14)
        pdf.set_text_color(*navy)
        pdf.cell(box_w - 8, 8, value)

    # Details table
    y = 96
    pdf.set_xy(margin, y)
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(*dark)
    pdf.cell(width, 8, "Policy details")
    y += 10
    row_h = 9
    pdf.set_fill_color(245, 247, 250)
    for i, (label, value) in enumerate(d["rows"]):
        fill = i % 2 == 0
        pdf.set_xy(margin, y)
        pdf.set_font("Helvetica", "", 10.5)
        pdf.set_text_color(*grey)
        pdf.cell(width * 0.45, row_h, "  " + label, fill=fill)
        pdf.set_font("Helvetica", "B", 10.5)
        pdf.set_text_color(*dark)
        pdf.cell(width * 0.55, row_h, latin1(value), fill=fill)
        y += row_h

    # Note
    pdf.set_xy(margin, y + 8)
    pdf.set_font("Helvetica", "I", 9)
    pdf.set_text_color(*grey)
    pdf.multi_cell(width, 5, latin1(d["note"]), new_x=XPos.LMARGIN, new_y=YPos.NEXT)

    return bytes(pdf.output())


rates, plans = load_data(EXCEL_FILE)
plan_names = plans.index.tolist()

st.title("State Life Plan Calculator")
st.caption("Approximate figures from the rate list. Actual policy values may differ.")

tab_calc, tab_rates = st.tabs(["Calculator", "Rate List"])

# ---------------- Calculator ----------------
with tab_calc:
    c1, c2 = st.columns(2)
    with c1:
        name = st.text_input(
            "Policy holder name",
            placeholder="e.g. Muhammad Ali",
            help="Type the name in English letters so it prints correctly on the PDF.",
        )
    with c2:
        start_date = st.date_input(
            "Policy start date (current year)",
            value=date.today(),
            format="DD/MM/YYYY",
        )

    col1, col2 = st.columns(2)
    with col1:
        age = st.number_input(
            "Age",
            min_value=int(rates["Age"].min()),
            max_value=int(rates["Age"].max()),
            value=30,
            step=1,
        )
    with col2:
        plan = st.selectbox("Plan", plan_names)

    info = plans.loc[plan]
    pay_years = int(info["Payment Years"])
    maturity_years = int(info["Maturity Years"])
    multiple = float(info["Approx Return Multiple"])

    plan_rates = rates[["Age", plan]].dropna()
    row = plan_rates[plan_rates["Age"] == age]

    if row.empty:
        st.error(
            f"{plan} is available for ages {int(plan_rates['Age'].min())} "
            f"to {int(plan_rates['Age'].max())} only."
        )
        st.stop()

    rate = float(row[plan].iloc[0])
    per_lakh = rate * 100  # premium for 100,000 sum assured

    st.info(
        f"**{plan}**: pay for {pay_years} years, matures after {maturity_years} years, "
        f"approx {multiple:g}x return. Rate at age {age}: **{rate:.2f}**"
    )

    mode = st.radio(
        "What do you want to enter?",
        ["Annual payment", "Sum assured"],
        horizontal=True,
    )

    if mode == "Annual payment":
        premium = st.number_input(
            "Annual payment (PKR)", min_value=1000, value=100000, step=5000
        )
        sum_assured = premium / per_lakh * 100000
    else:
        sum_assured = st.number_input(
            "Sum assured (PKR)", min_value=10000, value=1000000, step=50000
        )
        premium = sum_assured / 100000 * per_lakh

    basis = st.radio(
        "Approx return calculated on",
        ["Sum assured", "Total amount paid"],
        horizontal=True,
    )

    total_paid = premium * pay_years
    base = sum_assured if basis == "Sum assured" else total_paid
    maturity_value = base * multiple

    # Policy timeline
    start_year = start_date.year
    last_premium_year = start_year + pay_years - 1
    maturity_date = add_years(start_date, maturity_years)
    maturity_year = maturity_date.year

    st.divider()
    m1, m2, m3 = st.columns(3)
    m1.metric("Annual payment", pkr(premium))
    m2.metric("Sum assured", pkr(sum_assured))
    m3.metric("Approx maturity value", pkr(maturity_value))

    m4, m5, m6 = st.columns(3)
    m4.metric("Pay for", f"{pay_years} years")
    m5.metric("Total paid", pkr(total_paid))
    m6.metric("Matures at age", f"{age + maturity_years}")

    m7, m8, m9 = st.columns(3)
    m7.metric("Policy start year", f"{start_year}")
    m8.metric("Premium till", f"{last_premium_year}")
    m9.metric("Maturity date", fmt_date(maturity_date))

    with st.expander("How it's calculated"):
        st.write(f"**Step 1.** {rate:.2f} × 100 = {per_lakh:,.0f}  (yearly payment for 100,000 sum assured)")
        if mode == "Annual payment":
            st.write(
                f"**Step 2.** {premium:,.0f} ÷ {per_lakh:,.0f} × 100,000 = "
                f"**{sum_assured:,.0f}** sum assured"
            )
        else:
            st.write(
                f"**Step 2.** {sum_assured:,.0f} ÷ 100,000 × {per_lakh:,.0f} = "
                f"**{premium:,.0f}** annual payment"
            )
        st.write(
            f"**Step 3.** {premium:,.0f} × {pay_years} years = {total_paid:,.0f} total paid"
        )
        st.write(
            f"**Step 4.** {base:,.0f} ({basis.lower()}) × {multiple:g} = "
            f"**{maturity_value:,.0f}** approx at maturity (after {maturity_years} years)"
        )

    # ---------------- PDF ----------------
    st.divider()
    st.subheader("Policy illustration (PDF)")

    holder = name.strip()
    pdf_data = {
        "name": holder or "-",
        "plan": plan,
        "today": fmt_date(date.today()),
        "sum_assured": pkr(sum_assured),
        "premium": pkr(premium),
        "maturity_value": pkr(maturity_value),
        "rows": [
            ("Policy holder", holder or "-"),
            ("Age at entry", f"{age} years"),
            ("Plan", plan),
            ("Current year (policy start)", f"{start_year}  ({fmt_date(start_date)})"),
            ("Sum assured", pkr(sum_assured)),
            ("Yearly premium", pkr(premium)),
            ("Yearly premium payable", f"{start_year} to {last_premium_year}  ({pay_years} years)"),
            ("Total premium paid", pkr(total_paid)),
            ("Maturity year", f"{maturity_year}"),
            ("Maturity date", fmt_date(maturity_date)),
            ("Age at maturity", f"{age + maturity_years} years"),
            ("Approx maturity amount", pkr(maturity_value)),
        ],
        "note": (
            "Figures shown are approximate, returns are slightly variable and not fixed "
            "concerned to economic conditions and Shariah compliance."
        ),
    }

    if holder:
        safe_name = re.sub(r"[^A-Za-z0-9]+", "_", holder).strip("_") or "policy"
        st.download_button(
            "Download PDF",
            data=build_pdf(pdf_data),
            file_name=f"{safe_name}_{plan.replace(' ', '_')}_{start_year}.pdf",
            mime="application/pdf",
            type="primary",
        )
    else:
        st.caption("Enter the policy holder's name at the top to create the PDF.")

# ---------------- Rate list ----------------
with tab_rates:
    st.subheader("Plans")
    st.dataframe(plans, width="stretch")

    st.subheader("Rate list (per 1,000 sum assured)")
    st.dataframe(
        rates.style.format({p: "{:.2f}" for p in plan_names}, na_rep="—"),
        width="stretch",
        hide_index=True,
        height=600,
    )

    st.download_button(
        "Download rate list (Excel)",
        data=EXCEL_FILE.read_bytes(),
        file_name="rate_list.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
