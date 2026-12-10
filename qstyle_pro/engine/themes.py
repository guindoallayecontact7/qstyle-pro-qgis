# -*- coding: utf-8 -*-
"""Thèmes : jetons de couleur, thèmes intégrés et génération de la feuille QSS.

Module sans Qt (testable hors QGIS). Le moteur Qt est dans `theme_engine.py`.
"""
import copy
import re
from string import Template
from ..core.i18n import tr

# Jetons d'un thème, avec leur rôle (affiché dans l'éditeur de thème)
TOKENS = [
    ("bg", tr("Fond des fenêtres")),
    ("bg2", tr("Fond secondaire (onglets, boutons)")),
    ("bar", tr("Barres d'outils et barre de menus")),
    ("menu_bg", tr("Fond des menus déroulants")),
    ("status_bg", tr("Barre d'état")),
    ("status_fg", tr("Texte de la barre d'état")),
    ("dock_title", tr("Titres des panneaux")),
    ("input", tr("Champs de saisie et listes")),
    ("border", tr("Bordures")),
    ("separator", tr("Séparateurs")),
    ("fg", tr("Texte principal")),
    ("fg2", tr("Texte secondaire")),
    ("fg3", tr("Texte désactivé")),
    ("accent", tr("Couleur principale (accent)")),
    ("accent_fg", tr("Texte sur l'accent")),
    ("accent2", tr("Couleur secondaire")),
    ("accent_text", tr("Liens et titres colorés")),
    ("hover", tr("Survol")),
    ("pressed", tr("Bouton enfoncé")),
    ("sel", tr("Sélection")),
    ("selfg", tr("Texte sélectionné")),
    ("scroll", tr("Barres de défilement")),
]
TOKEN_KEYS = [k for k, _ in TOKENS]

_HEX = re.compile(r"^#([0-9a-fA-F]{6})$")


def T(name, dark, description="", **tokens):
    t = {"name": name, "dark": dark, "description": description, "builtin": True}
    t["tokens"] = tokens
    return t


