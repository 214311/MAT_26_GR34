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



def analyse(model):
    """Analyse glazing in an already-open IFC model and return JSON-safe results."""
    unit_scale = ifcopenshell.util.unit.calculate_unit_scale(model)
    settings = ifcopenshell.geom.settings()
    settings.set(settings.USE_WORLD_COORDS, True)
    elements, processed_ids = [], set()
    geometry_errors = 0

    def add_element(element, category):
        nonlocal geometry_errors
        global_id = getattr(element, "GlobalId", None)
        if not global_id or global_id in processed_ids:
            return
        dimensions = _get_geometry_dimensions(element, settings)
        if dimensions is None and element.is_a("IfcWindow"):
            dimensions = _get_window_property_dimensions(element, unit_scale)
        if dimensions is None:
            geometry_errors += 1
            return
        width, height, depth, area = dimensions
        if area <= 0:
            return
        processed_ids.add(global_id)
        elements.append({
            "GlobalId": str(global_id), "Category": category,
            "Name": str(getattr(element, "Name", None) or "Unnamed"),
            "Type": _element_type(element), "Material": _material_name(element),
            "Width": float(width), "Height": float(height), "Depth": float(depth), "Area": float(area),
        })

    print("Extracting windows...")
    for window in model.by_type("IfcWindow"):
        add_element(window, "Window")

    print("Extracting curtain-wall glazing...")
    for curtain_wall in model.by_type("IfcCurtainWall"):
        for child in _get_descendants(curtain_wall):
            if child.is_a("IfcPlate") and _is_glass(child):
                add_element(child, "Curtain Wall Glazing")
            elif child.is_a("IfcWindow") and _is_glass(child):
                add_element(child, "Curtain Wall Glazing")

    print("Extracting roof glazing...")
    for roof in model.by_type("IfcRoof"):
        for child in _get_descendants(roof):
            if child.is_a("IfcPlate") and _is_glass(child):
                add_element(child, "Roof Glazing")
            elif child.is_a("IfcWindow") and _is_glass(child):
                add_element(child, "Roof Glazing")

    grouped = defaultdict(list)
    for item in elements:
        key = (item["Category"], item["Type"], item["Material"], round(item["Width"], 3), round(item["Height"], 3), round(item["Depth"], 3))
        grouped[key].append(item)

    grouped_data = []
    for key, items in grouped.items():
        category, element_type, material, width, height, depth = key
        grouped_data.append({
            "Category": category, "Type": element_type, "Material": material,
            "Width": width, "Height": height, "Depth": depth,
            "Count": len(items), "Area": float(sum(item["Area"] for item in items)),
        })
    grouped_data.sort(key=lambda item: (item["Category"], item["Type"], item["Material"]))

    project_root = Path(__file__).resolve().parents[2]
    excel_path = project_root / "glazing_gwp" / "results" / "Windows_GWP_Analysis.xlsx"
    _export_excel(elements, grouped_data, excel_path)

    total_area = float(sum(item["Area"] for item in elements))
    print(f"Extraction complete: {len(elements)} elements, {len(grouped_data)} groups, {geometry_errors} geometry errors.")
    print(f"Total extracted glazing area: {total_area:.3f} m²")
    print(f"Excel workbook created: {excel_path}")

    return {
        "analysis": "glazing_gwp",
        "element_count": len(elements),
        "group_count": len(grouped_data),
        "geometry_errors": geometry_errors,
        "total_glazing_area_m2": total_area,
        "heated_floor_area_m2": float(HEATED_FLOOR_AREA_M2),
        "reference_period_years": float(REFERENCE_PERIOD_YEARS),
        "epd_phases": ["A1-A3", "C3", "C4"],
        "excel_workbook": str(excel_path),
        "groups": grouped_data,
        "elements": elements,
        "limitations": [
            "Areas are based on axis-aligned geometry bounding boxes, not exact glass surface areas.",
            "GlobalId deduplication does not detect different IFC elements representing the same physical pane.",
            "Check the IFC model for overlapping IfcWindow and IfcPlate representations before using totals.",
            "Enter EPD values in the yellow Excel cells using a functional unit consistent with the extracted area.",
        ],
    }


