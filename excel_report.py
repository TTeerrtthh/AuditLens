"""Create an in-memory Excel snapshot from AuditLens dashboard data."""
from io import BytesIO
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.formatting.rule import CellIsRule
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from audit_engine import CONTROLS


def fill(color):
    return PatternFill("solid", fgColor=color)


def build_report(scope, register, audit_date, department, application, risk, control, search):
    """Scope holds one row per account. Register holds one row per matching finding."""
    book = Workbook()
    book.remove(book.active)

    def sheet(name, subtitle, widths, headers):
        ws = book.create_sheet(name)
        ws.sheet_view.showGridLines = False
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.page_setup.orientation = "landscape"
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
        ws.print_title_rows = "1:4"
        ws.freeze_panes = "B5"
        ws.sheet_properties.tabColor = "087F79"
        for i, width in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(i)].width = width
        for row, label, color, size in [
            (1, "AuditLens   /   " + name, "132F48", 16),
            (2, subtitle, "24516B", 11)]:
            ws.merge_cells(start_row=row, end_row=row, start_column=1, end_column=len(widths))
            cell = ws.cell(row, 1, label)
            cell.font = Font(color="FFFFFF", bold=True, size=size)
            cell.fill = fill(color)
            cell.alignment = Alignment(vertical="center", indent=1, wrap_text=True)
            ws.row_dimensions[row].height = 34
        for i, label in enumerate(headers, 1):
            cell = ws.cell(4, i, label)
            cell.font = Font(color="FFFFFF", bold=True)
            cell.fill = fill("08736E")
            cell.alignment = Alignment(vertical="center", wrap_text=True, indent=1)
        ws.row_dimensions[4].height = 32
        return ws

    def write(ws, values, height=34):
        ws.append(list(values))
        n = ws.max_row
        ws.row_dimensions[n].height = height
        for cell in ws[n]:
            if cell.data_type == "f":  # Treat search input as text, never as an Excel formula.
                cell.data_type = "s"
            cell.fill = fill("EDF5FA" if n % 2 else "F8FAFC")
            cell.font = Font(color="16374D", bold=cell.column == 1)
            cell.alignment = Alignment(vertical="center", wrap_text=True, indent=1)
            if isinstance(cell.value, int) and not isinstance(cell.value, bool):
                cell.number_format = "#,##0"
            if cell.is_date:
                cell.number_format = "dd mmm yyyy"

    def highlight(ws, col):
        for level, bg, fg in [("High","FDE2DC","922918"), ("Medium","FFF0C7","824A00")]:
            ws.conditional_formatting.add(f"{col}5:{col}{ws.max_row}", CellIsRule(
                operator="equal", formula=[f'"{level}"'], fill=fill(bg), font=Font(color=fg, bold=True)))

    summary = sheet("Executive summary",
        f"FinTrust Financial Services   /   Synthetic data   /   Review date {audit_date:%d %b %Y}",
        [32, 31, 65], ["Measure", "Value", "Interpretation"])
    counts = scope.Finding_Count
    rows = [
        ("Department", department, "Department and application define the account population."),
        ("Application", application, "Each account is counted once in the population."),
        ("Accounts reviewed", len(scope), "The six checks flag enabled accounts only."),
        ("Accounts flagged", int((counts > 0).sum()), "At least one finding before finding filters."),
        ("No findings", int((counts == 0).sum()), "No rule triggered. This does not establish compliance."),
        ("Multiple findings", int((counts > 1).sum()), "Included in accounts flagged."),
        ("Findings in scope", int(counts.sum()), "Before risk, control and ID filters."),
        ("Risk filter", risk, "The next three filters affect the register and control totals."),
        ("Control filter", control, "Zero matches can result from a filter."),
        ("ID search", search or "All", "Partial match on account or employee ID."),
        ("Matching findings", len(register), "One row per matching account and control."),
        ("Distinct accounts", register.Account_ID.nunique(), "Unique accounts in the filtered register."),
        ("High risk", int(register.Risk_Level.eq("High").sum()), "Prioritise for evidence review."),
        ("Medium risk", int(register.Risk_Level.eq("Medium").sum()), "Confirm business need with the owner."),
        ("Review status", "Simulation", "Severity is provisional. Validate evidence before changing access.")]
    for row in rows:
        write(summary, row)
    for n in [7, 8, 15, 16]:
        summary[f"B{n}"].font = Font(size=14, bold=True, color="08736E")

    controls = sheet("Control review", "Matching findings only   /   Risk levels follow the simulated policy",
        [18, 29, 16, 17, 43, 50], ["Control ID", "Finding", "Risk", "Matches", "Test on enabled accounts", "Recommended action"])
    tests = {
        "ITGC-01": "HR employment status is Resigned.",
        "ITGC-02": "Admin rights lack an Approved record.",
        "ITGC-03": "Last login was more than 90 days before the review.",
        "ITGC-04": "Another account has a lower ID for the same employee and application. Verify both.",
        "ITGC-05": "Employee ID has no matching HR record.",
        "ITGC-06": "One account can both create and approve payments."}
    for code, (title, level, action) in CONTROLS.items():
        write(controls, [code, title, level, int(register.Control_ID.eq(code).sum()), tests[code], action], 65)
    highlight(controls, "C")
    controls.auto_filter.ref = f"A4:F{controls.max_row}"

    fields = ["Account_ID","Control_ID","Risk_Level","Finding","Employee_ID","Department",
              "Application","Recommendation","Access_Level","Account_Status","Employment_Status",
              "Approval_Status","Last_Login","Days_Inactive","Can_Create_Payment",
              "Can_Approve_Payment","Reference_Account"]
    details = sheet("Exception register",
        "Filtered snapshot   /   Reference account applies to extra accounts only. Record follow-up in the last three columns.",
        [18,17,16,30,18,25,21,49,18,18,21,19,19,16,19,20,22,22,20,38],
        [s.replace("_"," ") for s in fields] + ["Owner","Review status","Evidence / notes"])
    details.freeze_panes = "D5"
    details.page_setup.fitToWidth = 3
    for record in register[fields].itertuples(index=False, name=None):
        write(details, [*record, None, "Open", None], 56)
    if len(register):
        highlight(details, "C")
        details.auto_filter.ref = f"A4:T{details.max_row}"
        status = DataValidation(type="list", formula1='"Open,In review,Remediated,Accepted,False positive"',
                                showErrorMessage=True)
        details.add_data_validation(status)
        status.add(f"S5:S{details.max_row}")
    output = BytesIO()
    book.save(output)
    return output.getvalue()
