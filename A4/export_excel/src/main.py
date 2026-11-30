#def analyse(model):
 #   """Return a starter window count, not a compliance assessment."""
  #  windows = model.by_type("IfcWindow")
   # return {"window_count": len(windows)}
    
"""Extract glazing from an IFC model and calculate EPD-based GWP totals.

The runner opens the IFC once and passes the model to analyse(model).
Geometry returned by IfcOpenShell is already in metres. IFC property
width/height values are converted using the IFC project unit scale.
"""

from collections import defaultdict
from pathlib import Path
import re

import numpy as np
import ifcopenshell.geom
import ifcopenshell.util.element
import ifcopenshell.util.unit
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter


# Edit these project-level assumptions when you run the analysis.
HEATED_FLOOR_AREA_M2 = 10000.0
REFERENCE_PERIOD_YEARS = 50.0

def _export_excel(elements, grouped_data, output_path):
    """Create the editable EPD input workbook. A4 and A5 are intentionally omitted."""
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "GWP Analysis"
    detail_sheet = workbook.create_sheet("IFC Elements")

    sheet["A1"] = "WINDOW AND GLAZING - GWP ANALYSIS"
    sheet["A1"].font = Font(bold=True, size=16, color="1F4E78")
    sheet["A3"] = "Project inputs"
    sheet["A3"].font = Font(bold=True)
    sheet["A4"], sheet["B4"] = "Heated floor area (m²)", HEATED_FLOOR_AREA_M2
    sheet["A5"], sheet["B5"] = "Reference period (years)", REFERENCE_PERIOD_YEARS
    input_fill = PatternFill("solid", fgColor="FFF2CC")
    for address in ("B4", "B5"):
        sheet[address].fill = input_fill
    sheet["A7"] = "EPD inputs - enter values in kg CO₂-eq/m²"
    sheet["A7"].font = Font(bold=True)

    headers = ["Category", "Type", "Material", "Width (m)", "Height (m)", "Depth (m)", "Count", "Area (m²)", "A1-A3", "C3", "C4", "Total GWP (kg CO₂-eq)"]
    header_row, start_row = 9, 10
    for column, value in enumerate(headers, 1):
        sheet.cell(header_row, column, value)
    _style_header(sheet, header_row, len(headers))

    for row, item in enumerate(grouped_data, start_row):
        values = [item["Category"], item["Type"], item["Material"], item["Width"], item["Height"], item["Depth"], item["Count"], item["Area"], 0, 0, 0]
        for column, value in enumerate(values, 1):
            cell = sheet.cell(row, column, value)
            cell.border = Border(bottom=Side(style="thin", color="D9E1F2"))
            if column in (9, 10, 11):
                cell.fill = input_fill
        sheet.cell(row, 12, f"=H{row}*SUM(I{row}:K{row})")

    end_row = start_row + len(grouped_data) - 1
    total_row = max(end_row + 2, start_row + 1)
    sheet.cell(total_row, 1, "TOTAL")
    sheet.cell(total_row, 7, f"=SUM(G{start_row}:G{end_row})" if grouped_data else "=0")
    sheet.cell(total_row, 8, f"=SUM(H{start_row}:H{end_row})" if grouped_data else "=0")
    sheet.cell(total_row, 12, f"=SUM(L{start_row}:L{end_row})" if grouped_data else "=0")
    total_fill = PatternFill("solid", fgColor="D9EAD3")
    for column in range(1, 13):
        sheet.cell(total_row, column).fill = total_fill
        sheet.cell(total_row, column).font = Font(bold=True)

    summary_row = total_row + 3
    summary = [
        ("Total GWP (kg CO₂-eq)", f"=L{total_row}"),
        ("GWP per heated floor area (kg CO₂-eq/m²)", f"=B{summary_row}/B4"),
        ("GWP per m² per year (kg CO₂-eq/m²/year)", f"=B{summary_row}/B4/B5"),
    ]
    for offset, (label, formula) in enumerate(summary):
        sheet.cell(summary_row + offset, 1, label).font = Font(bold=True)
        sheet.cell(summary_row + offset, 2, formula).number_format = "0.000"

    detail_headers = ["GlobalId", "Category", "Name", "Type", "Material", "Width (m)", "Height (m)", "Depth (m)", "Area (m²)"]
    for column, value in enumerate(detail_headers, 1):
        detail_sheet.cell(1, column, value)
    _style_header(detail_sheet, 1, len(detail_headers))
    for row, item in enumerate(elements, 2):
        values = [item["GlobalId"], item["Category"], item["Name"], item["Type"], item["Material"], item["Width"], item["Height"], item["Depth"], item["Area"]]
        for column, value in enumerate(values, 1):
            detail_sheet.cell(row, column, value)

    for current_sheet in (sheet, detail_sheet):
        current_sheet.freeze_panes = "A10" if current_sheet is sheet else "A2"
        current_sheet.auto_filter.ref = current_sheet.dimensions
        for column_cells in current_sheet.columns:
            max_length = max((len(str(cell.value or "")) for cell in column_cells), default=10)
            current_sheet.column_dimensions[get_column_letter(column_cells[0].column)].width = min(max(max_length + 2, 12), 38)
    sheet.row_dimensions[header_row].height = 34
    for row in range(start_row, end_row + 1):
        for column in (4, 5, 6, 8, 9, 10, 11, 12):
            sheet.cell(row, column).number_format = "0.000"
    for row in range(2, len(elements) + 2):
        for column in range(6, 10):
            detail_sheet.cell(row, column).number_format = "0.000"

    output_path.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(output_path)
    return output_path




