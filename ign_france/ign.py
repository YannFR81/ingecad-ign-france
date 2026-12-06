# SPDX-License-Identifier: GPL-3.0-or-later
"""IGN France, headless: the French projections (Lambert 93 and the
conformal conics CC42 to CC50) and the imagery of the IGN Geoplateforme,
asked of its WMS directly in the drawing's projection.

No resampling: the WMS renders the image in EPSG:2154 or EPSG:3942..3950,
so every pixel lands exactly on the drawing's grid, at the resolution asked
for. An area larger than the server renders at once (5010 px) is fetched
in blocks and pasted back together.

Nothing here imports IngeCAD at module level, so the maths and the WMS
requests are testable without the application.
"""
from __future__ import annotations

import importlib
import io
import math
import sys
import urllib.parse
from dataclasses import dataclass

# -- the projections ---------------------------------------------------------------

#: prompt keyword -> EPSG code
PROJECTIONS: dict[str, str] = {"L93": "EPSG:2154"}
PROJECTIONS.update({f"CC{z}": f"EPSG:{3900 + z}" for z in range(42, 51)})
#: EPSG code -> readable name
NAMES: dict[str, str] = {"EPSG:2154": "RGF93 / Lambert 93"}
NAMES.update({f"EPSG:{3900 + z}": f"RGF93 / CC{z}" for z in range(42, 51)})


def normalise(code: str) -> str:
    """``2154``, ``epsg:2154``, ``L93``, ``cc48`` -> ``EPSG:2154`` /
    ``EPSG:3948``; ValueError when it is not a metropolitan IGN projection."""
    text = code.strip().upper().replace(" ", "")
    if text in ("L93", "LAMBERT93", "LAMBERT-93"):
        return "EPSG:2154"
    if text in PROJECTIONS:
        return PROJECTIONS[text]
    if text.startswith("EPSG:"):
        text = text[5:]
    if text.isdigit() and f"EPSG:{text}" in NAMES:
        return f"EPSG:{text}"
    raise ValueError(code)


def ign_code(georef) -> str | None:
    """The IGN EPSG code the drawing declares, or None."""
    if georef is None or not getattr(georef, "crs", ""):
        return None
    try:
        return normalise(georef.crs)
    except ValueError:
        return None


def keyword_of(code: str) -> str:
    """``EPSG:3948`` -> ``CC48``; ``EPSG:2154`` -> ``Lambert93``."""
    if code == "EPSG:2154":
        return "Lambert93"
    return "CC" + str(int(code.split(":")[1]) - 3900)


def cc_zone_for_latitude(lat: float) -> int:
    """The CC zone of a latitude: the one whose standard parallel is
    nearest, bounded to 42..50."""
    return min(50, max(42, int(round(lat))))


def guess_projection(box) -> str | None:
    """The projection the drawing's coordinates suggest
    (``((x0, y0), (x1, y1))``): Lambert 93 (X 0..1.3 Mm, Y 6..7.2 Mm) or a
    CC (X around 1.7 Mm, Y = 0.2 Mm + (zone - 41) Mm). None when nothing
    fits, e.g. an empty drawing around the origin."""
    if box is None:
        return None
    (x0, y0), (x1, y1) = box
    x, y = (x0 + x1) / 2, (y0 + y1) / 2
    if 0 < x < 1_300_000 and 6_000_000 < y < 7_200_000:
        return "EPSG:2154"
    if 1_000_000 < x < 2_400_000 and 700_000 < y < 9_800_000:
        zone = int(round((y - 200_000) / 1_000_000)) + 41
        if 42 <= zone <= 50:
            return f"EPSG:{3900 + zone}"
    return None


# -- the Geoplateforme layers ----------------------------------------------------------

WMS_URL = "https://data.geopf.fr/wms-r/wms"
ATTRIBUTION = "IGN - Géoplateforme (data.geopf.fr), Licence Ouverte Etalab 2.0"
#: the largest side the server renders in one request is 5010 px
BLOCK_PX = 4096
#: beyond this, it is an area or a resolution nobody meant
MAX_PIXELS = 120_000_000


@dataclass(frozen=True)
class IgnLayer:
    key: str                 # the prompt keyword (one letter)
    id: str                  # short, for file and layer names
    title: str               # English; shown through tr()
    wms_name: str
    fmt: str                 # image/jpeg or image/png
    resolution: float        # metres per pixel offered by default
    transparent: bool = False
    color: int = 7           # ACI colour of the drawing layer


LAYERS: dict[str, IgnLayer] = {layer.key: layer for layer in (
    IgnLayer("O", "ortho", "HR orthophoto (BD ORTHO 20 cm)", "HR.ORTHOIMAGERY.ORTHOPHOTOS",
             "image/jpeg", 0.2),
    IgnLayer("I", "irc", "Colour infrared orthophoto (IRC)", "ORTHOIMAGERY.ORTHOPHOTOS.IRC",
             "image/jpeg", 0.2),
    IgnLayer("M", "plan", "Plan IGN map", "GEOGRAPHICALGRIDSYSTEMS.PLANIGNV2", "image/png", 0.5),
    IgnLayer("C", "cadastre", "Cadastre (Parcellaire Express)", "CADASTRALPARCELS.PARCELLAIRE_EXPRESS",
             "image/png", 0.1, transparent=True, color=1),
)}
DEFAULT_LAYER = "O"


