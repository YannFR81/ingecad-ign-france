# SPDX-License-Identifier: GPL-3.0-or-later
"""IGN France, interactive: GEOREFIGN and ORTHOIGN, prompting the way
AutoCAD prompts (command line, keywords in square brackets). Every message
goes through tr(): English here, French and Spanish in i18n/."""
from __future__ import annotations

import datetime

from core.georef import Georef, SetGeorefCommand, read_georef
from core.i18n import tr
from tools.base import Tool

from . import ign

_terrain_tools = ign.terreno("tools")
_BoundaryTool = _terrain_tools._BoundaryTool
_document = _terrain_tools._document
_flush_ui = _terrain_tools._flush_ui
_number = _terrain_tools._number


def _units_warning(document) -> str | None:
    """A sentence when the drawing is not in metres (IGN coordinates are)."""
    try:
        code = int(document.doc.header.get("$INSUNITS", 0))
    except (TypeError, ValueError):
        return None
    if code == 6:
        return None
    try:
        from core.units import INSUNIT_NAMES

        name = INSUNIT_NAMES.get(code, str(code)) if isinstance(INSUNIT_NAMES, dict) else str(code)
    except Exception:
        name = str(code)
    return tr("The drawing is in {units}, not metres. Lambert 93 and CC coordinates are "
              "metres: set the drawing units to metres (UNITS).", units=tr(name))


def _extents(document):
    """The extents of the model space entities, or None when it is empty."""
    try:
        from ezdxf import bbox

        box = bbox.extents(document.doc.modelspace(), fast=True)
        if box.has_data:
            return (box.extmin.x, box.extmin.y), (box.extmax.x, box.extmax.y)
    except Exception:
        pass
    return None


class GeorefIgnTool(Tool):
    """GEOREFIGN: declare the drawing's IGN projection, Lambert 93 or CC42
    to CC50 (or a typed EPSG code: 2154, 3942..3950). Offers the one the
    drawing's coordinates suggest."""

    PROMPT = ("Projection [Lambert93/CC42/CC43/CC44/CC45/CC46/CC47/CC48/CC49/CC50/"
              "Latitude/Remove] <{d}>:")
    LATITUDE_PROMPT = "Latitude of the site in decimal degrees:"

    def start(self) -> None:
        self.name = "GEOREFIGN"
        document = _document(self.ctx)
        current = read_georef(document.doc)
        if current is not None:
            if current.crs:
                what = f"{current.crs} ({ign.NAMES.get(current.crs, current.crs)})"
            else:
                what = f"UTM {current.zone_label()} {current.datum}"
            self.ctx.echo(tr("Current projection of the drawing: {what}.", what=what))
        self._current = current
        guess = ign.guess_projection(_extents(document))
        self._default = ign.ign_code(current) or guess or "EPSG:2154"
        if ign.ign_code(current) is None and guess:
            self.ctx.echo(tr("The drawing's coordinates look like {name}.", name=ign.NAMES[guess]))
        self._ask()

    def _ask(self) -> None:
        self._stage = "projection"
        self.prompt(self.PROMPT, d=ign.keyword_of(self._default))

    def wants_raw_text(self) -> bool:
        return True

    def on_option(self, text: str) -> bool:
        if self._stage == "latitude":
            try:
                lat = _number(text)
            except ValueError:
                self.ctx.echo(tr("Cannot read a latitude in {text}.", text=text.strip()))
                self.prompt(self.LATITUDE_PROMPT)
                return True
            if not 41.0 <= lat <= 51.5:
                self.ctx.echo(tr("The CC zones cover metropolitan France, from 41° to 51.5° N."))
                self.prompt(self.LATITUDE_PROMPT)
                return True
            zone = ign.cc_zone_for_latitude(lat)
            self.ctx.echo(tr("Latitude {lat:g}°: zone CC{zone}.", lat=lat, zone=zone))
            self._default = f"EPSG:{3900 + zone}"
            self._ask()
            return True
        if self._stage != "projection":
            return False
        key = self.option(text)
        if key == "L":
            self._stage = "latitude"
            self.prompt(self.LATITUDE_PROMPT)
            return True
        if key == "R":
            self._remove()
            return True
        try:
            code = ign.normalise(key or text)
        except ValueError:
            self.ctx.echo(tr('"{text}" is not an IGN projection: Lambert93, CC42 to CC50, '
                             'or EPSG 2154 / 3942 to 3950.', text=text.strip()))
            self._ask()
            return True
        self._apply(code)
        return True

    def on_enter(self) -> None:
        if self._stage == "projection":
            self._apply(self._default)
        elif self._stage == "latitude":
            self._ask()
        else:
            self.ctx.finish()

    def _remove(self) -> None:
        if self._current is None:
            self.ctx.echo(tr("The drawing is not georeferenced."))
        else:
            self.ctx.execute(SetGeorefCommand(None))
            self.ctx.echo(tr("Georeference removed."))
        self.ctx.finish()

    def _apply(self, code: str) -> None:
        document = _document(self.ctx)
        self.ctx.execute(SetGeorefCommand(Georef(crs=code)))
        self.ctx.echo(tr("Drawing georeferenced: {code}, {name}.", code=code, name=ign.NAMES[code]))
        warning = _units_warning(document)
        if warning:
            self.ctx.echo(warning)
        self.ctx.finish()