BUILTIN_THEMES = {
    "qgis_native": {
        "name": tr("QGIS d'origine"), "dark": False, "builtin": True, "native": True,
        "description": tr("Aucune feuille de style : l'apparence de QGIS reste celle d'origine."),
        "tokens": {},
    },
    "pro_light": T(
        tr("Clair professionnel"), False, tr("Fond clair neutre, accent bleu, lisible toute la journée."),
        bg="#F3F4F6", bg2="#FFFFFF", bar="#FAFAFB", menu_bg="#FFFFFF", status_bg="#E9EBEF",
        status_fg="#3D4652", dock_title="#E9EBEF", input="#FFFFFF", border="#CDD2D9",
        separator="#DDE1E6", fg="#1F2933", fg2="#52606D", fg3="#9AA5B1", accent="#1F6FB2",
        accent_fg="#FFFFFF", accent2="#2E9C6A", accent_text="#185C94", hover="#E3EDF7",
        pressed="#CFE0F1", sel="#CFE3F7", selfg="#0F2A44", scroll="#C5CCD5"),
    "pro_dark": T(
        tr("Sombre professionnel"), True, tr("Gris anthracite, contraste mesuré, accent bleu clair."),
        bg="#2B2D31", bg2="#33363B", bar="#24262A", menu_bg="#2F3236", status_bg="#1F2124",
        status_fg="#AEB4BC", dock_title="#26282C", input="#1E2023", border="#43474E",
        separator="#3A3D43", fg="#E6E8EB", fg2="#AEB4BC", fg3="#6D737B", accent="#4C9BE8",
        accent_fg="#0B1A29", accent2="#5CC28F", accent_text="#7AB6F0", hover="#3A3E45",
        pressed="#2A4F75", sel="#2F5D8A", selfg="#FFFFFF", scroll="#4A4F57"),
    "midnight_blue": T(
        tr("Sombre bleu nuit"), True, tr("Bleus profonds pour le travail de nuit et la télédétection."),
        bg="#0F1B2D", bg2="#152338", bar="#0B1524", menu_bg="#13213A", status_bg="#0A1220",
        status_fg="#8FA6C4", dock_title="#0D182A", input="#0C1626", border="#24385A",
        separator="#1C2D49", fg="#E3ECF7", fg2="#9DB2CF", fg3="#566C8C", accent="#3FA0F2",
        accent_fg="#06121F", accent2="#F2B33F", accent_text="#71B9F5", hover="#1B2D4A",
        pressed="#1E4573", sel="#1F4C80", selfg="#FFFFFF", scroll="#2A4166"),
    "graphite": T(
        tr("Gris graphite"), True, tr("Gris moyens et sobres, accent ambre discret."),
        bg="#3A3D41", bg2="#43474C", bar="#323539", menu_bg="#3F4247", status_bg="#2C2F32",
        status_fg="#BFC4CA", dock_title="#34373B", input="#2E3134", border="#55595F",
        separator="#4B4F55", fg="#ECEEF0", fg2="#BFC4CA", fg3="#7C8289", accent="#E0A43A",
        accent_fg="#221703", accent2="#6FB3D2", accent_text="#EDBA62", hover="#4B4F55",
        pressed="#5E5236", sel="#6A5A35", selfg="#FFFFFF", scroll="#5A5E64"),
    "high_contrast": T(
        tr("Contraste élevé"), True, tr("Noir et jaune, bordures franches, pour l'accessibilité."),
        bg="#000000", bg2="#0A0A0A", bar="#000000", menu_bg="#000000", status_bg="#000000",
        status_fg="#FFFFFF", dock_title="#000000", input="#000000", border="#FFFFFF",
        separator="#FFFFFF", fg="#FFFFFF", fg2="#FFFF00", fg3="#B0B0B0", accent="#FFFF00",
        accent_fg="#000000", accent2="#00FFFF", accent_text="#00FFFF", hover="#1A1A00",
        pressed="#333300", sel="#FFFF00", selfg="#000000", scroll="#FFFFFF"),
    "sahel_sand": T(
        tr("Sable du Sahel"), False, tr("Tons sable et latérite, chaleureux mais sobres."),
        bg="#F6F1E7", bg2="#FFFCF6", bar="#FBF6EC", menu_bg="#FFFCF6", status_bg="#EDE4D3",
        status_fg="#5B4A33", dock_title="#EFE6D5", input="#FFFFFF", border="#D9CBB2",
        separator="#E5DAC6", fg="#2E2618", fg2="#6B5B43", fg3="#AFA28C", accent="#B5562B",
        accent_fg="#FFFFFF", accent2="#3E7D5A", accent_text="#97441F", hover="#F1E4CF",
        pressed="#EBCDB6", sel="#F2D2BD", selfg="#3B1A08", scroll="#D7C7AC"),
    "forest": T(
        tr("Forêt"), True, tr("Verts sombres pour l'environnement et l'hydrologie."),
        bg="#18231D", bg2="#1F2C25", bar="#131C17", menu_bg="#1C2822", status_bg="#101814",
        status_fg="#9DB5A5", dock_title="#151F1A", input="#121B16", border="#2D4236",
        separator="#26372D", fg="#E5EFE8", fg2="#9DB5A5", fg3="#5C7365", accent="#62B57E",
        accent_fg="#0B160F", accent2="#D9A441", accent_text="#85C99C", hover="#26382E",
        pressed="#2E5A3C", sel="#335F43", selfg="#FFFFFF", scroll="#2F4639"),
}

BUILTIN_ORDER = ["pro_light", "pro_dark", "midnight_blue", "graphite", "high_contrast",
                 "sahel_sand", "forest", "qgis_native"]


# ----------------------------------------------------------- couleurs
def is_hex(c):
    return bool(_HEX.match(c or ""))


