"""Pelican picture press. Entrants direct fixed, original cut-paper illustrations.

The only entrant text in a drawing is an escaped title or story. No submitted
markup, paths, scripts, fonts, images or external references enter the renderer.
"""
import ctypes as c
from functools import cache
from html import escape
import json
import os
from pathlib import Path
import re


VEHICLES = ("bicycle", "ferry", "scooter")
SCENE = {
    "place": ("harbor", "hills", "woods", "village", "island", "home"),
    "mood": ("happy", "worried", "surprised", "sleepy", "proud"),
    "color": ("dawn", "sunny", "rain", "dusk", "night"),
    "prop": ("bell", "kite", "fish", "star", "flower", "hat", "none"),
}
FORMAT = (
    'Book JSON {"title":"...", "cover":scene, "alternate":scene, "spreads":[12 scenes]}. '
    'Each scene is an object with these required fields (one value each): '
    + ", ".join(f'{name} = {"|".join(options)}' for name, options in SCENE.items())
    + '. Every spread also needs "text" (1–150 characters to read aloud). '
    'Title 1–48 characters. English only. No labels, markup, links or ads. '
    'Both covers share the title, omit text, and must have different art.'
)
WIDTH, HEIGHT = 1280, 800
INK, PAPER, RED, GOLD = "#192d44", "#fffaea", "#e64939", "#ffc248"


def _text(value, limit):
    if (not isinstance(value, str) or not 0 < len(value) <= limit
            or not value.strip() or re.search(r'https?://|www\.|[<>]', value, re.I)
            or not all(ch.isprintable() or ch in '\n\t' for ch in value)):
        raise ValueError(f"expected plain text of 1–{limit} characters")


def validate(book):
    if not isinstance(book, dict):
        raise ValueError("expected a book object")
    _text(book.get("title"), 48)
    spreads = book.get("spreads")
    if not isinstance(spreads, list) or len(spreads) != 12:
        raise ValueError("expected twelve spreads")
    cover, alternate = book.get("cover"), book.get("alternate")
    for i, scene in enumerate([cover, alternate, *spreads]):
        if not isinstance(scene, dict):
            raise ValueError("expected a scene object")
        for key, values in SCENE.items():
            if scene.get(key) not in values:
                raise ValueError(f"scene {i}: choose {key} from {values}")
        if i >= 2:
            _text(scene.get("text"), 150)
    if all(cover[key] == alternate[key] for key in SCENE):
        raise ValueError("the alternate cover needs different art")


@cache
def _libraries():
    """Narrow bindings for the system libraries on the Linux renderer host."""
    cairo, rsvg, gobject = (c.CDLL(name) for name in
                            ("libcairo.so.2", "librsvg-2.so.2", "libgobject-2.0.so.0"))
    ptr, string = c.c_void_p, c.c_char_p

    def bind(function, result, *args):
        function.restype = result
        function.argtypes = args

    bind(cairo.cairo_pdf_surface_create, ptr, string, c.c_double, c.c_double)
    bind(cairo.cairo_pdf_surface_restrict_to_version, None, ptr, c.c_int)
    bind(cairo.cairo_pdf_surface_set_metadata, None, ptr, c.c_int, string)
    bind(cairo.cairo_surface_status, c.c_int, ptr)
    bind(cairo.cairo_create, ptr, ptr)
    bind(cairo.cairo_status, c.c_int, ptr)
    bind(cairo.cairo_show_page, None, ptr)
    bind(cairo.cairo_destroy, None, ptr)
    bind(cairo.cairo_surface_finish, None, ptr)
    bind(cairo.cairo_surface_destroy, None, ptr)
    bind(rsvg.rsvg_handle_new_from_data, ptr, string, c.c_size_t, ptr)
    bind(rsvg.rsvg_handle_render_document, c.c_int, ptr, ptr, ptr, ptr)
    bind(gobject.g_object_unref, None, ptr)
    return cairo, rsvg, gobject


