"""AuditLens dashboard. Launch with python -m streamlit run app.py."""
import streamlit as st
import plotly.graph_objects as go

from excel_report import build_report
from data_generator import generate_data
from audit_engine import CONTROLS, run_audit

st.set_page_config(page_title="AuditLens | Access review", layout="wide")
COLORS = {"High": "#C44838", "Medium": "#DC971F", "Low": "#168677"}


@st.cache_data
def load_review():
    # Cache the complete snapshot. Changing a filter only changes the view.
    employees, access, approvals, date = generate_data()
    accounts, findings = run_audit(employees, access, approvals, date)
    return accounts, findings, date


def reset_filters():
    for key in ("department", "application", "risk", "control"):
        st.session_state[key] = "All"
    st.session_state["search"] = ""


def breakdown(data, column, height):
    """Each bar counts findings. Colour shows the provisional severity."""
    counts = data.groupby([column, "Risk_Level"]).size().unstack(fill_value=0)
    order = counts.sum(axis=1).sort_values().index
    counts = counts.loc[order]
    chart = go.Figure()
    for risk, color in COLORS.items():
        if risk in counts:
            chart.add_bar(
                y=counts.index.tolist(), x=counts[risk].tolist(), orientation="h",
                name=risk, marker_color=color,
                text=[str(n) if n else "" for n in counts[risk]],
                textposition="inside", insidetextanchor="middle", textangle=0,
                hovertemplate="%{y}<br>" + risk + ": %{x}<extra></extra>",
            )
    chart.update_layout(
        height=height, barmode="stack", bargap=0.34,
        margin=dict(l=0, r=12, t=0, b=0),
        legend=dict(orientation="h", y=1.02, yanchor="bottom"),
        xaxis=dict(rangemode="tozero", tickformat="d", minallowed=0, fixedrange=True,
                   tick0=0, dtick=max(1, (int(counts.sum(axis=1).max()) + 4) // 5)),
        yaxis=dict(automargin=True, type="category"),
    )
    st.plotly_chart(chart, width="stretch", config={"displayModeBar": False})


accounts, findings, audit_date = load_review()
with st.sidebar:
    st.title("AuditLens")
    st.caption("FinTrust Financial Services · Simulation")
    st.subheader("Account scope")
    dept = st.selectbox("Department", ["All"] + sorted(accounts.Department.unique()), key="department")
    app = st.selectbox("Application", ["All"] + sorted(accounts.Application.unique()), key="application")
    st.divider()
    st.subheader("Finding filters")
    risk = st.selectbox("Risk level", ["All"] + sorted(findings.Risk_Level.unique()), key="risk")
    control = st.selectbox("Control", ["All"] + list(CONTROLS), key="control",
                           format_func=lambda c: c if c == "All" else f"{c} · {CONTROLS[c][0]}")
    query = st.text_input("Account or employee ID", key="search", placeholder="e.g. ACC04901")
    st.button("Reset filters", on_click=reset_filters)

# Keep the account denominator independent of risk, control and search.
scope = accounts
if dept != "All":
    scope = scope[scope.Department == dept]
if app != "All":
    scope = scope[scope.Application == app]
flagged = int((scope.Finding_Count > 0).sum())
clear = len(scope) - flagged
st.title("User access review")
st.caption(f"FinTrust Financial Services  /  {audit_date:%d %B %Y}  /  Synthetic data")
cols = st.columns(4)
for col, label, value in zip(cols,
        ["Accounts reviewed", "Accounts flagged", "No findings", "Multiple findings"],
        [len(scope), flagged, clear, int((scope.Finding_Count > 1).sum())]):
    col.metric(label, f"{value:,}", border=True)
if len(scope):
    st.caption(f"{clear / len(scope):.2%} of accounts in scope had no findings across the six checks. "
               "Only department and application change these totals.")
else:
    st.info("No accounts in this scope. Choose another department or application.")
    st.stop()

# The exception register has one row per account and failed control.
view = findings[findings.Account_ID.isin(scope.Account_ID)]
if risk != "All":
    view = view[view.Risk_Level == risk]
if control != "All":
    view = view[view.Control_ID == control]
term = query.strip()
if term:
    view = view[view.Account_ID.str.contains(term, case=False, regex=False) |
                view.Employee_ID.str.contains(term, case=False, regex=False)]

st.divider()
st.subheader("Findings")
st.caption("One account can trigger multiple checks. Each finding requires review.")
cols = st.columns(4)
for col, label, value in zip(cols,
        ["Matching findings", "Distinct accounts", "High risk", "Medium risk"],
        [len(view), view.Account_ID.nunique(), (view.Risk_Level == "High").sum(),
         (view.Risk_Level == "Medium").sum()]):
    col.metric(label, f"{value:,}")

if view.empty:
    st.info("No findings match these filters. Use Reset filters to see the full review.")
else:
    left, right = st.columns(2)
    with left:
        st.markdown("**Findings by control**")
        breakdown(view, "Finding", 340)
    with right:
        st.markdown("**Findings by department**")
        breakdown(view, "Department", 340)

    st.subheader("Exception register")
    fields = ["Control_ID", "Risk_Level", "Finding", "Account_ID", "Employee_ID",
              "Department", "Application", "Recommendation", "Access_Level",
              "Account_Status", "Employment_Status", "Approval_Status", "Last_Login",
              "Days_Inactive", "Can_Create_Payment", "Can_Approve_Payment", "Reference_Account"]
    register = view[fields].sort_values(["Risk_Level", "Control_ID", "Account_ID"]).copy()
    # A comparison account is evidence for duplicate findings only.
    register.loc[register.Control_ID != "ITGC-04", "Reference_Account"] = None
    st.dataframe(register, hide_index=True, width="stretch")
    report = build_report(scope, register, audit_date, dept, app, risk, control, term)
    st.download_button("Download Excel audit report", report,
                       f"AuditLens_{audit_date:%Y-%m-%d}.xlsx",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    st.download_button("Download filtered CSV", register.to_csv(index=False).encode("utf-8-sig"),
                       "auditlens_findings.csv", "text/csv")

with st.expander("Review policy and limitations"):
    st.write("This simulation reviews enabled accounts. An account is dormant after more than "
             "90 days without a login. For duplicate employee/application pairs, the lowest "
             "account ID is the comparison reference. It does not establish legitimate ownership. "
             "Unmatched HR means no employee record was found. Payment conflicts are tested "
             "within individual accounts. Severity is provisional and requires human review.")
    for code, (name, severity, action) in CONTROLS.items():
        st.markdown(f"**{code} · {name} ({severity})** — {action}")
