"""AuditLens: six access-control tests for the fictional FinTrust dataset.

run_audit returns (accounts, findings). Accounts has one row per account.
Findings has one row per account/control pair and is for human review.
Risk levels and the 90-day threshold are simulated policy choices.
"""

import pandas as pd

# Each rule has a short name, a provisional severity and a suggested follow-up.
CONTROLS = {
    "ITGC-01": ("Former employee access", "High",
                "Confirm the exit date with HR and request removal of remaining access."),
    "ITGC-02": ("Unapproved admin access", "High",
                "Verify approval evidence and remove unjustified admin privileges."),
    "ITGC-03": ("Dormant account", "Medium",
                "Ask the owner to confirm business need and disable unused accounts."),
    "ITGC-04": ("Extra account", "Medium",
                "Confirm whether both accounts are needed before removing any access."),
    "ITGC-05": ("Orphan account", "High",
                "Reconcile the account with HR and confirm ownership with IT."),
    "ITGC-06": ("Conflicting payment permissions", "High",
                "Separate payment creation and approval or document an approved exception."),
}


def run_audit(employees, access, approvals, audit_date):
    """Evaluate a snapshot in the format produced by generate_data()."""
    # Start with IT records. An inner join would silently discard orphan accounts.
    accounts = access.merge(
        employees, on="Employee_ID", how="left", validate="many_to_one",
        indicator="HR_Match"
    )
    accounts = accounts.merge(
        approvals, on="Account_ID", how="left", validate="one_to_one"
    )
    accounts["Department"] = accounts["Department"].fillna("Unmatched HR")
    accounts["Approval_Status"] = accounts["Approval_Status"].fillna("Missing")
    accounts["Days_Inactive"] = (
        pd.Timestamp(audit_date) - pd.to_datetime(accounts["Last_Login"])
    ).dt.days

    enabled = accounts["Account_Status"].eq("Enabled")
    admin = accounts["Access_Level"].eq("Admin")
    unmatched = accounts["HR_Match"].eq("left_only")

    # Review only enabled accounts for duplicates. The smallest ID is the
    # comparison reference, not proof that this account is legitimate.
    active = accounts.loc[enabled].sort_values("Account_ID")
    reference = active.groupby(["Employee_ID", "Application"])["Account_ID"].transform("first")
    accounts["Reference_Account"] = reference.reindex(accounts.index)
    extra = enabled & accounts["Account_ID"].ne(accounts["Reference_Account"])

    # One Boolean Series per rule. Independent tests preserve overlapping findings.
    checks = {
        "ITGC-01": enabled & accounts["Employment_Status"].eq("Resigned"),
        "ITGC-02": enabled & admin & accounts["Approval_Status"].ne("Approved"),
        "ITGC-03": enabled & accounts["Days_Inactive"].gt(90),
        "ITGC-04": extra,
        "ITGC-05": enabled & unmatched,
        "ITGC-06": enabled & accounts["Can_Create_Payment"] & accounts["Can_Approve_Payment"],
    }

    # Retain evidence so a reviewer can trace each finding to a source record.
    results = []
    for control_id, mask in checks.items():
        title, risk, action = CONTROLS[control_id]
        matched = accounts.loc[mask].copy()
        matched["Control_ID"] = control_id
        matched["Finding"] = title
        matched["Risk_Level"] = risk
        matched["Recommendation"] = action
        results.append(matched)

    findings = pd.concat(results, ignore_index=True)
    counts = findings["Account_ID"].value_counts()
    accounts["Finding_Count"] = accounts["Account_ID"].map(counts).fillna(0).astype(int)
    return accounts, findings


if __name__ == "__main__":
    from data_generator import generate_data

    accounts, findings = run_audit(*generate_data())
    print("AuditLens | Simulated access review")
    print("Accounts reviewed:", len(accounts))
    print("Total findings:", len(findings))
    print("Unique accounts flagged:", findings["Account_ID"].nunique())
    print("Accounts with multiple findings:", (accounts["Finding_Count"] > 1).sum())
    print("Accounts with no findings:", (accounts["Finding_Count"] == 0).sum())
    print()
    for control_id, (title, risk, _) in CONTROLS.items():
        total = findings["Control_ID"].eq(control_id).sum()
        print(f"{control_id}  {title} ({risk}): {total}")
    print("\nFindings by risk level")
    print(findings["Risk_Level"].value_counts().to_string())