def hex_to_rgb(c):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def rgb_to_hex(rgb):
    return "#%02X%02X%02X" % tuple(max(0, min(255, int(round(v)))) for v in rgb)


def mix(a, b, t):
    """Mélange linéaire a→b (t entre 0 et 1)."""
    ra, rb = hex_to_rgb(a), hex_to_rgb(b)
    return rgb_to_hex(tuple(x + (y - x) * t for x, y in zip(ra, rb)))


def luminance(c):
    def ch(v):
        v /= 255.0
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = hex_to_rgb(c)
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast_ratio(a, b):
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def complete_tokens(tokens, dark=False):
    """Complète un jeu de jetons partiel à partir de bg / fg / accent."""
    t = dict(tokens or {})
    bg = t.get("bg") if is_hex(t.get("bg")) else ("#2B2D31" if dark else "#F3F4F6")
    fg = t.get("fg") if is_hex(t.get("fg")) else ("#E6E8EB" if dark else "#1F2933")
    acc = t.get("accent") if is_hex(t.get("accent")) else "#1F6FB2"
    lift = "#FFFFFF" if not dark else "#000000"
    derived = {
        "bg": bg, "fg": fg, "accent": acc,
        "bg2": mix(bg, "#FFFFFF" if not dark else "#FFFFFF", 0.6 if not dark else 0.05),
        "bar": mix(bg, lift, 0.4 if not dark else 0.15),
        "menu_bg": mix(bg, "#FFFFFF", 0.7) if not dark else mix(bg, "#FFFFFF", 0.04),
        "status_bg": mix(bg, fg, 0.06),
        "status_fg": mix(fg, bg, 0.25),
        "dock_title": mix(bg, fg, 0.05),
        "input": "#FFFFFF" if not dark else mix(bg, "#000000", 0.25),
        "border": mix(bg, fg, 0.2),
        "separator": mix(bg, fg, 0.12),
        "fg2": mix(fg, bg, 0.3),
        "fg3": mix(fg, bg, 0.55),
        "accent_fg": "#FFFFFF" if luminance(acc) < 0.4 else "#000000",
        "accent2": mix(acc, "#2E9C6A", 0.6),
        "accent_text": mix(acc, fg, 0.2),
        "hover": mix(bg, acc, 0.12),
        "pressed": mix(bg, acc, 0.25),
        "sel": mix(bg, acc, 0.3 if not dark else 0.45),
        "selfg": fg if not dark else "#FFFFFF",
        "scroll": mix(bg, fg, 0.25),
    }
    for k in TOKEN_KEYS:
        if not is_hex(t.get(k)):
            t[k] = derived[k]
    return t


def adjust_contrast(tokens, level, dark):
    """level -2…+2 : rapproche ou éloigne le texte et les bordures du fond."""
    if not level:
        return dict(tokens)
    t = dict(tokens)
    pole_fg = "#FFFFFF" if dark else "#000000"
    pole_bg = "#000000" if dark else "#FFFFFF"
    k = 0.25 * level
    for key in ("fg", "fg2", "status_fg", "accent_text"):
        t[key] = mix(t[key], pole_fg, k) if k > 0 else mix(t[key], t["bg"], -k * 0.5)
    for key in ("border", "separator"):
        t[key] = mix(t[key], t["fg"], k * 0.8) if k > 0 else mix(t[key], t["bg"], -k * 0.5)
    if k > 0:
        for key in ("bg", "input"):
            t[key] = mix(t[key], pole_bg, k * 0.5)
    return t


# ----------------------------------------------------------- densité
DENSITY = {
    # (padding bouton v, h ; padding outil ; hauteur ligne liste ; padding menu v)
    "compact": dict(btn_v=2, btn_h=8, tool=1, row=18, menu_v=3, tab_v=3, tab_h=9, edit_v=1),
    "standard": dict(btn_v=4, btn_h=12, tool=2, row=22, menu_v=5, tab_v=5, tab_h=12, edit_v=2),
    "confortable": dict(btn_v=6, btn_h=16, tool=4, row=28, menu_v=7, tab_v=7, tab_h=16, edit_v=4),
}