def layer_name(layer: IgnLayer) -> str:
    return f"IGN-{layer.id.upper()}"


class WmsError(Exception):
    """A WMS request gave no image; the message says why."""


def getmap_url(layer: IgnLayer, crs: str, e0: float, n0: float, e1: float, n1: float,
               width: int, height: int) -> str:
    """The WMS 1.3.0 GetMap URL. In EPSG:2154 and the CCs the axis order is
    east, north, so the BBOX is minx, miny, maxx, maxy."""
    query = {
        "SERVICE": "WMS", "VERSION": "1.3.0", "REQUEST": "GetMap",
        "LAYERS": layer.wms_name, "STYLES": "", "CRS": crs,
        "BBOX": f"{e0:.3f},{n0:.3f},{e1:.3f},{n1:.3f}",
        "WIDTH": str(width), "HEIGHT": str(height), "FORMAT": layer.fmt,
    }
    if layer.transparent:
        query["TRANSPARENT"] = "TRUE"
    return WMS_URL + "?" + urllib.parse.urlencode(query)


# -- IngeCAD's Terrain plugin (its Placement, image_path and fetch) -------------------------

def terreno(name: str):
    """A module of the bundled Terrain plugin: the instance the window
    loaded when there is one, else the package shipped with IngeCAD."""
    module = sys.modules.get(f"ingecad_plugin_terreno.{name}")
    if module is not None:
        return module
    return importlib.import_module(f"plugins.terreno.{name}")


def fetch(url: str) -> bytes:
    """The bytes at ``url``, through the Terrain plugin's fetch (its user
    agent and error handling)."""
    try:
        return terreno("tiles").fetch_url(url, timeout=120.0)
    except Exception as exc:                       # TileError, OSError...
        raise WmsError(str(exc)) from exc


@dataclass
class Placement:
    """The pixels (row 0 = north) and where they go; the same shape as the
    Terrain plugin's, which is what its insertion understands."""

    image: object                      # PIL.Image
    insert: tuple[float, float]        # lower-left corner, drawing coordinates
    pixel_size: float                  # metres per pixel, square
    zoom: int = 0
    tiles: int = 0

    @property
    def width(self) -> int:
        return self.image.size[0]

    @property
    def height(self) -> int:
        return self.image.size[1]

    @property
    def top(self) -> float:
        return self.insert[1] + self.height * self.pixel_size

    def to_pixel(self, x: float, y: float) -> tuple[float, float]:
        """Drawing point -> pixel coordinates (origin top-left, y down)."""
        return (x - self.insert[0]) / self.pixel_size, (self.top - y) / self.pixel_size

    def clip_boundary(self, polygon) -> list[tuple[float, float]]:
        """The polygon as an IMAGE clip boundary: DXF puts pixel centres at
        integers there, so half a pixel off the edge convention."""
        return [(px - 0.5, py - 0.5) for px, py in (self.to_pixel(x, y) for x, y in polygon)]


# -- the frame and the image ---------------------------------------------------------------

def frame(polygon, res: float) -> tuple[float, float, int, int]:
    """``(e0, n0, width, height)``: the polygon's extents snapped to the
    resolution grid (multiples of ``res``, so that two neighbouring images
    join pixel to pixel)."""
    xs = [p[0] for p in polygon]
    ys = [p[1] for p in polygon]
    e0 = math.floor(min(xs) / res) * res
    n0 = math.floor(min(ys) / res) * res
    width = max(1, math.ceil((max(xs) - e0) / res - 1e-9))
    height = max(1, math.ceil((max(ys) - n0) / res - 1e-9))
    return e0, n0, width, height


def is_frame_rectangle(polygon, res: float) -> bool:
    """True when the polygon is an axis-aligned rectangle that already
    fills the whole image (to a pixel): clipping would only turn a JPEG
    into a much heavier PNG."""
    if len(polygon) != 4:
        return False
    xs = sorted({round(p[0] / res) for p in polygon})
    ys = sorted({round(p[1] / res) for p in polygon})
    return len(xs) == 2 and len(ys) == 2


def block_count(width: int, height: int) -> int:
    return math.ceil(width / BLOCK_PX) * math.ceil(height / BLOCK_PX)


def blocks(e0: float, n0: float, res: float, width: int, height: int):
    """Each WMS request of the mosaic: ``(col, row, w, h, bbox)`` with the
    pixel offset in the mosaic (row 0 = north) and its ground box."""
    top = n0 + height * res
    for row in range(0, height, BLOCK_PX):
        for col in range(0, width, BLOCK_PX):
            w = min(BLOCK_PX, width - col)
            h = min(BLOCK_PX, height - row)
            be0 = e0 + col * res
            bn1 = top - row * res
            yield col, row, w, h, (be0, bn1 - h * res, be0 + w * res, bn1)


