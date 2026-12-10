# -*- coding: utf-8 -*-
"""Génère les icônes SVG du plugin (trait 1,8 px, grille 24 px, style homogène).

Usage : python tools/make_icons.py
"""
import os

OUT = os.path.join(os.path.dirname(__file__), "..", "qstyle_pro", "resources", "icons")
STROKE = "#5E7A96"
ACCENT = "#2F80C8"

PATHS = {
    "home": '<path d="M3 11 12 4l9 7"/><path d="M5 10v10h14V10"/><path d="M10 20v-6h4v6"/>',
    "palette": '<path d="M12 3a9 9 0 1 0 0 18c1.5 0 2-1 2-2s-1-1.5-1-2.5S14 15 15 15h2a4 4 0 0 0 4-4c0-4.4-4-8-9-8z"/>'
               '<circle cx="7.5" cy="11" r="1.2"/><circle cx="10.5" cy="7" r="1.2"/><circle cx="15" cy="7.5" r="1.2"/>',
    "type": '<path d="M5 6V4h14v2"/><path d="M12 4v16"/><path d="M9 20h6"/>',
    "brand": '<rect x="3" y="3" width="18" height="18" rx="4"/><path d="M8 15l3-6 2 4 1.5-2L17 15z"/>',
    "layout": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9h18"/><path d="M9 9v11"/>',
    "workspace": '<rect x="3" y="3" width="8" height="8" rx="1.5"/><rect x="13" y="3" width="8" height="8" rx="1.5"/>'
                 '<rect x="3" y="13" width="8" height="8" rx="1.5"/><rect x="13" y="13" width="8" height="8" rx="1.5"/>',
    "toolbar": '<rect x="3" y="6" width="18" height="12" rx="2"/><path d="M7 10v4M11 10v4M15 10v4"/>',
    "keyboard": '<rect x="2.5" y="6" width="19" height="12" rx="2"/><path d="M6 10h1M10 10h1M14 10h1M18 10h0M7 14h10"/>',
    "search": '<circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5 21 21"/>',
    "rocket": '<path d="M12 3c3 2 5 5 5 9l-2 4H9l-2-4c0-4 2-7 5-9z"/><circle cx="12" cy="10" r="1.8"/>'
              '<path d="M9 16l-2 4M15 16l2 4"/>',
    "user": '<circle cx="12" cy="8" r="4"/><path d="M4 21c1-4 4-6 8-6s7 2 8 6"/>',
    "log": '<path d="M6 3h9l4 4v14H6z"/><path d="M15 3v4h4"/><path d="M9 12h7M9 16h7"/>',
    "undo": '<path d="M9 7 4 12l5 5"/><path d="M4 12h11a5 5 0 0 1 0 10h-3"/>',
    "redo": '<path d="m15 7 5 5-5 5"/><path d="M20 12H9a5 5 0 0 0 0 10h3"/>',
    "save": '<path d="M5 3h11l3 3v15H5z"/><path d="M8 3v5h7V3"/><rect x="8" y="13" width="8" height="6"/>',
    "project": '<path d="M3 6a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    "share": '<circle cx="18" cy="5" r="2.5"/><circle cx="6" cy="12" r="2.5"/><circle cx="18" cy="19" r="2.5"/>'
             '<path d="m8.2 10.8 7.6-4.6M8.2 13.2l7.6 4.6"/>',
    "theme": '<circle cx="12" cy="12" r="8"/><path d="M12 4a8 8 0 0 0 0 16z" fill="#5E7A96"/>',
    "sun": '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4'
           'M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
    "moon": '<path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/>',
    "magic": '<path d="m4 20 11-11M14 4v2M19 9h2M17.5 5.5l1.4-1.4M18 14v2M8 4v2M7 5h2M17 15h2"/>'
             '<path d="m13 8 3 3"/>',
    "ws_map": '<path d="M3 6l6-2 6 2 6-2v14l-6 2-6-2-6 2z"/><path d="M9 4v14M15 6v14"/>',
    "ws_satellite": '<rect x="9" y="9" width="6" height="6" rx="1" transform="rotate(45 12 12)"/>'
                    '<path d="M4 4l4 4M16 16l4 4M3 9l2-2M19 17l2-2"/><path d="M17 3a4 4 0 0 1 4 4"/>',
    "ws_chart": '<path d="M4 20V4"/><path d="M4 20h16"/><path d="M8 16v-4M12 16V8M16 16v-6"/>',
    "ws_target": '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="4"/><circle cx="12" cy="12" r="1"/>',
    "ws_parcel": '<path d="M3 5l8-2 10 4-2 12-9 2-7-6z"/><path d="M11 3l-1 18M3 15l16-8"/>',
    "ws_water": '<path d="M12 3c3 4 6 7.5 6 11a6 6 0 0 1-12 0c0-3.5 3-7 6-11z"/>',
    "ws_database": '<ellipse cx="12" cy="6" rx="7" ry="3"/><path d="M5 6v12c0 1.7 3.1 3 7 3s7-1.3 7-3V6"/>'
                   '<path d="M5 12c0 1.7 3.1 3 7 3s7-1.3 7-3"/>',
    "ws_code": '<path d="m8 7-5 5 5 5M16 7l5 5-5 5M14 4l-4 16"/>',
    "ws_check": '<rect x="4" y="3" width="16" height="18" rx="2"/><path d="m8 12 3 3 5-6"/>',
    "ws_star": '<path d="m12 3 2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1-4.4-4.3 6.1-.9z"/>',
}


def svg(body, accent=False):
    color = ACCENT if accent else STROKE
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" '
            'fill="none" stroke="%s" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">%s</svg>'
            % (color, body))


LOGO = ('<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64">'
        '<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0" stop-color="#2F80C8"/><stop offset="1" stop-color="#174A7C"/></linearGradient></defs>'
        '<rect x="4" y="4" width="56" height="56" rx="14" fill="url(#g)"/>'
        '<rect x="14" y="16" width="36" height="7" rx="2.5" fill="#FFFFFF" opacity="0.95"/>'
        '<rect x="14" y="27" width="12" height="21" rx="2.5" fill="#FFFFFF" opacity="0.75"/>'
        '<rect x="30" y="27" width="20" height="21" rx="2.5" fill="#FFFFFF" opacity="0.35"/>'
        '<path d="M33 43l5-8 4 5 3-3 4 6z" fill="#F2B33F"/></svg>')


def main():
    os.makedirs(OUT, exist_ok=True)
    for name, body in PATHS.items():
        with open(os.path.join(OUT, name + ".svg"), "w", encoding="utf-8") as fh:
            fh.write(svg(body, accent=name.startswith("ws_")))
    with open(os.path.join(OUT, "logo.svg"), "w", encoding="utf-8") as fh:
        fh.write(LOGO)
    print("%d icônes dans %s" % (len(PATHS) + 1, os.path.abspath(OUT)))


if __name__ == "__main__":
    main()
