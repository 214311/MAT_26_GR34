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


def _get_descendants(element):
    """Recursively return decomposed children without repeating GlobalIds."""
    descendants, visited = [], set()

    def collect(parent):
        try:
            children = ifcopenshell.util.element.get_decomposition(parent) or []
        except Exception:
            children = []
        for child in children:
            global_id = getattr(child, "GlobalId", None)
            if global_id and global_id in visited:
                continue
            if global_id:
                visited.add(global_id)
            descendants.append(child)
            collect(child)

    collect(element)
    return descendants



