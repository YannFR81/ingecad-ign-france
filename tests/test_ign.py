# SPDX-License-Identifier: GPL-3.0-or-later
"""The headless side of ign_france: projections, frames, WMS requests and
the block mosaic. Runs without IngeCAD: only the standard library and
Pillow; the WMS is replaced by a fake that draws each block's position."""
from __future__ import annotations

import importlib.util
import io
import sys
import urllib.parse
from pathlib import Path

import pytest


def _load_ign():
    """ign.py on its own: the package's __init__ imports IngeCAD, ign.py
    does not."""
    path = Path(__file__).resolve().parents[1] / "ign_france" / "ign.py"
    spec = importlib.util.spec_from_file_location("ign_france_ign", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module          # dataclasses look their module up
    spec.loader.exec_module(module)
    return module


ign = _load_ign()


# -- projections ----------------------------------------------------------------------

@pytest.mark.parametrize("typed, code", [
    ("2154", "EPSG:2154"), ("epsg:2154", "EPSG:2154"), ("L93", "EPSG:2154"),
    ("Lambert93", "EPSG:2154"), ("cc42", "EPSG:3942"), ("CC50", "EPSG:3950"),
    ("3948", "EPSG:3948"), (" EPSG:3944 ", "EPSG:3944"),
])
def test_normalise_accepts_every_spelling(typed, code):
    assert ign.normalise(typed) == code


@pytest.mark.parametrize("typed", ["27700", "CC41", "CC51", "3941", "UTM31", ""])
def test_normalise_refuses_what_is_not_ign(typed):
    with pytest.raises(ValueError):
        ign.normalise(typed)


def test_keyword_round_trip():
    for keyword, code in ign.PROJECTIONS.items():
        shown = ign.keyword_of(code)
        assert ign.normalise(shown) == code
        assert shown == ("Lambert93" if keyword == "L93" else keyword)


@pytest.mark.parametrize("lat, zone", [(41.2, 42), (43.5, 44), (44.49, 44), (48.85, 49),
                                       (50.9, 50), (39.0, 42), (53.0, 50)])
def test_cc_zone_for_latitude(lat, zone):
    assert ign.cc_zone_for_latitude(lat) == zone


@pytest.mark.parametrize("box, code", [
    (((652000, 6861000), (653000, 6862000)), "EPSG:2154"),        # Paris, Lambert 93
    (((1618860, 3167377), (1620492, 3172301)), "EPSG:3944"),      # Vaucluse, CC44
    (((1652000, 8183000), (1653000, 8184000)), "EPSG:3949"),      # Paris, CC49
    (((-50, -50), (50, 50)), None),                               # empty drawing
    (((500000, 4800000), (501000, 4801000)), None),               # UTM 31N
])
def test_guess_projection(box, code):
    assert ign.guess_projection(box) == code


def test_ign_code_reads_a_georef():
    class Georef:
        def __init__(self, crs):
            self.crs = crs
    assert ign.ign_code(Georef("EPSG:3944")) == "EPSG:3944"
    assert ign.ign_code(Georef("EPSG:27700")) is None
    assert ign.ign_code(Georef("")) is None
    assert ign.ign_code(None) is None


# -- the frame ------------------------------------------------------------------------------

def test_frame_snaps_to_the_resolution_grid():
    e0, n0, w, h = ign.frame([(100.07, 200.13), (130.01, 200.13), (130.01, 220.39)], 0.2)
    assert (round(e0, 6), round(n0, 6)) == (100.0, 200.0)
    assert (w, h) == (151, 102)                         # 30.01 m and 20.39 m, rounded up
    assert e0 + w * 0.2 >= 130.01 and n0 + h * 0.2 >= 220.39


def test_frame_of_an_exact_rectangle_has_no_extra_pixel():
    assert ign.frame([(0, 0), (300, 0), (300, 200), (0, 200)], 0.2)[2:] == (1500, 1000)


def test_is_frame_rectangle():
    assert ign.is_frame_rectangle([(0, 0), (300, 0), (300, 200), (0, 200)], 0.2)
    assert not ign.is_frame_rectangle([(0, 0), (300, 0), (150, 200)], 0.2)
    assert not ign.is_frame_rectangle([(0, 0), (300, 0), (310, 200), (0, 200)], 0.2)


def test_blocks_cover_the_mosaic_exactly_once():
    w, h = 9000, 5000
    seen = set()
    area = 0
    for col, row, bw, bh, bbox in ign.blocks(1000.0, 2000.0, 0.5, w, h):
        assert bw <= ign.BLOCK_PX and bh <= ign.BLOCK_PX
        assert (col, row) not in seen
        seen.add((col, row))
        area += bw * bh
        # the ground box is the block's pixels, north up
        assert bbox[0] == pytest.approx(1000.0 + col * 0.5)
        assert bbox[3] == pytest.approx(2000.0 + (h - row) * 0.5)
        assert bbox[2] - bbox[0] == pytest.approx(bw * 0.5)
        assert bbox[3] - bbox[1] == pytest.approx(bh * 0.5)
    assert area == w * h
    assert len(seen) == ign.block_count(w, h) == 6


# -- the WMS request -----------------------------------------------------------------------

def test_getmap_url():
    layer = ign.LAYERS["O"]
    url = ign.getmap_url(layer, "EPSG:3944", 1619526, 3169740, 1619826, 3169940, 1500, 1000)
    query = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query, keep_blank_values=True))
    assert url.startswith(ign.WMS_URL + "?")
    assert query["VERSION"] == "1.3.0" and query["REQUEST"] == "GetMap"
    assert query["CRS"] == "EPSG:3944"
    assert query["BBOX"] == "1619526.000,3169740.000,1619826.000,3169940.000"   # E, N order
    assert (query["WIDTH"], query["HEIGHT"]) == ("1500", "1000")
    assert query["LAYERS"] == "HR.ORTHOIMAGERY.ORTHOPHOTOS"
    assert "TRANSPARENT" not in query