def ign_image(layer: IgnLayer, crs: str, polygon, res: float, clip: bool = True,
              progress=None, fetcher=None) -> Placement:
    """The layer's image over the polygon, fetched in blocks and pasted
    together, clipped to the polygon when ``clip`` (transparent around it).
    ``fetcher`` replaces :func:`fetch` (the tests)."""
    from PIL import Image, ImageChops, ImageDraw

    fetcher = fetcher or fetch
    e0, n0, width, height = frame(polygon, res)
    if width * height > MAX_PIXELS:
        raise WmsError(f"{width} x {height} px: raise the resolution or shrink the area")
    mode = "RGBA" if layer.transparent else "RGB"
    mosaic = Image.new(mode, (width, height), (0, 0, 0, 0) if mode == "RGBA" else (255, 255, 255))
    total = block_count(width, height)
    for k, (col, row, w, h, bbox) in enumerate(blocks(e0, n0, res, width, height), start=1):
        data = fetcher(getmap_url(layer, crs, *bbox, w, h))
        try:
            with Image.open(io.BytesIO(data)) as block:
                mosaic.paste(block.convert(mode), (col, row))
        except Exception as exc:
            text = data[:300].decode("utf-8", "replace")
            raise WmsError(f"the server returned no image: {text}") from exc
        if progress is not None:
            progress(k, total)
    placement = Placement(mosaic, (e0, n0), res, 0, total)
    if clip and not is_frame_rectangle(polygon, res):
        mask = Image.new("L", (width, height), 0)
        ImageDraw.Draw(mask).polygon([placement.to_pixel(x, y) for x, y in polygon], fill=255)
        if mosaic.mode == "RGBA":
            alpha = ImageChops.multiply(mosaic.getchannel("A"), mask)
        else:
            alpha = mask
            mosaic = mosaic.convert("RGBA")
        mosaic.putalpha(alpha)
        placement.image = mosaic
    return placement


def save(placement: Placement, path) -> None:
    """JPEG when the image is opaque, PNG when it has transparency."""
    if placement.image.mode == "RGBA":
        placement.image.save(path, format="PNG", optimize=True)
    else:
        placement.image.save(path, format="JPEG", quality=90)


def file_extension(placement: Placement) -> str:
    return ".png" if placement.image.mode == "RGBA" else ".jpg"


# -- into the drawing -------------------------------------------------------------------------

IGN_TAG = "IGN-WMS"


def insert_image(document, placement: Placement, path, polygon, clip: bool, layer: IgnLayer,
                 crs: str, date_text: str):
    """The file written, then ONE undo step: the IMAGE on layer
    IGN-<LAYER> (clipped to the polygon when asked), the source credit the
    licence asks for as a TEXT beside it, and an opaque image sent to the
    back so that the plan stays on top."""
    from core.actions import AddEntityCommand, attach_image
    from core.commands import CompositeCommand, DeferredCommand
    from core.draworder import DrawOrderCommand
    from core.i18n import tr
    from core.layers import NewLayerCommand
    from core.xdata import APPID, ensure_appid

    save(placement, path)
    name = layer_name(layer)
    commands = []
    if name not in document.doc.layers:
        commands.append(NewLayerCommand(name, color=layer.color))
    attach = attach_image(str(path), (placement.width, placement.height), placement.insert,
                          placement.pixel_size)
    attach.layer = name

    def tag(_document):
        from ezdxf.entities import Image

        entity = attach.entity
        ensure_appid(entity.doc)
        entity.set_xdata(APPID, [(1000, IGN_TAG), (1000, layer.wms_name), (1000, crs),
                                 (1040, float(placement.pixel_size)), (1000, date_text)])
        if clip:
            entity.set_boundary_path(placement.clip_boundary(polygon))
            entity.dxf.flags |= Image.USE_CLIPPING_BOUNDARY
        if placement.image.mode == "RGBA":
            entity.dxf.flags |= Image.USE_TRANSPARENCY
        return None

    size = min(placement.width, placement.height) * placement.pixel_size
    height = max(0.5, 0.02 * size)
    caption = tr("{title}: {attribution} ({date})", title=tr(layer.title),
                 attribution=ATTRIBUTION, date=date_text)

    def make_text(msp):
        entity = msp.add_text(caption, height=height)
        entity.set_placement((placement.insert[0] + height, placement.insert[1] + height))
        return entity

    def send_back(_document):
        return DrawOrderCommand([attach.entity], "back")

    commands += [
        attach,
        DeferredCommand("clip and tag", tag),
        AddEntityCommand("IGN-CAPTION", make_text, layer=name),
    ]
    # Only opaque layers go to the back. IngeCAD gives every image sent
    # back the same sort key, and on a tie the last one inserted draws on
    # top: a transparent cadastre sent back would end up hidden under an
    # orthophoto inserted after it.
    if not layer.transparent:
        commands.append(DeferredCommand("send to back", send_back))
    return CompositeCommand("IGN image", commands)
