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


def _get_geometry_dimensions(element, settings):
    """Return approximate bbox dimensions and plan area in metres."""
    try:
        shape = ifcopenshell.geom.create_shape(settings, element)
        vertices = np.asarray(shape.geometry.verts, dtype=float).reshape(-1, 3)
        if vertices.size == 0:
            return None
        dimensions = np.sort(vertices.max(axis=0) - vertices.min(axis=0))[::-1]
        width, height, depth = (float(value) for value in dimensions)
        if width <= 0 or height <= 0:
            return None
        return width, height, depth, width * height
    except Exception:
        return None
