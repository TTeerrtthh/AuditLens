"""AuditLens | Synthetic access review for fictional FinTrust Financial Services.

Run directly to preview and verify the data. Import generate_data() to use
the three DataFrames and audit date in the dashboard. No files are written.
"""

import numpy as np
import pandas as pd


def generate_data():
    """Return employees, access, approvals and the fixed audit date."""
    rng = np.random.default_rng(42)
    audit_date = pd.Timestamp("2026-12-01")
    total = 5000
    departments = [
        "Finance", "Human Resources", "Information Technology", "Operations",
        "Risk Management", "Compliance", "Sales", "Customer Support",
    ]
    applications = ["Core Banking", "ERP", "CRM", "HRMS", "Payment Gateway"]

    # HR is the source of truth for employment status.
    employees = pd.DataFrame({
        "Employee_ID": [f"EMP{i:05d}" for i in range(1, total + 1)],
        "Employee_Name": [f"Employee_{i}" for i in range(1, total + 1)],
        "Department": rng.choice(departments, total),
        "Employment_Status": ["Active"] * 4900 + ["Resigned"] * 100,
    })

    # Begin with one account per employee. All baseline logins are recent.
    access = pd.DataFrame({
        "Employee_ID": employees["Employee_ID"].copy(),
        "Application": rng.choice(applications, total),
        "Access_Level": rng.choice(["Standard", "Admin"], total, p=[0.9, 0.1]),
        "Account_Status": ["Enabled"] * 4900 + ["Disabled"] * 100,
        "Last_Login": audit_date - pd.to_timedelta(rng.integers(1, 90, total), unit="D"),
        "Can_Create_Payment": False,
        "Can_Approve_Payment": False,
    })

    # ITGC-01: 20 former employees still have access. .loc includes both ends.
    access.loc[4900:4919, "Account_Status"] = "Enabled"

    # ITGC-03: 50 enabled accounts exceed our 90-day inactivity threshold.
    access.loc[100:149, "Last_Login"] = audit_date - pd.Timedelta(days=120)

    # ITGC-06: 30 accounts can both initiate and approve payments.
    access.loc[200:229, "Application"] = "Payment Gateway"
    access.loc[200:229, ["Can_Create_Payment", "Can_Approve_Payment"]] = True

    # ITGC-04: copy 25 employee/application pairs. .iloc excludes the end.
    duplicates = access.iloc[300:325].copy()

    # ITGC-05: add 15 accounts that cannot be matched to HR.
    orphans = access.iloc[400:415].copy()
    orphans["Employee_ID"] = [f"UNKNOWN{i:03d}" for i in range(1, 16)]
    access = pd.concat([access, duplicates, orphans], ignore_index=True)

    # Even duplicate employee/application pairs have distinct account IDs.
    account_ids = [f"ACC{i:05d}" for i in range(1, len(access) + 1)]
    access.insert(0, "Account_ID", account_ids)

    # ITGC-02: record 40 enabled administrator accounts without approval.
    approvals = pd.DataFrame({
        "Account_ID": access["Account_ID"].copy(),
        "Approval_Status": "Approved",
    })
    admin_mask = access["Access_Level"].eq("Admin") & access["Account_Status"].eq("Enabled")
    unapproved_ids = access.loc[admin_mask, "Account_ID"].head(40)
    approvals.loc[approvals["Account_ID"].isin(unapproved_ids), "Approval_Status"] = "Not Approved"

    return employees, access, approvals, audit_date


def verify_sample(employees, access, approvals, audit_date):
    """Check the teaching dataset only. These counts are not production rules."""
    if (len(employees), len(access), len(approvals)) != (5000, 5040, 5040):
        raise ValueError("Unexpected table sizes.")
    if not employees["Employee_ID"].is_unique or not access["Account_ID"].is_unique:
        raise ValueError("Employee and account primary keys must be unique.")

    # A left join retains accounts even when the HR record is missing.
    rows = access.merge(employees, on="Employee_ID", how="left", validate="many_to_one")
    rows = rows.merge(approvals, on="Account_ID", how="left", validate="one_to_one")
    if rows["Approval_Status"].isna().any():
        raise ValueError("An account is missing its approval record.")

    enabled = rows["Account_Status"].eq("Enabled")
    counts = {
        "ITGC-01 Former employee access": (enabled & rows["Employment_Status"].eq("Resigned")).sum(),
        "ITGC-02 Unapproved admins": (
            enabled & rows["Access_Level"].eq("Admin") & rows["Approval_Status"].eq("Not Approved")
        ).sum(),
        "ITGC-03 Dormant accounts": (enabled & ((audit_date - rows["Last_Login"]).dt.days > 90)).sum(),
        # Count only the extra account in each pair, not both members.
        "ITGC-04 Extra accounts": rows.duplicated(["Employee_ID", "Application"]).sum(),
        "ITGC-05 Orphan accounts": rows["Employment_Status"].isna().sum(),
        "ITGC-06 Conflicting permissions": (
            enabled & rows["Can_Create_Payment"] & rows["Can_Approve_Payment"]
        ).sum(),
    }
    for label, expected in zip(counts, [20, 40, 50, 25, 15, 30]):
        actual = counts[label]
        if actual != expected:
            raise ValueError(f"{label}: expected {expected}, found {actual}")
        print(f"{label}: {actual}")
    print("All 6 sample checks passed.")


if __name__ == "__main__":
    employees, access, approvals, audit_date = generate_data()
    for name, table, column in [
        ("Employee Master", employees, "Employment_Status"),
        ("User Access Records", access, "Account_Status"),
        ("Access Approvals", approvals, "Approval_Status"),
    ]:
        print(f"\n{name}")
        print(table.head().to_string(index=False))
        print(table[column].value_counts().to_string())

    print("\nDATASET SUMMARY")
    print("Total Employees:", len(employees))
    print("Total Accounts:", len(access))
    print("Total Approvals:", len(approvals))
    print("Audit Date:", audit_date.date())
    verify_sample(employees, access, approvals, audit_date)