QSS = Template("""
QWidget { color: $fg; $font_rule }
QMainWindow, QDialog, QDockWidget > QWidget, QStackedWidget, QScrollArea > QWidget > QWidget { background: $bg; }
QMainWindow::separator { background: $separator; width: 3px; height: 3px; }
QMainWindow::separator:hover { background: $accent; }
QMenuBar { background: $bar; color: $fg; border-bottom: 1px solid $separator; }
QMenuBar::item { background: transparent; padding: ${menu_v}px 10px; }
QMenuBar::item:selected { background: $hover; color: $fg; border-radius: ${radius_s}px; }
QMenuBar::item:pressed { background: $pressed; }
QMenu { background: $menu_bg; color: $fg; border: 1px solid $border; padding: 4px; }
QMenu::item { padding: ${menu_v}px 26px ${menu_v}px 28px; border-radius: ${radius_s}px; }
QMenu::item:selected { background: $sel; color: $selfg; }
QMenu::item:disabled { color: $fg3; }
QMenu::separator { height: 1px; background: $separator; margin: 4px 8px; }
QToolBar { background: $bar; border: none; spacing: 2px; padding: ${tool}px; }
QToolBar::separator { background: $separator; width: 1px; height: 1px; margin: 4px 3px; }
QToolBar::handle { background: transparent; width: 6px; border-left: 2px dotted $border; margin: 4px 2px; }
QToolButton { background: transparent; border: 1px solid transparent; border-radius: ${radius}px; padding: ${tool}px; color: $fg; }
QToolButton:hover { background: $hover; border-color: $border; }
QToolButton:pressed, QToolButton:checked { background: $pressed; border-color: $accent; }
QToolButton:disabled, QPushButton:disabled { color: $fg3; }
QToolButton[popupMode="1"] { padding-right: 13px; }
QToolButton::menu-button { background: transparent; border: none; width: 12px; }
QToolButton::menu-arrow, QToolButton::menu-indicator { image: url("$arrow_down"); width: 8px; height: 5px; }
QDockWidget { color: $fg; titlebar-close-icon: none; }
QDockWidget::title { background: $dock_title; color: $fg; padding: 5px 8px; text-align: left; border-left: 3px solid $accent; }
QTabWidget::pane { border: 1px solid $border; top: -1px; background: $bg; }
QTabBar::tab { background: $bg2; color: $fg2; padding: ${tab_v}px ${tab_h}px; border: 1px solid $border; border-bottom: none; margin-right: 1px; border-top-left-radius: ${radius_s}px; border-top-right-radius: ${radius_s}px; }
QTabBar::tab:selected { background: $bg; color: $fg; border-top: 2px solid $accent; }
QTabBar::tab:hover { color: $fg; background: $hover; }
QPushButton { background: $bg2; color: $fg; border: 1px solid $border; border-radius: ${radius}px; padding: ${btn_v}px ${btn_h}px; }
QPushButton:hover { border-color: $accent; background: $hover; }
QPushButton:pressed, QPushButton:checked { background: $pressed; }
QPushButton:default { border: 1px solid $accent; }
QPushButton[xpRole="primary"] { background: $accent; color: $accent_fg; border-color: $accent; }
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateTimeEdit, QPlainTextEdit, QTextEdit {
  background: $input; color: $fg; border: 1px solid $border; border-radius: ${radius_s}px; padding: ${edit_v}px 4px;
  selection-background-color: $sel; selection-color: $selfg; }
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QPlainTextEdit:focus, QTextEdit:focus { border-color: $accent; }
QComboBox { padding-right: 20px; }
QComboBox::drop-down { subcontrol-origin: padding; subcontrol-position: top right; width: 18px; border: none; border-left: 1px solid $border; }
QComboBox::down-arrow { image: url("$arrow_down"); width: 10px; height: 6px; }
QComboBox QAbstractItemView { background-color: $menu_bg; color: $fg; border: 1px solid $border; selection-background-color: $sel; selection-color: $selfg; outline: 0; }
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow, QDateTimeEdit::up-arrow { image: url("$arrow_up"); width: 8px; height: 5px; }
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow, QDateTimeEdit::down-arrow { image: url("$arrow_down"); width: 8px; height: 5px; }
QCheckBox, QRadioButton { color: $fg; spacing: 6px; }
QTreeView::indicator, QListView::indicator, QTableView::indicator { width: 13px; height: 13px; border: 1px solid $fg3; background: $input; border-radius: 3px; }
QTreeView::indicator:checked, QListView::indicator:checked, QTableView::indicator:checked { background: $accent; border-color: $accent; image: url("$check"); }
QTreeView::indicator:indeterminate, QListView::indicator:indeterminate { background: $fg3; border-color: $fg3; }
QCheckBox::indicator, QRadioButton::indicator { width: 13px; height: 13px; border: 1px solid $fg3; background: $input; }
QCheckBox::indicator { border-radius: 3px; }
QRadioButton::indicator { width: 14px; height: 14px; border-radius: 8px; }
QCheckBox::indicator:hover, QRadioButton::indicator:hover { border-color: $accent; }
QCheckBox::indicator:checked { background: $accent; border-color: $accent; image: url("$check"); }
QCheckBox::indicator:indeterminate { background: $fg3; border-color: $fg3; }
QRadioButton::indicator:checked { border-color: $accent; background: qradialgradient(cx:0.5, cy:0.5, radius:0.5, fx:0.5, fy:0.5, stop:0 $accent, stop:0.5 $accent, stop:0.62 $input, stop:1 $input); }
QCheckBox::indicator:disabled, QRadioButton::indicator:disabled { border-color: $separator; background: $bg2; }
QTreeView, QListView, QTableView, QTreeWidget, QListWidget, QTableWidget {
  background: $input; alternate-background-color: $bg2; color: $fg; border: 1px solid $border;
  selection-background-color: $sel; selection-color: $selfg; }
QTreeView::item, QListView::item { min-height: ${row}px; }
QTreeView::item:hover, QListView::item:hover { background: $hover; }
QTreeView::item:selected, QListView::item:selected, QTableView::item:selected { background: $sel; color: $selfg; }
QHeaderView::section { background: $bar; color: $fg2; border: none; border-right: 1px solid $separator; border-bottom: 1px solid $separator; padding: 4px; }
QTableCornerButton::section { background: $bar; border: none; }
QScrollBar:vertical { background: $bg; width: 11px; margin: 0; }
QScrollBar:horizontal { background: $bg; height: 11px; margin: 0; }
QScrollBar::handle:vertical { background: $scroll; min-height: 24px; border-radius: 4px; margin: 2px; }
QScrollBar::handle:horizontal { background: $scroll; min-width: 24px; border-radius: 4px; margin: 2px; }
QScrollBar::handle:hover { background: $accent; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: none; }
QStatusBar { background: $status_bg; color: $status_fg; border-top: 1px solid $separator; }
QStatusBar QLabel { background: transparent; color: $status_fg; }
QStatusBar::item { border: none; }
QStatusBar QLineEdit, QStatusBar QComboBox, QStatusBar QSpinBox, QStatusBar QDoubleSpinBox { padding: 0px 2px; }
QToolTip { background: $menu_bg; color: $fg; border: 1px solid $accent; padding: 4px; }
QProgressBar { background: $input; border: 1px solid $border; border-radius: ${radius_s}px; text-align: center; color: $fg; }
QProgressBar::chunk { background: $accent; border-radius: ${radius_s}px; }
QSlider::groove:horizontal { height: 4px; background: $border; border-radius: 2px; }
QSlider::handle:horizontal { background: $accent; width: 12px; margin: -5px 0; border-radius: 6px; }
QGroupBox { border: 1px solid $border; border-radius: ${radius}px; margin-top: 12px; padding-top: 6px; }
QGroupBox::title { subcontrol-origin: margin; left: 8px; padding: 0 4px; color: $accent_text; }
QLabel[xpRole="title"] { font-size: ${title_size}pt; font-weight: 600; color: $fg; }
QLabel[xpRole="muted"] { color: $fg2; }
QFrame[xpRole="card"] { background: $bg2; border: 1px solid $border; border-radius: ${radius_l}px; }
QgsMessageBar { border-radius: ${radius_s}px; }
""")