class OrthoIgnTool(_BoundaryTool):
    """ORTHOIGN: the HR orthophoto, the infrared one, the Plan IGN map or
    the cadastre of a boundary, a rectangle or the view on screen, asked of
    the Geoplateforme WMS in the drawing's projection, saved beside the
    drawing and inserted on layer IGN-<LAYER> with its source credit."""

    CORNER_PROMPT = "Specify first corner or [View]:"
    RES_PROMPT = "Resolution in metres per pixel or [Layer] <{r}>:"

    def start(self) -> None:
        self.name = "ORTHOIGN"
        self._begin()
        self._layer = ign.LAYERS[ign.DEFAULT_LAYER]
        self._res = self._layer.resolution
        self._clip = True
        document = _document(self.ctx)
        georef = read_georef(document.doc)
        self._crs = ign.ign_code(georef)
        if self._crs is None:
            if georef is None:
                self.ctx.echo(tr("The drawing is not georeferenced: run GEOREFIGN first "
                                 "(Lambert 93 or CC)."))
            else:
                self.ctx.echo(tr("The drawing is neither in Lambert 93 nor in a CC zone: "
                                 "ORTHOIGN asks for the image in the drawing's projection. "
                                 "Run GEOREFIGN, or SATIMAGE for a UTM drawing."))
            self.ctx.finish()
            return
        self.ctx.echo(tr("Projection of the drawing: {code}, {name}.",
                         code=self._crs, name=ign.NAMES[self._crs]))
        warning = _units_warning(document)
        if warning:
            self.ctx.echo(warning)

    # -- the area: a boundary, two corners or the view on screen ----------------------
    def selection_prompt(self) -> str:
        return tr("Select the boundary (Enter for two corners or the view):")

    def on_selection(self, entities: list) -> None:
        """As the Terrain plugin does: the first closed boundary selected,
        else two corners -- with the View option besides."""
        from core.hatch_boundary import boundary_polygon

        for entity in entities:
            polygon = boundary_polygon(entity)
            if polygon is not None and len(polygon) >= 3:
                self._polygon = polygon
                self._after_boundary()
                return
        self._stage = "corner1"
        self.prompt(self.CORNER_PROMPT)

    def _view_rectangle(self):
        """The rectangle of model space shown on screen, or None."""
        window = getattr(self.ctx.services, "window", None)
        view = getattr(getattr(window, "viewport", None), "view", None)
        if view is None or not getattr(view, "scale", 0):
            return None
        if getattr(window, "_active_layout", "Model") != "Model":
            return None
        half_w = view.width / view.scale / 2
        half_h = view.height / view.scale / 2
        x0, x1 = view.cx - half_w, view.cx + half_w
        y0, y1 = view.cy - half_h, view.cy + half_h
        return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]

    def _after_boundary(self) -> None:
        self._ask_res()

    # -- the questions -----------------------------------------------------------------
    def _ask_res(self) -> None:
        self._stage = "res"
        _e0, _n0, w, h = ign.frame(self._polygon, self._res)
        self.ctx.echo(tr("{title}: {w} x {h} px at {res:g} m/px.",
                         title=tr(self._layer.title), w=w, h=h, res=self._res))
        self.prompt(self.RES_PROMPT, r=f"{self._res:g}")

    def _ask_layer(self) -> None:
        self._stage = "layer"
        self.prompt("Layer [Ortho/Infrared/Map/Cadastre] <{n}>:", n=tr(self._layer.title))

    def _ask_clip(self) -> None:
        self._stage = "clip"
        self.prompt("Clip the image to the boundary? [Yes/No] <{d}>:",
                    d=tr("Yes") if self._clip else tr("No"))

    def on_option(self, text: str) -> bool:
        stage = self._stage
        if stage == "corner1":
            if self.option(text) != "V":
                return False
            rect = self._view_rectangle()
            if rect is None:
                self.ctx.echo(tr("The view is read in model space only."))
                self.prompt(self.CORNER_PROMPT)
                return True
            self._polygon = rect
            (x0, y0), (x1, y1) = rect[0], rect[2]
            self.ctx.echo(tr("Area of the view: {w:.0f} x {h:.0f} m.", w=x1 - x0, h=y1 - y0))
            self._after_boundary()
            return True
        if stage == "res":
            if self.option(text) == "L":
                self._ask_layer()
                return True
            try:
                res = _number(text)
                if not 0.05 <= res <= 100:
                    raise ValueError(text)
            except ValueError:
                self.ctx.echo(tr("The resolution is a number of metres per pixel, from 0.05 to 100."))
                self.prompt(self.RES_PROMPT, r=f"{self._res:g}")
                return True
            self._res = res
            if self._size_ok():
                self._ask_clip()
            return True
        if stage == "layer":
            key = self.option(text)
            if key not in ign.LAYERS:
                self.ctx.echo(tr('Unknown layer "{text}": Ortho, Infrared, Map or Cadastre.',
                                 text=text.strip()))
                self._ask_layer()
                return True
            self._layer = ign.LAYERS[key]
            self._res = self._layer.resolution
            self._ask_res()
            return True
        if stage == "clip":
            key = self.option(text)
            if key not in ("Y", "N"):
                self._ask_clip()
                return True
            self._clip = key == "Y"
            self._run()
            return True
        return False

    def on_enter(self) -> None:
        if self._stage == "res":
            if self._size_ok():
                self._ask_clip()
        elif self._stage == "layer":
            self._ask_res()
        elif self._stage == "clip":
            self._run()
        else:
            self.ctx.finish()

    def _size_ok(self) -> bool:
        _e0, _n0, w, h = ign.frame(self._polygon, self._res)
        if w * h > ign.MAX_PIXELS:
            self.ctx.echo(tr("{w} x {h} px is too much: raise the resolution or shrink the area.",
                             w=w, h=h))
            self.prompt(self.RES_PROMPT, r=f"{self._res:g}")
            return False
        return True

    def _run(self) -> None:
        document = _document(self.ctx)
        _e0, _n0, w, h = ign.frame(self._polygon, self._res)
        title = tr(self._layer.title)
        self.ctx.echo(tr("Fetching {title} ({w} x {h} px, {n} request(s)) from the IGN "
                         "Geoplateforme...", title=title, w=w, h=h, n=ign.block_count(w, h)))
        _flush_ui()

        def progress(k, total):
            if total > 1:
                self.ctx.echo(tr("  block {k}/{total}", k=k, total=total))
                _flush_ui()

        if self._clip and ign.is_frame_rectangle(self._polygon, self._res):
            self._clip = False                  # a rectangle already fills the image
        try:
            placement = ign.ign_image(self._layer, self._crs, self._polygon, self._res,
                                      self._clip, progress)
        except ign.WmsError as exc:
            self.ctx.echo(tr("Could not get the image: {error}", error=exc))
            self.ctx.finish()
            return
        actions = ign.terreno("actions")
        path = actions.image_path(document, f"ign-{self._layer.id}", ign.file_extension(placement))
        date_text = datetime.date.today().isoformat()
        try:
            command = ign.insert_image(document, placement, path, self._polygon, self._clip,
                                       self._layer, self._crs, date_text)
        except OSError as exc:
            self.ctx.echo(tr("Could not write the image file: {error}", error=exc))
            self.ctx.finish()
            return
        self.ctx.execute(command)
        self.ctx.echo(tr("{title}: {w} x {h} px at {res:g} m/px on layer {layer}, file {path}.",
                         title=title, w=placement.width, h=placement.height,
                         res=placement.pixel_size, layer=ign.layer_name(self._layer), path=path))
        self.ctx.echo(tr("Source credit the licence asks for, kept on the drawing: {attribution}",
                         attribution=ign.ATTRIBUTION))
        self.ctx.finish()


TOOL_CLASSES = {"GEOREFIGN": GeorefIgnTool, "ORTHOIGN": OrthoIgnTool}
