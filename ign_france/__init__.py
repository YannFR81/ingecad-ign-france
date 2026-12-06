# SPDX-License-Identifier: GPL-3.0-or-later
"""IGN France -- the French IGN projections and imagery in IngeCAD.

GEOREFIGN declares the drawing's projection: Lambert 93 (EPSG:2154) or a
conformal conic CC42 to CC50 (EPSG:3942 to 3950), guessed from the
drawing's coordinates or from the site's latitude. The declaration is
GEOREF's own (``core.georef``), so LATLON, SATIMAGE, the DEM commands and
the KML import and export of the Terrain plugin use it as it is.

ORTHOIGN puts under the plan the HR orthophoto (20 cm), the colour
infrared one, the Plan IGN map or the cadastre of a boundary, a rectangle
or the view on screen, asked of the Geoplateforme WMS directly in the
drawing's projection (no resampling), saved beside the drawing and
referenced as a plain IMAGE with its source credit.

It builds on IngeCAD's bundled Terrain plugin (0.8.0 and later): the
geodesy, the boundary picking and the image file placement are its own.
"""
from __future__ import annotations

from pathlib import Path

from core.plugins import SEPARATOR, MenuItem, PluginSpec


def _tool_classes() -> dict:
    from .tools import TOOL_CLASSES

    return dict(TOOL_CLASSES)


PLUGIN = PluginSpec(
    id="ign_france",
    name="IGN France",
    version="0.2.0",
    description="French IGN projections (Lambert 93, CC42 to CC50) and the IGN "
                "Geoplateforme HR orthophoto, infrared, Plan IGN map or cadastre under the "
                "plan, in the drawing's projection.",
    tools=_tool_classes(),
    aliases={"GIGN": "GEOREFIGN", "OIGN": "ORTHOIGN"},
    menu=(
        MenuItem("Georeference in Lambert 93 / CC...", "GEOREFIGN"),
        SEPARATOR,
        MenuItem("IGN orthophoto, map or cadastre...", "ORTHOIGN"),
    ),
    i18n_dir=Path(__file__).parent / "i18n",
)