def build_qss(tokens, typography=None, arrows=None):
    """Construit la feuille QSS d'un thème déjà complété."""
    ty = typography or {}
    dens = DENSITY.get(ty.get("density"), DENSITY["standard"])
    radius = int(ty.get("radius", 4) or 0)
    family = (ty.get("family") or "").replace('"', "")
    size = int(ty.get("size_pt", 0) or 0)
    rules = []
    if family:
        rules.append('font-family: "%s";' % family)
    if size:
        rules.append("font-size: %dpt;" % size)
    d = dict(tokens)
    d.update(dens)
    d.update(font_rule=" ".join(rules), radius=radius, radius_s=max(0, radius - 1),
             radius_l=radius + 2, title_size=(size or 9) + 5,
             arrow_down=(arrows or {}).get("down", ""), arrow_up=(arrows or {}).get("up", ""),
             check=(arrows or {}).get("check", ""))
    return QSS.substitute(d)


def resolve_theme(theme, overrides=None, contrast=0):
    """Thème brut → jetons complets prêts pour le QSS (ou None pour « natif »)."""
    if theme.get("native"):
        return None
    dark = bool(theme.get("dark"))
    tokens = complete_tokens(theme.get("tokens"), dark)
    for k, v in (overrides or {}).items():
        if k in TOKEN_KEYS and is_hex(v):
            tokens[k] = v
    return adjust_contrast(tokens, contrast, dark)


