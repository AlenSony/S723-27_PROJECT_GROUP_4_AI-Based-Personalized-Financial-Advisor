"""In-memory documents. Both formats use the exact same report and tax rows."""
from io import BytesIO
from decimal import Decimal
import re

from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas

INK, GREEN, MUTED = "18332F", "08775F", "495E5B"


def _title(r):
    return f"FY {r['year']}-{str(r['year'] + 1)[2:]}   /   {r['occupation']}   /   Age {r['age']}"


def _summary(r):
    t = r["totals"]
    c = r["comparison"]
    yield "Financial year", _title(r)
    yield "Statement coverage", f"Active months {t['months']}/12, account labels {t['accounts']}"
    yield "Transactions", t["count"]
    for key in ("credits", "debits", "income", "spending", "excluded", "flagged", "recurring"):
        yield key.title(), t[key]
    yield "Unresolved credits", r["receipts"]["Review"]
    yield "Lower estimated liability", (c["lower"] if c else "Review required")
    if c:
        yield "Difference", c["savings"]
    for k, v in r["inputs"].items():
        yield k.replace("_", " ").title() + " / " + r["input_sources"][k], v if v is not None else "-"


def _sheets(r):
    c = r["comparison"]
    yield "Overview", ["Preliminary analysis in INR", "Result"], list(_summary(r))
    yield "Monthly", ["Month", "Income", "Spending", "Credits", "Debits", "Business receipts"], [
        [month, *[m[k] for k in ("income", "spending", "credits", "debits", "business")]]
        for month, m in r["monthly"].items()]
    yield "Receipts", ["Classification", "Amount"], list(r["receipts"].items())
    yield "Channels", ["Method", "Count", "Credits", "Debits"], [
        [key, val["count"], val["credits"], val["debits"]] for key, val in r["methods"].items()]
    if c:
        yield "Tax", ["Rebate section " + r["rebate_section"], "Old regime", "New regime"], [
            [label, c["old"][key], c["new"][key]] for key, label in r["tax_lines"].items()]
    yield "Checks", ["Documents, limitations and next steps"], [[s] for s in r["blockers"] + r["notes"]]
    yield "Transactions", ["Date", "Narration", "Payee", "Method", "Category", "Classification",
                           "Credit", "Debit", "Recurring", "Review", "Adjusted"], (
        [t["date"], t["description"], t["name"], t["method"], t["category"], t["kind"],
         None if t["debit"] else t["amount"], t["amount"] if t["debit"] else None,
         "Yes" if t["recurring"] else "", " / ".join(t["reasons"]), "Yes" if t["adjusted"] else ""]
        for t in r["transactions"])


def excel_report(r):
    workbook = Workbook()
    workbook.remove(workbook.active)
    for title, headers, rows in _sheets(r):
        ws = workbook.create_sheet(title)
        ws.freeze_panes = "A2"
        ws.append(headers)
        for index, row in enumerate(rows, 2):
            # Force imported strings to literal text, even if they begin with "=".
            for col, v in enumerate(row, 1):
                cell = ws.cell(index, col, re.sub(r"[\x00-\x08\x0b-\x1f]", "", v) if isinstance(v, str) else v)
                if isinstance(cell.value, str):
                    cell.data_type = "s"
                    cell.alignment = Alignment(wrap_text=True, vertical="center")
                elif isinstance(cell.value, (float, Decimal)):
                    cell.number_format = '#,##0.00'
        for cell in ws[1]:
            cell.fill = PatternFill("solid", fgColor=GREEN)
            cell.font = Font(bold=True, color="FFFFFF")
            ws.column_dimensions[get_column_letter(cell.column)].width = (
                95 if title == "Checks" else 45 if title == "Overview" or cell.value in {"Narration", "Review"}
                else 32 if cell.column == 1 or cell.value in {"Payee", "Category", "Classification"} else 22)
        ws.auto_filter.ref = ws.dimensions
        ws.row_dimensions[1].height = 25
    ws = workbook["Monthly"]
    chart = BarChart()
    chart.type = "col"
    chart.title = "Identified income and spending (INR)"
    chart.add_data(Reference(ws, min_col=2, max_col=3, min_row=1, max_row=13), titles_from_data=True)
    chart.set_categories(Reference(ws, min_col=1, min_row=2, max_row=13))
    chart.width = 24
    ws.add_chart(chart, "A16")
    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


def _format(value):
    return f"{value:,.2f}" if isinstance(value, (Decimal, float)) else f"{value:,}" if isinstance(value, int) else str(value)