def pdf(destination: Path, screens: list[str]):
    """Assemble only our own SVGs, with an embedded subset of the press fonts."""
    if len(screens) != 13:
        raise ValueError("expected thirteen screens")
    cairo, rsvg, gobject = _libraries()
    surface = cairo.cairo_pdf_surface_create(os.fsencode(destination), WIDTH, HEIGHT)
    # PDF 1.4 keeps the page tree inspectable without decoding object streams.
    cairo.cairo_pdf_surface_restrict_to_version(surface, 0)
    context = cairo.cairo_create(surface)
    viewport = (c.c_double * 4)(0, 0, WIDTH, HEIGHT)
    try:
        # CAIRO_PDF_METADATA_CREATE_DATE would otherwise vary on each replay.
        cairo.cairo_pdf_surface_set_metadata(surface, 5, b"")
        for screen in screens:
            data = screen.encode("utf-8")
            handle = rsvg.rsvg_handle_new_from_data(data, len(data), None)
            if not handle:
                raise ValueError("could not parse screen")
            try:
                if not rsvg.rsvg_handle_render_document(handle, context, viewport, None):
                    raise ValueError("could not paint screen")
                cairo.cairo_show_page(context)
            finally:
                gobject.g_object_unref(handle)
        cairo.cairo_surface_finish(surface)
        if cairo.cairo_status(context) or cairo.cairo_surface_status(surface):
            raise OSError("could not write book PDF")
    finally:
        cairo.cairo_destroy(context)
        cairo.cairo_surface_destroy(surface)