def validate_theme(theme):
    """Contrôle un thème importé. Retourne (thème nettoyé, liste d'avertissements)."""
    warnings = []
    if not isinstance(theme, dict):
        raise ValueError(tr("Le thème doit être un objet JSON."))
    name = str(theme.get("name") or "").strip()
    if not name:
        raise ValueError(tr("Le thème n'a pas de nom."))
    raw = theme.get("tokens") or {}
    if not isinstance(raw, dict):
        raise ValueError(tr("« tokens » doit être un objet."))
    tokens = {}
    for k, v in raw.items():
        if k not in TOKEN_KEYS:
            warnings.append(tr("Jeton inconnu ignoré : %s") % k)
        elif not is_hex(v):
            warnings.append(tr("Couleur invalide ignorée pour %s : %r") % (k, v))
        else:
            tokens[k] = v.upper()
    clean = {"name": name[:80], "dark": bool(theme.get("dark")),
             "description": str(theme.get("description") or "")[:300],
             "builtin": False, "tokens": tokens}
    full = complete_tokens(tokens, clean["dark"])
    ratio = contrast_ratio(full["fg"], full["bg"])
    if ratio < 4.5:
        warnings.append(tr("Contraste texte/fond faible (%.1f:1, 4.5:1 recommandé).") % ratio)
    return clean, warnings


def duplicate_theme(theme, new_name):
    t = copy.deepcopy(theme)
    t["name"] = new_name
    t["builtin"] = False
    t.pop("native", None)
    if not t.get("tokens"):
        t["tokens"] = complete_tokens({}, t.get("dark", False))
    return t