def pdf_report(r):
    stream = BytesIO()
    doc = canvas.Canvas(stream, pagesize=A4)
    doc.setTitle("Preliminary tax analysis")
    width, height = A4

    def line(x, y, value, size=10, color=INK, bold=False, right=False):
        doc.setFont("Helvetica-Bold" if bold else "Helvetica", size)
        doc.setFillColor("#" + color)
        (doc.drawRightString if right else doc.drawString)(x, y, _format(value))

    def page(title):
        if doc.getPageNumber() > 1 or title != "Financial summary":
            doc.showPage()
        line(36, height-43, "INDIA    /    PRELIMINARY TAX ANALYSIS", 9, GREEN, True)
        line(width-36, height-43, _title(r), 9, MUTED, right=True)
        line(36, height-80, title, 21, INK, True)
        line(36, 25, "All amounts in INR. Verify with a Chartered Accountant before filing.", 9, MUTED)
        line(width-36, 25, doc.getPageNumber(), 9, MUTED, right=True)
        return height - 112

    def row(y, values, header=False):
        if header:
            doc.setFillColor("#E2F2EC")
            doc.rect(36, y-6, width-72, 20, fill=1, stroke=0)
        line(42, y, values[0], 9, GREEN if header else INK, header)
        for i, item in enumerate(reversed(values[1:])):
            line(width-42-90*i, y, item, 9, INK, header, True)
        return y - 18

    sections = {title: (headers, rows) for title, headers, rows in _sheets(r)}
    y = page("Financial summary")
    for values in list(_summary(r))[1:]:
        y = row(y, values)
    if r["comparison"]:
        y -= 14
        y = row(y, sections["Tax"][0], True)
        for values in sections["Tax"][1]:
            y = row(y, values)
    else:
        for issue in r["blockers"]:
            for text in simpleSplit(issue, "Helvetica", 10, width-80):
                line(40, y, text, 10, GREEN)
                y -= 16
    y = page("Monthly cash flow")
    y = row(y, ["Month", "Income", "Spending", "Credits", "Debits", "Business"], True)
    for values in sections["Monthly"][1]:
        y = row(y, values)
    y -= 8
    line(42, y, "Identified income", 10, GREEN, True)
    line(155, y, "Spending", 10, "A6582E", True)
    peak = max(1, *(max(v[1], v[2]) for v in sections["Monthly"][1]))
    for month, income, spending, *_ in sections["Monthly"][1]:
        y -= 19
        line(42, y, month, 9, MUTED)
        for v, offset, color in [(income, 4, GREEN), (spending, -3, "A6582E")]:
            doc.setFillColor("#" + color)
            doc.rect(105, y+offset, float(v/peak)*440, 5, fill=1, stroke=0)
    y -= 32
    for note in ("Business receipts are separate from income. Use verified net profit for tax.",
                 "Spending excludes transfers, cash withdrawals, investments and card settlements.",
                 "A blank month may indicate missing data. No annual projection was made."):
        line(42, y, note, 9, MUTED)
        y -= 14
    y = page("Receipts and review")
    for section in ("Receipts", "Channels"):
        y = row(y, sections[section][0], True)
        for values in sections[section][1]:
            if y < 66:
                y = page("Payment methods")
                y = row(y, sections[section][0], True)
            y = row(y, values)
        y -= 13
    if y < 260:
        y = page("Review checklist")
    for note in r["blockers"] + r["notes"]:
        for text in simpleSplit(note, "Helvetica", 10, width-84):
            if y < 53:
                y = page("Review checklist")
            line(42, y, text)
            y -= 13
        y -= 5
    y = page("Transaction review")
    for t in r["transactions"]:
        if y < 98:
            y = page("Transaction review")
        label = "Debit" if t["debit"] else "Credit"
        tags = [t["method"], t["kind"]]
        if t["recurring"]:
            tags.append("Recurring")
        if t["adjusted"]:
            tags.append("Adjusted")
        line(40, y, t["date"] + "     " + "   /   ".join(tags), 10, GREEN, True)
        line(width-40, y, f"{label}   {_format(t['amount'])}", 10, INK, True, True)
        details = "   /   ".join(filter(None, [t["category"], t["name"], t["description"]]))
        details = " ".join(details.split()).encode("cp1252", "replace").decode("cp1252")
        line(40, y-14, details[:87] + ("..." if len(details)>87 else ""), 8, MUTED)
        y -= 28
        if t["reasons"]:
            line(40, y, "   /   ".join(t["reasons"]), 9, "A6582E")
            y -= 14
        y -= 11
    doc.save()
    return stream.getvalue()
