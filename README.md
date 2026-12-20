# AuditLens | IT general controls for user access

[![Live Demo](https://img.shields.io/badge/Live_Demo-Streamlit-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](https://auditlens-itgc.streamlit.app/)

AuditLens is a Python and Streamlit portfolio project that checks whether application access is consistent with employment records, approvals and a simulated access policy. It uses synthetic data for a fictional financial services company. No credentials or external data are required.

## Review results

The sample snapshot dated 1 December 2026 contains 5,000 HR records and 5,040 accounts across five applications. The generator deliberately includes exceptions to exercise each rule.

**180 findings affected 172 accounts.** Eight accounts triggered two rules each. The other 4,868 accounts had no findings under these checks. Risk ratings are provisional, with 105 high and 75 medium findings.

| ID | What triggers a finding on an enabled account | Risk | Findings |
| --- | --- | --- | ---: |
| ITGC-01 | HR lists the employee as resigned | High | 20 |
| ITGC-02 | Admin access lacks an approved record | High | 40 |
| ITGC-03 | Last login was more than 90 days ago | Medium | 50 |
| ITGC-04 | Another account for the same employee and application has a lower ID | Medium | 25 |
| ITGC-05 | Employee ID has no matching HR record | High | 15 |
| ITGC-06 | The same account can create and approve payments | High | 30 |

## Run locally

Use Python 3.12 or 3.13. From the project folder in Windows PowerShell, run:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

On macOS or Linux, use `python3` to create the environment and `.venv/bin/python` for the remaining commands.

## Reproduce a review

1. Select **Information Technology** and **ERP**. The scope contains 135 accounts, five of which have findings.
2. Choose **High** under risk level. Two findings remain in the register. The account totals stay fixed because severity filters findings within the selected population.
3. Select **ITGC-01**. Inspect the account and employment status together. Confirm the exit date with HR and request evidence of access removal before closing the finding.
4. Export the filtered CSV or Excel report. The workbook contains an executive summary, control review and exception register with follow-up fields. Edits in Excel stay in that workbook.

## Implementation

- `data_generator.py` creates reproducible HR, access and approval records with a fixed random seed.
- `audit_engine.py` uses left joins to retain accounts missing HR or approval records. Independent checks preserve multiple findings for one account.
- `app.py` separates account scope from finding filters and displays Plotly charts and the register.
- `excel_report.py` builds the workbook in memory using OpenPyXL.
- `test_audit.py` checks sample totals, the inactivity boundary, payment conflicts and workbook reconciliation.

Run the tests with `python -m unittest -v` in the activated environment.

## Limitations

This simulation covers a single snapshot. It cannot establish whether controls operated throughout a period. The lowest account ID is only a comparison reference. Payment conflicts are checked within one account and may miss permissions split across accounts. Reviewers must validate exceptions and approvals before taking action.
