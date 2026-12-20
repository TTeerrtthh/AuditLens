"""Run with python -m unittest -v."""
import unittest
from io import BytesIO
import pandas as pd
from openpyxl import load_workbook
from data_generator import generate_data
from audit_engine import run_audit
from excel_report import build_report


class AuditTests(unittest.TestCase):
    def test_snapshot(self):
        accounts, findings = run_audit(*generate_data())
        self.assertEqual(len(accounts), 5040)
        self.assertEqual(findings.Account_ID.nunique(), 172)
        self.assertEqual((accounts.Finding_Count > 1).sum(), 8)
        self.assertEqual(findings.Risk_Level.value_counts().to_dict(), {"High": 105, "Medium": 75})
        self.assertEqual(findings.groupby("Control_ID").size().tolist(), [20, 40, 50, 25, 15, 30])

    def test_inactivity_boundary(self):
        hr, access, approvals, date = generate_data()
        for days, expected in [(90, False), (91, True)]:
            access.loc[0, "Last_Login"] = date - pd.Timedelta(days=days)
            _, findings = run_audit(hr, access, approvals, date)
            rules = findings.loc[findings.Account_ID == access.loc[0, "Account_ID"], "Control_ID"]
            self.assertEqual("ITGC-03" in rules.values, expected)

    def test_payment_conflict(self):
        hr, access, approvals, date = generate_data()
        access.loc[0, "Can_Create_Payment"] = True
        for can_approve in (False, True):
            access.loc[0, "Can_Approve_Payment"] = can_approve
            _, findings = run_audit(hr, access, approvals, date)
            rules = findings.loc[findings.Account_ID == access.loc[0, "Account_ID"], "Control_ID"]
            self.assertEqual("ITGC-06" in rules.values, can_approve)

    def test_filtered_workbook(self):
        inputs = generate_data()
        accounts, findings = run_audit(*inputs)
        high = findings[findings.Risk_Level == "High"]
        data = build_report(accounts, high, inputs[-1], "All", "All", "High", "All", "")
        summary, controls, register = load_workbook(BytesIO(data)).worksheets
        self.assertEqual(summary["B8"].value, 172)
        self.assertEqual(summary["B15"].value, 105)
        self.assertEqual(summary["B16"].value, 102)
        self.assertEqual(sum(cell.value for cell in controls["D"][4:]), register.max_row - 4)
        self.assertEqual(register.max_row - 4, 105)
