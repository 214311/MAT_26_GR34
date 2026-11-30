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


def _get_window_property_dimensions(element, unit_scale):
    """Fallback for IfcWindow instances without usable representation geometry."""
    try:
        width = getattr(element, "OverallWidth", None)
        height = getattr(element, "OverallHeight", None)
        if width is not None and height is not None:
            width, height = float(width) * unit_scale, float(height) * unit_scale
            if width > 0 and height > 0:
                return width, height, 0.0, width * height
    except (TypeError, ValueError):
        pass
    return None