def test_getmap_url_asks_a_transparent_cadastre():
    url = ign.getmap_url(ign.LAYERS["C"], "EPSG:2154", 0, 0, 10, 10, 100, 100)
    assert "TRANSPARENT=TRUE" in url and "FORMAT=image%2Fpng" in url


def test_layer_keywords_match_the_prompt():
    # the Layer prompt is [Ortho/Infrared/Map/Cadastre]: its keys are O, I, M, C
    assert set(ign.LAYERS) == {"O", "I", "M", "C"}
    assert ign.LAYERS[ign.DEFAULT_LAYER].id == "ortho"


# -- the mosaic -------------------------------------------------------------------------------

def _fake_wms(calls):
    """A WMS that answers each GetMap with a block whose colour encodes its
    position (red = west edge / 10 m, green = north edge / 10 m)."""
    from PIL import Image

    def fetcher(url):
        q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query, keep_blank_values=True))
        e0, _n0, _e1, n1 = (float(v) for v in q["BBOX"].split(","))
        calls.append(q)
        colour = (int(e0 / 10) % 256, int(n1 / 10) % 256, 7)
        mode = "RGBA" if q["FORMAT"] == "image/png" else "RGB"
        image = Image.new(mode, (int(q["WIDTH"]), int(q["HEIGHT"])),
                          colour + ((255,) if mode == "RGBA" else ()))
        buffer = io.BytesIO()
        image.save(buffer, format="PNG" if mode == "RGBA" else "JPEG", quality=100)
        return buffer.getvalue()
    return fetcher


def test_mosaic_pastes_each_block_where_it_belongs(monkeypatch):
    monkeypatch.setattr(ign, "BLOCK_PX", 100)
    calls = []
    res = 1.0
    polygon = [(0, 0), (250, 0), (250, 150), (0, 150)]
    placement = ign.ign_image(ign.LAYERS["O"], "EPSG:2154", polygon, res, clip=True,
                              fetcher=_fake_wms(calls))
    assert placement.image.size == (250, 150)
    assert placement.image.mode == "RGB"                # a rectangle is not clipped
    assert placement.insert == (0, 0) and placement.pixel_size == res
    assert len(calls) == 6                              # 3 columns x 2 rows
    image = placement.image
    for x, y, west, north in [(5, 5, 0, 150), (150, 5, 100, 150), (240, 140, 200, 50)]:
        r, g, _b = image.getpixel((x, y))
        assert abs(r - int(west / 10)) <= 2 and abs(g - int(north / 10)) <= 2


def test_mosaic_clipped_to_a_triangle_is_transparent_outside():
    calls = []
    polygon = [(0, 0), (100, 0), (0, 100)]
    placement = ign.ign_image(ign.LAYERS["O"], "EPSG:2154", polygon, 1.0, clip=True,
                              fetcher=_fake_wms(calls))
    image = placement.image
    assert image.mode == "RGBA"
    assert image.getpixel((10, 90))[3] == 255           # inside, near the south-west corner
    assert image.getpixel((90, 10))[3] == 0             # outside, north-east
    assert ign.file_extension(placement) == ".png"