def render(directory: Path, book: dict, vehicle: str):
    validate(book)
    screens = [svg(book["cover"], vehicle, book["title"])]
    screens.extend(svg(scene, vehicle) for scene in book["spreads"])
    transcript = {"01": book["title"]}
    transcript.update({f"{i:02}": scene["text"] for i, scene in enumerate(book["spreads"], 2)})
    for i, screen in enumerate(screens, 1):
        (directory / f"{i:02}.svg").write_text(screen, encoding="utf-8")
    (directory / "transcript.json").write_text(
        json.dumps(transcript, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    pdf(directory / "book.pdf", screens)


def _path(d, fill, stroke="none", width=1):
    return f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{width}"/>'


def _line(d, stroke=INK, width=5):
    return _path(d, "none", stroke, width)


def _dot(x, y, r, color):
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{color}"/>'


def _group(transform, contents):
    return f'<g transform="{transform}">{contents}</g>'


def _wheel(x, y, size):
    return _group(f"translate({x} {y}) scale({size})", (
        _dot(0, 0, 104, INK) + _dot(0, 0, 91, PAPER) + _dot(0, 0, 85, "#8cd4c6")
        + "".join(_group(f"rotate({angle})", _line("M0 -84 V84", PAPER, 3))
                  for angle in range(0, 180, 18))
        + _dot(0, 0, 15, INK) + _dot(0, 0, 10, GOLD)
    ))


def _vehicle(kind):
    if kind == "ferry":
        return (
            _path("M0 445 H580 L507 563 Q260 590 67 563 Z", RED, INK, 6)
            + _path("M20 481 H556 L532 520 H41 Z", INK)
            + _path("M77 441 V325 H460 L498 441 Z", PAPER, INK, 6)
            + _line("M55 323 H480", RED, 18)
            + "".join(_dot(x, 383, 30, INK) + _dot(x, 383, 24, "#66cac8")
                      for x in range(136, 461, 75))
            + _line("M6 445 H576", INK, 13)
            + _line("M472 315 V206", INK, 6)
            + _path("M475 206 L546 222 L475 246 Z", RED)
        )
    if kind == "scooter":
        return (_wheel(108, 527, .55) + _wheel(437, 527, .55)
                + _line("M106 527 L155 510 H361 L415 407", RED, 23)
                + _line("M436 527 L388 294", INK, 14)
                + _line("M440 530 L411 395", RED, 18)
                + _line("M341 294 H426", RED, 15)
                + _line("M171 499 H355", INK, 8)
                + _line("M170 282 L240 392 L206 480 M272 290 L330 375 L304 480", INK, 12)
                + _path("M190 465 L262 495 H190 Z M290 465 L360 495 H290 Z", GOLD, INK, 5))
    return (
        _line("M174 300 L254 398 L198 500", INK, 12)
        + _path("M202 484 L250 516 H192 Z", GOLD, INK, 5)
        + _wheel(134, 480, 1) + _wheel(438, 480, 1)
        + _line("M134 480 L213 349 L260 482 Z M260 482 L385 347 L213 349 M438 480 L382 329", INK, 23)
        + _line("M134 480 L213 349 L260 482 Z M260 482 L385 347 L213 349 M438 480 L382 329", RED, 14)
        + _line("M382 329 L369 288 H417 Q438 288 437 270", INK, 12)
        + _line("M345 288 H375", RED, 17)
        + _line("M214 349 L201 312 M162 312 H230", INK, 15)
        + _dot(260, 482, 34, INK) + _dot(260, 482, 22, GOLD)
        + _line("M260 482 L314 448 M294 448 H337 M260 482 L205 521 H177", INK, 10)
        + _line("M237 278 L340 358 L296 423", INK, 13)
        + _path("M281 404 Q330 416 339 441 H285 Z", GOLD, INK, 5)
    )


def _pelican(mood, prop):
    face = {
        "happy": _line("M270 82 Q281 62 293 82"),
        "worried": _dot(282, 84, 9, INK) + _line("M267 64 L284 57"),
        "surprised": _dot(282, 81, 17, INK) + _dot(285, 76, 6, PAPER),
        "sleepy": _line("M269 80 Q282 95 296 80"),
        "proud": _dot(283, 80, 10, INK) + _dot(286, 77, 3, PAPER),
    }
    bird = (
        _path("M217 190 Q236 174 220 126 C182 40 283 -4 316 60 Q336 88 303 139 "
              "Q290 156 311 206 C384 345 114 351 77 221 L23 188 L112 184 Z", PAPER, INK, 7)
        + _path("M93 215 C195 272 286 252 301 200 Q328 295 224 308 Q145 308 93 215", "#d4e4e3")
        + _path("M207 153 Q162 126 123 140 L32 113 L54 138 L9 159 Q80 199 214 177", "#14867e", INK, 5)
        + _line("M77 132 L67 174 M96 135 L88 175", PAPER, 6)
        + _path("M208 143 Q263 180 307 143 L316 180 Q251 209 207 179 Z", "#168980", INK, 5)
        + _path("M283 201 Q256 233 191 242 Q219 284 345 296 Q388 274 342 257 Z", PAPER, INK, 6)
        + _line("M327 268 L351 277 M305 269 L333 283", "#a4cbd0", 5)
        + _path("M299 99 C353 242 520 144 535 85 Z", "#ff9056", INK, 6)
        + _path("M301 101 Q336 62 523 74 Q555 77 538 103 Q535 89 515 93 Q390 125 301 101 Z", GOLD, INK, 6)
        + _line("M342 91 Q391 82 454 82", PAPER, 4)
        + _dot(249, 111, 15, "#ffb199") + face[mood]
    )
    return bird + _prop(prop)


def _prop(prop):
    return {
        "bell": _path("M386 278 Q403 218 424 278 Z", GOLD, INK, 5) + _line("M396 223 L391 208 M422 228 L433 216"),
        "kite": _line("M331 260 Q100 254 114 75", INK, 3)
                + _path("M115 85 L68 45 L93 3 L146 28 Z", RED, INK, 5)
                + _line("M93 3 L115 85 M68 45 L146 28", PAPER, 3),
        "fish": _path("M520 106 Q478 152 525 207 L505 231 L552 225 L534 203 Q567 121 520 106", "#28b4b0", INK, 5)
                + _dot(521, 134, 5, INK),
        "flower": _line("M511 104 L537 159", "#14867e", 6)
                  + "".join(_group(f"rotate({a} 537 159)", _dot(537, 181, 12, RED))
                            for a in range(0, 360, 60))
                  + _dot(537, 159, 15, GOLD),
        "hat": _path("M209 42 L219 7 H287 L296 42 Z", RED, INK, 5) + _line("M187 43 H316", INK, 10),
        "star": _path("M530 107 L544 135 L575 137 L553 160 L558 191 L529 175 L501 191 L506 160 L484 137 L516 135 Z", GOLD, INK, 5),
        "none": "",
    }[prop]


# Sky, horizon, sea, headlands, celestial disk and lettering.
PALETTES = {
    "dawn": ("#ffafa1", "#ffedb7", "#58bbb4", "#448589", "#ff7652", INK),
    "sunny": ("#7cd3dd", "#fff3bf", "#27999d", "#206481", "#ffdc65", INK),
    "rain": ("#98b2cb", "#dfe9e5", "#618ba5", "#48617e", "#f7e4b1", INK),
    "dusk": ("#392956", "#bf5963", "#4f6794", "#353963", "#ffda75", PAPER),
    "night": ("#102142", "#255684", "#194265", "#192b50", "#fff1af", PAPER),
}


def _panorama(scene):
    sky, light, sea, hills, sun, letters = PALETTES[scene["color"]]
    scene_art = (
        f'<defs><linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">'
        f'<stop stop-color="{sky}"/><stop offset="1" stop-color="{light}"/></linearGradient></defs>'
        '<rect width="1280" height="585" fill="url(#sky)"/>'
        + _dot(996, 278, 218, light) + _dot(996, 278, 193, sun)
        + _path("M0 587 V490 Q180 443 393 505 T855 511 Q1132 400 1280 490 V587 Z", hills)
        + _path("M0 541 H1280 V800 H0 Z", sea)
        + _group("translate(0 194) scale(1 .64)", _details(scene["place"], hills))
    )
    for i in range(31):
        x, y = (i * 83) % 1280, 556 + (i * 29) % 122
        scene_art += _line(f"M{x} {y} h{9 + 11 * (i % 6)}", light, 3)
    if scene["color"] == "night":
        for i in range(24):
            x, y = (i * 283) % 1280, 22 + (i * 57) % 443
            if x > 605 or x < 51 or y < 55 or y > 402:
                scene_art += _dot(x, y, i % 4 + 1, sun)
    elif scene["color"] == "rain":
        for i in range(55):
            x, y = (i * 239) % 1280, 22 + (i * 73) % 475
            if x > 605 or x < 51 or y < 55 or y > 402:
                scene_art += _line(f"M{x} {y} l-5 15", PAPER, 3)
    else:
        for x, y, scale in [(130, 53, 1), (492, 61, .62), (1188, 76, 1.1)]:
            scene_art += _group(f"translate({x} {y}) scale({scale})",
                                _line("M-35 0 Q-13 -8 0 12 Q9 -12 32 -9", letters, 4))
    return scene_art


def _details(place, hills):
    if place == "harbor":
        return (_path("M90 543 L114 405 H145 L169 543 Z", PAPER)
                + _path("M106 446 H152 L158 478 H100 Z M109 394 L130 371 L151 394 V417 H109 Z", RED)
                + _dot(130, 402, 7, GOLD))
    if place == "island":
        return (_path("M22 543 Q109 489 236 543", GOLD)
                + _line("M158 528 Q152 468 105 430", hills, 12)
                + _path("M107 430 Q70 379 38 456 Q85 418 97 436 Q45 426 60 486 Q81 448 109 439 "
                        "Q130 410 174 445 Q153 390 112 426 Q165 372 122 372 Z", "#146966"))
    if place in ("village", "home"):
        return "".join(
            _group(f"translate({x} 540) scale({scale})",
                   _path("M0 0 V-61 L42 -110 L84 -61 V0 Z", PAPER)
                   + _line("M-9 -59 L42 -114 L92 -59", RED, 16)
                   + _dot(42, -57, 14, hills) + _dot(42, -57, 10, GOLD)
                   + _path("M28 0 V-28 H56 V0", hills))
            for x, scale in ([(100, 1.35)] if place == "home" else
                             [(40, .6), (113, 1.1), (226, .9), (320, .5), (419, .7)]))
    if place == "woods":
        return "".join(_path(f"M{x} 530 l45 -{h} l45 {h}", "#196062")
                       for x, h in [(0, 118), (57, 202), (110, 96), (145, 162), (246, 101)])
    return _path("M0 534 V475 Q126 344 328 482 Q461 414 619 534 Z", "#629c71")


def _lettering(text, cover, color, x):
    # Fit each word intact, leaving the rooftops and the fold clear.
    words = text.split()
    size = 76 if cover else 43

    def width(line):
        return size * sum(.41 if ch in " .,!ilI’:;'" else
                          1.21 if ch in "WMwm" else .91 if ch.isupper() else .69
                          for ch in line)

    while True:
        lines = [words[0]]
        for word in words[1:]:
            extended = f"{lines[-1]} {word}"
            if width(extended) > 520:
                lines.append(word)
            else:
                lines[-1] = extended
        step = size * (1.12 if cover else 1.32)
        if len(lines) * step <= 332 and max(map(width, lines)) <= 520:
            break
        size -= 1
    baseline = 238 + size * .33 - (len(lines) - 1) * step / 2
    return "".join(
        f'<text x="{x}" y="{baseline + i * step:.1f}" text-anchor="middle" font-size="{size}" '
        f'font-family="DejaVu Serif" font-weight="{"bold" if cover else "normal"}" '
        f'fill="{color}">{escape(line)}</text>'
        for i, line in enumerate(lines))


def svg(scene, vehicle, title=None):
    if vehicle not in VEHICLES:
        raise ValueError(f"choose a vehicle from {VEHICLES}")
    _, light, _, hills, _, letters = PALETTES[scene["color"]]
    background = _panorama(scene)
    if vehicle != "ferry":
        background += (_path("M0 713 Q332 676 672 704 T1280 688 V800 H0 Z", "#f3cb92")
                       + _path("M0 755 Q220 721 495 775 T1025 770 L1280 730 V800 H0 Z", hills)
                       + f'<ellipse cx="900" cy="721" rx="270" ry="11" fill="{hills}"/>')
        for x, y in [(27, 765), (157, 750), (521, 796), (1190, 762), (1260, 751)]:
            background += _group(f"translate({x} {y})",
                                 _path("M0 9 Q-41 -12 -28 -46 L-6 -13 Q2 -66 9 -57 L6 -15 "
                                       "Q27 -36 40 -35 L16 9 Z", hills)
                                 + _dot(6, -58, 12, GOLD) + _dot(6, -58, 6, RED))
    tilt = {"happy": -4, "proud": -7, "worried": 4, "sleepy": 0, "surprised": -10}[scene["mood"]]
    size = 1.07 if title or scene["mood"] in ("proud", "happy") else .94
    transform = f"translate(900 705) scale({size}) translate(-280 -580) rotate({tilt} 280 300)"
    hero = _group(transform, _vehicle(vehicle) + _pelican(scene["mood"], scene["prop"]))
    if vehicle == "ferry":
        hero += (_path("M0 760 Q495 631 697 685 T1280 669 V800 H0 Z", hills)
                 + _line("M225 716 Q454 655 706 689 T1276 669", light, 7))
    reverse = title is None and scene["place"] in ("hills", "village", "home")
    painting = _group("translate(1280 0) scale(-1 1)", background + hero) if reverse else background + hero
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" '
            f'viewBox="0 0 {WIDTH} {HEIGHT}" stroke-linejoin="round" stroke-linecap="round">'
            + painting + _lettering(title or scene["text"], title is not None, letters, 956 if reverse else 324)
            + "</svg>\n")
