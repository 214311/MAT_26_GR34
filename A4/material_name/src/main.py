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


def _material_name(element):
    """Return a readable material name where the IFC provides one."""
    try:
        material = ifcopenshell.util.element.get_material(element)
        if material is None:
            return "Unknown"
        if material.is_a("IfcMaterial"):
            return material.Name or "Unknown"
        names = []
        for item in getattr(material, "Materials", []) or []:
            if getattr(item, "Name", None):
                names.append(item.Name)
        if names:
            return ", ".join(names)
        layer_set = getattr(material, "ForLayerSet", None)
        if layer_set:
            for layer in getattr(layer_set, "MaterialLayers", []) or []:
                mat = getattr(layer, "Material", None)
                if mat and getattr(mat, "Name", None):
                    names.append(mat.Name)
        return ", ".join(names) if names else (getattr(material, "Name", None) or "Unknown")
    except Exception:
        return "Unknown"