def test_transparent_layer_keeps_the_server_alpha_and_the_clip():
    from PIL import Image

    def holey_wms(url):
        image = Image.new("RGBA", (100, 100), (255, 0, 0, 0))        # nothing drawn
        image.putpixel((10, 90), (255, 0, 0, 255))                   # one parcel line pixel
        image.putpixel((90, 10), (255, 0, 0, 255))
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        return buffer.getvalue()

    placement = ign.ign_image(ign.LAYERS["C"], "EPSG:2154", [(0, 0), (100, 0), (0, 100)], 1.0,
                              clip=True, fetcher=holey_wms)
    alpha = placement.image.getchannel("A")
    assert alpha.getpixel((10, 90)) == 255              # drawn and inside
    assert alpha.getpixel((90, 10)) == 0                # drawn but clipped away
    assert alpha.getpixel((20, 80)) == 0                # inside but empty


def test_server_error_is_reported():
    with pytest.raises(ign.WmsError, match="no image"):
        ign.ign_image(ign.LAYERS["O"], "EPSG:2154", [(0, 0), (10, 0), (10, 10), (0, 10)], 1.0,
                      fetcher=lambda url: b"<ServiceExceptionReport>bad BBOX</ServiceExceptionReport>")


def test_too_many_pixels_is_refused_before_any_request():
    with pytest.raises(ign.WmsError):
        ign.ign_image(ign.LAYERS["O"], "EPSG:2154", [(0, 0), (5000, 0), (5000, 5000), (0, 5000)],
                      0.2, fetcher=lambda url: pytest.fail("no request expected"))


def test_placement_clip_boundary_is_half_a_pixel_off():
    from PIL import Image

    placement = ign.Placement(Image.new("RGB", (10, 10)), (100.0, 200.0), 0.5)
    assert placement.to_pixel(100.0, 205.0) == (0.0, 0.0)          # north-west corner
    assert placement.clip_boundary([(100.0, 205.0)]) == [(-0.5, -0.5)]


# -- the translations ---------------------------------------------------------------------------

def _user_texts(root: Path) -> set[str]:
    """Every string the user reads: the literal first argument of tr() and
    prompt(), the class constants that are prompts (names ending in
    PROMPT), the menu labels and the plugin's name and description."""
    import ast

    texts = set()
    for path in root.glob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                func = node.func
                name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
                arg = node.args[0] if node.args else None
                if name in ("tr", "prompt", "MenuItem") and isinstance(arg, ast.Constant) \
                        and isinstance(arg.value, str):
                    texts.add(arg.value)
                if name == "PluginSpec":
                    for kw in node.keywords:
                        if kw.arg in ("name", "description") and isinstance(kw.value, ast.Constant):
                            texts.add(kw.value.value)
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant) \
                    and isinstance(node.value.value, str):
                if any(isinstance(t, ast.Name) and t.id.endswith("PROMPT") for t in node.targets):
                    texts.add(node.value.value)
    return texts


def test_every_language_translates_every_message():
    import json

    root = Path(__file__).resolve().parents[1] / "ign_france"
    used = _user_texts(root) | {layer.title for layer in ign.LAYERS.values()}
    assert "Specify first corner or [View]:" in used and len(used) > 30
    for lang in ("fr", "es"):
        table = json.loads((root / "i18n" / lang / "ui.json").read_text(encoding="utf-8"))
        missing = sorted(m for m in used if m not in table)
        assert not missing, f"{lang}: {missing}"
        unused = sorted(m for m in table if m not in used and m not in ("Yes", "No"))
        assert not unused, f"{lang}, no longer used: {unused}"


def test_translated_prompts_keep_the_english_keys_in_order():
    import json
    import re

    root = Path(__file__).resolve().parents[1] / "ign_france"

    def keys(prompt):
        inside = re.search(r"\[([^\]]*)\]", prompt)
        if not inside:
            return []
        out = []
        for option in inside.group(1).split("/"):
            explicit = re.search(r"\(([A-Z0-9]+)\)$", option)
            out.append(explicit.group(1) if explicit else "".join(c for c in option if c.isupper() or c.isdigit()))
        return out

    for lang in ("fr", "es"):
        table = json.loads((root / "i18n" / lang / "ui.json").read_text(encoding="utf-8"))
        for english, translated in table.items():
            if "[" in english:
                assert keys(translated) == keys(english), f"{lang}: {translated!r}"
