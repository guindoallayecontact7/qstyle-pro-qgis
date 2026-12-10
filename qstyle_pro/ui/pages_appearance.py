# -*- coding: utf-8 -*-
"""Pages Apparence : vue d'ensemble, thèmes, typographie, icônes et identité."""
import copy
import html
import os

from ..core.compat import Qt, QtCore, QtGui, QtWidgets
from ..engine import themes as TH
from . import widgets as W
from ..core.i18n import tr

QUICK_TOKENS = ["accent", "accent2", "bg", "bar", "menu_bg", "border", "separator",
                "status_bg", "status_fg", "dock_title"]


# =================================================================== Accueil
class OverviewPage(W.Page):
    def __init__(self, studio):
        super().__init__(studio, tr("Vue d'ensemble"),
                         tr("Résumé du profil actif. Chaque changement s'applique tout de suite à QGIS ; "
                         "« Annuler » revient en arrière et « Avant/après » montre QGIS d'origine."))
        self.summary = QtWidgets.QLabel()
        self.summary.setWordWrap(True)
        self.summary.setTextFormat(Qt.TextFormat.RichText)
        card = QtWidgets.QFrame()
        card.setProperty("xpRole", "card")
        cl = QtWidgets.QVBoxLayout(card)
        cl.addWidget(self.summary)
        self.body.addWidget(card)
        row = QtWidgets.QHBoxLayout()
        for text, page in ((tr("Choisir un thème"), "themes"), (tr("Changer d'espace de travail"), "workspaces"),
                           (tr("Créer une barre d'outils"), "toolbars"), (tr("Gérer les profils"), "profiles")):
            row.addWidget(W.button(text, lambda _=False, p=page: studio.goto(p)))
        row.addStretch(1)
        self.body.addLayout(row)
        self.report = W.muted("")
        self.body.addWidget(self.report)
        self.finish()
        self.refresh()

    def refresh(self):
        d = self.ctl.doc
        th = self.ctl.themes.get(self.ctl.effective_theme_id()) or {}
        ws = self.ctl.active_workspace()
        rows = [
            (tr("Profil"), d["profile"]["name"]),
            (tr("Thème"), th.get("name", "?") + (tr(" (ajusté)") if d["theme"].get("overrides") else "")),
            (tr("Espace de travail"), ws["name"] if ws else "aucun"),
            (tr("Police"), d["typography"].get("family") or tr("police du système")),
            (tr("Densité"), d["typography"].get("density")),
            (tr("Barres personnalisées"), str(len(d["toolbars"].get("custom", [])))),
            (tr("Raccourcis personnels"), str(len(d.get("shortcuts", {})))),
            (tr("Commande rapide"), d["command_center"].get("hotkey")),
        ]
        self.summary.setText("<table cellspacing=6>" + "".join(
            "<tr><td><b>%s</b></td><td>%s</td></tr>" % (k, html.escape(v or ""))
            for k, v in rows) + "</table>")
        rep = self.ctl.last_report
        msg = (tr("Mode sans échec : la configuration n'a pas été appliquée au démarrage "
               "(le démarrage précédent s'était interrompu). ") if self.ctl.safe_mode else "")
        self.report.setText(msg + (tr("Dernière application : ") + " ; ".join(rep) if rep else ""))


# =================================================================== Thèmes
class ThemesPage(W.Page):
    section = "theme"

    def __init__(self, studio):
        super().__init__(studio, tr("Thèmes"),
                         tr("Cliquez sur un thème pour l'appliquer. Dupliquez-le pour créer le vôtre ; "
                         "les thèmes s'importent et s'exportent en JSON."))
        self.gallery = QtWidgets.QListWidget()
        self.gallery.setViewMode(QtWidgets.QListView.ViewMode.IconMode)
        self.gallery.setIconSize(QtCore.QSize(150, 84))
        self.gallery.setGridSize(QtCore.QSize(172, 124))
        self.gallery.setResizeMode(QtWidgets.QListView.ResizeMode.Adjust)
        self.gallery.setMovement(QtWidgets.QListView.Movement.Static)
        self.gallery.setMinimumHeight(270)
        self.gallery.setWordWrap(True)
        self.gallery.itemClicked.connect(self._pick)
        self.body.addWidget(self.gallery)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(W.button(tr("Nouveau…"), self._new))
        row.addWidget(W.button(tr("Dupliquer et modifier"), self._duplicate))
        row.addWidget(W.button(tr("Modifier"), self._edit_selected))
        row.addWidget(W.button(tr("Supprimer"), self._delete))
        row.addStretch(1)
        row.addWidget(W.button(tr("Importer…"), self._import))
        row.addWidget(W.button(tr("Exporter…"), self._export))
        self.body.addLayout(row)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(W.button(tr("Copier le code de partage"), self._share, icon_name="share",
                               tip=tr("Le thème choisi tient dans une ligne de texte à envoyer")))
        row.addWidget(W.button(tr("Coller un code…"), self._paste_code))
        row.addStretch(1)
        self.body.addLayout(row)

        # mode automatique (suit le système)
        abox = QtWidgets.QGroupBox(tr("Clair ou sombre automatique"))
        ag = QtWidgets.QGridLayout(abox)
        self.auto = QtWidgets.QCheckBox(tr("Suivre le mode clair/sombre de Windows"))
        self.auto.toggled.connect(self._auto_toggled)
        ag.addWidget(self.auto, 0, 0, 1, 4)
        self.auto_light = QtWidgets.QComboBox()
        self.auto_dark = QtWidgets.QComboBox()
        self.auto_light.activated.connect(lambda _i: self._auto_pair("auto_light", self.auto_light))
        self.auto_dark.activated.connect(lambda _i: self._auto_pair("auto_dark", self.auto_dark))
        ag.addWidget(QtWidgets.QLabel(tr("Thème clair")), 1, 0)
        ag.addWidget(self.auto_light, 1, 1)
        ag.addWidget(QtWidgets.QLabel(tr("Thème sombre")), 1, 2)
        ag.addWidget(self.auto_dark, 1, 3)
        ag.addWidget(W.muted(tr("Ces deux thèmes servent aussi à la bascule clair/sombre du bouton Thème.")), 2, 0, 1, 4)
        self.body.addWidget(abox)

        # ajustements rapides (surcharges du thème actif)
        box = QtWidgets.QGroupBox(tr("Ajustements du thème actif (couleurs, menus, bordures, barre d'état)"))
        grid = QtWidgets.QGridLayout(box)
        labels = dict(TH.TOKENS)
        self.quick = {}
        for i, key in enumerate(QUICK_TOKENS):
            b = W.ColorButton()
            b.colorChanged.connect(lambda c, k=key: self._override(k, c))
            self.quick[key] = b
            grid.addWidget(QtWidgets.QLabel(labels[key]), i // 2, (i % 2) * 2)
            grid.addWidget(b, i // 2, (i % 2) * 2 + 1)
        clear = W.button(tr("Effacer les ajustements"),
                         lambda: self.ctl.update(lambda d: d["theme"].__setitem__("overrides", {}), ("theme",)))
        grid.addWidget(clear, (len(QUICK_TOKENS) + 1) // 2, 0, 1, 2)
        self.body.addWidget(box)

        # éditeur
        self.editor = ThemeEditor(self)
        self.editor.setVisible(False)
        self.body.addWidget(self.editor)
        self.finish()
        self.refresh()

    def refresh(self):
        cur = self.ctl.effective_theme_id()
        self.gallery.blockSignals(True)
        self.gallery.clear()
        for ident in self.ctl.themes.ids():
            th = self.ctl.themes.get(ident)
            if not th:
                continue
            it = QtWidgets.QListWidgetItem(QtGui.QIcon(W.theme_swatch(th)),
                                           th["name"] + ("" if th.get("builtin") else "  ✎"))
            it.setData(Qt.ItemDataRole.UserRole, ident)
            it.setToolTip(th.get("description") or th["name"])
            self.gallery.addItem(it)
            if ident == cur:
                it.setSelected(True)
                self.gallery.setCurrentItem(it)
        self.gallery.blockSignals(False)
        th = self.ctl.doc["theme"]
        self.auto.blockSignals(True)
        self.auto.setChecked(self.ctl.is_auto())
        self.auto.blockSignals(False)
        for combo, key, dark in ((self.auto_light, "auto_light", False), (self.auto_dark, "auto_dark", True)):
            combo.clear()
            for ident in self.ctl.themes.ids():
                t = self.ctl.themes.get(ident)
                if t and not t.get("native") and bool(t.get("dark")) == dark:
                    combo.addItem(t["name"], ident)
            i = combo.findData(th.get(key))
            combo.setCurrentIndex(max(0, i))
        tokens = self.ctl.resolve_tokens()
        for k, b in self.quick.items():
            b.setEnabled(tokens is not None)
            if tokens:
                b.setColor(tokens[k])

    def scroll_to_editor(self):
        if self.scroll is not None:
            self.scroll.ensureWidgetVisible(self.editor, 0, 0)

    def _current(self):
        it = self.gallery.currentItem()
        return it.data(Qt.ItemDataRole.UserRole) if it else None

    def _pick(self, item):
        self.ctl.set_theme(item.data(Qt.ItemDataRole.UserRole))

    def _auto_toggled(self, on):
        if on:
            self.ctl.set_theme("auto")
        else:
            self.ctl.set_theme(self.ctl.effective_theme_id())

    def _auto_pair(self, key, combo):
        ident = combo.currentData()
        if ident:
            self.ctl.update(lambda d: d["theme"].__setitem__(key, ident), ("theme",))

    def _share(self):
        ident = self._current() or self.ctl.effective_theme_id()
        try:
            code = self.ctl.themes.share_code(ident)
        except ValueError as exc:
            QtWidgets.QMessageBox.information(self, tr("Partager"), str(exc))
            return
        W.show_code(self, tr("Code de partage du thème"), code)

    def _paste_code(self):
        text = W.ask_code(self, tr("Importer un thème depuis un code"))
        if not text:
            return
        try:
            ident, warnings = self.ctl.themes.import_code(text)
        except ValueError as exc:
            QtWidgets.QMessageBox.warning(self, "Code non reconnu", str(exc))
            return
        self.ctl.set_theme(ident)
        self.refresh()

    def _override(self, key, color):
        self.ctl.update(lambda d: d["theme"]["overrides"].__setitem__(key, color), ("theme",))

    def _new(self):
        base = TH.duplicate_theme(TH.BUILTIN_THEMES["pro_light"], tr("Nouveau thème"))
        self.editor.open(base, None)

    def _duplicate(self):
        ident = self._current()
        if not ident:
            return
        th = self.ctl.themes.get(ident)
        new = TH.duplicate_theme(th, th["name"] + tr(" (copie)"))
        new["tokens"] = TH.complete_tokens(th.get("tokens"), th.get("dark"))
        if ident == self.ctl.effective_theme_id():   # garde les ajustements en cours
            new["tokens"].update(self.ctl.doc["theme"].get("overrides", {}))
        self.editor.open(new, None)

    def _edit_selected(self):
        ident = self._current()
        if not ident:
            return
        if self.ctl.themes.is_builtin(ident):
            QtWidgets.QMessageBox.information(self, tr("Thème intégré"),
                                              tr("Les thèmes intégrés ne se modifient pas : une copie va être créée."))
            return self._duplicate()
        self.editor.open(self.ctl.themes.get(ident), ident)

    def _delete(self):
        ident = self._current()
        if not ident or self.ctl.themes.is_builtin(ident):
            return
        if not W.confirm(self, tr("Supprimer"), tr("Supprimer ce thème ? Une copie reste dans les sauvegardes.")):
            return
        self.ctl.themes.delete(ident)
        if ident == self.ctl.effective_theme_id():
            self.ctl.set_theme("pro_light")
        self.refresh()

    def _import(self):
        path, _ = QtWidgets.QFileDialog.getOpenFileName(self, tr("Importer un thème"), "", tr("Thème (*.qstheme *.xptheme *.json)"))
        if not path:
            return
        try:
            ident, warnings = self.ctl.themes.import_file(path)
        except Exception as exc:
            QtWidgets.QMessageBox.warning(self, "Import impossible", str(exc))
            return
        self.refresh()
        if warnings:
            QtWidgets.QMessageBox.information(self, tr("Thème importé"), "\n".join(warnings))
        self.ctl.set_theme(ident)

    def _export(self):
        ident = self._current()
        if not ident:
            return
        path, _ = QtWidgets.QFileDialog.getSaveFileName(self, tr("Exporter le thème"), ident + ".qstheme",
                                                        tr("Thème (*.qstheme *.json)"))
        if path:
            try:
                self.ctl.themes.export(ident, path)
            except Exception as exc:
                QtWidgets.QMessageBox.warning(self, "Export impossible", str(exc))


class ThemeEditor(QtWidgets.QGroupBox):
    def __init__(self, page):
        super().__init__(tr("Éditeur de thème"))
        self.page = page
        self.ctl = page.ctl
        self.ident = None
        self.theme = None
        lay = QtWidgets.QHBoxLayout(self)
        left = QtWidgets.QVBoxLayout()
        form = QtWidgets.QFormLayout()
        self.name = QtWidgets.QLineEdit()
        self.desc = QtWidgets.QLineEdit()
        self.dark = QtWidgets.QCheckBox(tr("Thème sombre"))
        form.addRow(tr("Nom"), self.name)
        form.addRow(tr("Description"), self.desc)
        form.addRow("", self.dark)
        left.addLayout(form)
        gen = QtWidgets.QHBoxLayout()
        self.g_bg, self.g_fg, self.g_acc = W.ColorButton(), W.ColorButton(), W.ColorButton()
        for lab, b in ((tr("Fond"), self.g_bg), (tr("Texte"), self.g_fg), (tr("Accent"), self.g_acc)):
            gen.addWidget(QtWidgets.QLabel(lab))
            gen.addWidget(b)
        gen.addWidget(W.button(tr("Générer les autres couleurs"), self._generate,
                               tip=tr("Calcule toutes les teintes à partir du fond, du texte et de l'accent.")))
        gen.addStretch(1)
        left.addLayout(gen)
        grid = QtWidgets.QGridLayout()
        self.buttons = {}
        for i, (key, label) in enumerate(TH.TOKENS):
            b = W.ColorButton()
            b.colorChanged.connect(self._changed)
            self.buttons[key] = b
            grid.addWidget(QtWidgets.QLabel(label), i // 2, (i % 2) * 2)
            grid.addWidget(b, i // 2, (i % 2) * 2 + 1)
        left.addLayout(grid)
        self.ratio = W.muted("")
        left.addWidget(self.ratio)
        btns = QtWidgets.QHBoxLayout()
        btns.addWidget(W.button(tr("Enregistrer et appliquer"), self._save, primary=True))
        btns.addWidget(W.button(tr("Fermer l'éditeur"), lambda: self.setVisible(False)))
        btns.addStretch(1)
        left.addLayout(btns)
        lay.addLayout(left, 3)
        right = QtWidgets.QVBoxLayout()
        right.addWidget(QtWidgets.QLabel(tr("Aperçu (rien n'est appliqué à QGIS avant l'enregistrement)")))
        self.preview = W.LivePreview()
        right.addWidget(self.preview, 1)
        lay.addLayout(right, 4)
        self.dark.toggled.connect(self._changed)

    def open(self, theme, ident):
        self.ident = ident
        self.theme = copy.deepcopy(theme)
        tokens = TH.complete_tokens(theme.get("tokens"), theme.get("dark"))
        self.name.setText(theme["name"])
        self.desc.setText(theme.get("description", ""))
        self.dark.blockSignals(True)
        self.dark.setChecked(bool(theme.get("dark")))
        self.dark.blockSignals(False)
        for k, b in self.buttons.items():
            b.setColor(tokens[k])
        self.g_bg.setColor(tokens["bg"])
        self.g_fg.setColor(tokens["fg"])
        self.g_acc.setColor(tokens["accent"])
        self.setVisible(True)
        self._changed()
        QtCore.QTimer.singleShot(0, self.page.scroll_to_editor)

    def tokens(self):
        return {k: b.color() for k, b in self.buttons.items()}

    def _generate(self):
        tk = TH.complete_tokens({"bg": self.g_bg.color(), "fg": self.g_fg.color(),
                                 "accent": self.g_acc.color()}, self.dark.isChecked())
        for k, b in self.buttons.items():
            b.setColor(tk[k])
        self._changed()

    def _changed(self, *_):
        tk = self.tokens()
        ty = self.ctl.doc["typography"]
        self.preview.set_qss(self.ctl.theme_engine.qss_for(tk, ty))
        r = TH.contrast_ratio(tk["fg"], tk["bg"])
        r2 = TH.contrast_ratio(tk["selfg"], tk["sel"])
        verdict = "bon" if r >= 7 else ("suffisant" if r >= 4.5 else "insuffisant")
        self.ratio.setText(tr("Contraste texte/fond : %.1f:1 (%s) — texte sélectionné : %.1f:1") % (r, verdict, r2))

    def _save(self):
        name = self.name.text().strip()
        if not name:
            QtWidgets.QMessageBox.warning(self, "Nom manquant", "Donnez un nom au thème.")
            return
        theme = {"name": name, "description": self.desc.text().strip(), "dark": self.dark.isChecked(),
                 "tokens": self.tokens()}
        try:
            ident, warnings = self.ctl.themes.save(theme, self.ident)
        except ValueError as exc:
            QtWidgets.QMessageBox.warning(self, "Thème invalide", str(exc))
            return
        self.ident = ident
        self.ctl.set_theme(ident)
        self.page.refresh()
        if warnings:
            self.ratio.setText(self.ratio.text() + "\n" + "\n".join(warnings))


# =================================================================== Typographie
class TypographyPage(W.Page):
    section = "typography"

    def __init__(self, studio):
        super().__init__(studio, tr("Typographie et affichage"),
                         tr("Police, taille du texte, densité, taille des icônes, arrondis et contraste. "
                         "Les changements s'appliquent immédiatement."))
        form = QtWidgets.QFormLayout()
        self.family = QtWidgets.QFontComboBox()
        self.use_system = QtWidgets.QCheckBox(tr("Police du système"))
        fam = QtWidgets.QHBoxLayout()
        fam.addWidget(self.family, 1)
        fam.addWidget(self.use_system)
        form.addRow(tr("Police"), fam)
        self.size = QtWidgets.QSpinBox()
        self.size.setRange(0, 24)
        self.size.setSpecialValueText(tr("taille du système"))
        self.size.setSuffix(" pt")
        form.addRow(tr("Taille du texte"), self.size)
        self.spacing = QtWidgets.QSpinBox()
        self.spacing.setRange(-10, 30)
        self.spacing.setSuffix(" %")
        form.addRow(tr("Espacement des lettres"), self.spacing)
        self.density = QtWidgets.QComboBox()
        for k, lab in (("compact", tr("Compacte")), ("standard", tr("Standard")), ("confortable", tr("Confortable"))):
            self.density.addItem(lab, k)
        form.addRow(tr("Densité de l'interface"), self.density)
        self.icons = QtWidgets.QComboBox()
        for v in (0, 16, 20, 24, 28, 32, 40, 48):
            self.icons.addItem(tr("taille QGIS") if v == 0 else "%d px" % v, v)
        form.addRow(tr("Taille des icônes"), self.icons)
        self.radius = QtWidgets.QSlider(Qt.Orientation.Horizontal)
        self.radius.setRange(0, 12)
        form.addRow(tr("Arrondi des angles"), self.radius)
        self.contrast = QtWidgets.QSlider(Qt.Orientation.Horizontal)
        self.contrast.setRange(-2, 2)
        self.contrast.setTickPosition(QtWidgets.QSlider.TickPosition.TicksBelow)
        form.addRow(tr("Contraste"), self.contrast)
        self.body.addLayout(form)
        self.preview = W.LivePreview()
        self.preview.setMinimumHeight(280)
        self.body.addWidget(QtWidgets.QLabel(tr("Aperçu")))
        self.body.addWidget(self.preview)
        self.finish()
        self.refresh()
        self.family.currentFontChanged.connect(self._push)
        self.use_system.toggled.connect(self._push)
        for w in (self.size, self.spacing):
            w.valueChanged.connect(self._push)
        for w in (self.density, self.icons):
            w.currentIndexChanged.connect(self._push)
        for w in (self.radius, self.contrast):
            w.valueChanged.connect(self._push)

    def refresh(self):
        ty = self.ctl.doc["typography"]
        ws = [self.family, self.use_system, self.size, self.spacing, self.density, self.icons,
              self.radius, self.contrast]
        for w in ws:
            w.blockSignals(True)
        self.use_system.setChecked(not ty.get("family"))
        if ty.get("family"):
            self.family.setCurrentFont(QtGui.QFont(ty["family"]))
        self.family.setEnabled(bool(ty.get("family")))
        self.size.setValue(ty.get("size_pt", 0))
        self.spacing.setValue(ty.get("letter_spacing", 0))
        self.density.setCurrentIndex(max(0, self.density.findData(ty.get("density"))))
        self.icons.setCurrentIndex(max(0, self.icons.findData(ty.get("icon_size", 0))))
        self.radius.setValue(ty.get("radius", 4))
        self.contrast.setValue(ty.get("contrast", 0))
        for w in ws:
            w.blockSignals(False)
        self._preview()

    def _values(self):
        return {"family": "" if self.use_system.isChecked() else self.family.currentFont().family(),
                "size_pt": self.size.value(), "letter_spacing": self.spacing.value(),
                "density": self.density.currentData(), "icon_size": self.icons.currentData(),
                "radius": self.radius.value(), "contrast": self.contrast.value()}

    def _push(self, *_):
        self.family.setEnabled(not self.use_system.isChecked())
        vals = self._values()
        self.ctl.update(lambda d: d["typography"].update(vals), ("typography",))
        self._preview()

    def _preview(self):
        tokens = self.ctl.resolve_tokens()
        if tokens is None:
            tokens = TH.complete_tokens({}, False)
        self.preview.set_qss(self.ctl.theme_engine.qss_for(tokens, self.ctl.doc["typography"]))


# =================================================================== Identité
class BrandingPage(W.Page):
    section = "branding"

    def __init__(self, studio):
        super().__init__(studio, tr("Icônes et identité visuelle"),
                         tr("Logo, badge dans la barre de menus, texte de la barre d'état, préfixe du titre, "
                         "bibliothèque d'icônes (SVG, PNG…) et palettes de couleurs."))
        form = QtWidgets.QFormLayout()
        self.prefix = QtWidgets.QLineEdit()
        self.prefix.setPlaceholderText(tr("ex. : Mon équipe – Géomatique"))
        form.addRow(tr("Préfixe du titre de la fenêtre"), self.prefix)
        self.badge = QtWidgets.QLineEdit()
        self.badge.setPlaceholderText(tr("ex. : Prénom · SIG"))
        form.addRow(tr("Texte du badge"), self.badge)
        self.show_badge = QtWidgets.QCheckBox(tr("Afficher le badge en haut à droite"))
        form.addRow("", self.show_badge)
        self.status = QtWidgets.QLineEdit()
        form.addRow(tr("Texte de la barre d'état"), self.status)
        logo_row = QtWidgets.QHBoxLayout()
        self.logo = QtWidgets.QLineEdit()
        self.logo.setReadOnly(True)
        logo_row.addWidget(self.logo, 1)
        logo_row.addWidget(W.button(tr("Choisir…"), self._pick_logo))
        logo_row.addWidget(W.button(tr("Retirer"), lambda: self._set("logo_path", "")))
        form.addRow(tr("Logo"), logo_row)
        self.logo_view = QtWidgets.QLabel()
        self.logo_view.setMinimumHeight(48)
        form.addRow("", self.logo_view)
        self.app_icon = QtWidgets.QCheckBox(tr("Utiliser le logo comme icône de la fenêtre QGIS"))
        form.addRow("", self.app_icon)
        self.body.addLayout(form)
        for w, key in ((self.prefix, "title_prefix"), (self.badge, "badge_text"), (self.status, "status_text")):
            w.editingFinished.connect(lambda w=w, k=key: self._set(k, w.text().strip()))
        self.show_badge.toggled.connect(lambda v: self._set("show_badge", v))
        self.app_icon.toggled.connect(lambda v: self._set("app_icon_from_logo", v))

        lib = QtWidgets.QGroupBox(tr("Bibliothèque d'icônes"))
        ll = QtWidgets.QVBoxLayout(lib)
        self.library = QtWidgets.QListWidget()
        self.library.setViewMode(QtWidgets.QListView.ViewMode.IconMode)
        self.library.setIconSize(QtCore.QSize(32, 32))
        self.library.setGridSize(QtCore.QSize(86, 70))
        self.library.setResizeMode(QtWidgets.QListView.ResizeMode.Adjust)
        self.library.setMinimumHeight(150)
        ll.addWidget(self.library)
        r = QtWidgets.QHBoxLayout()
        r.addWidget(W.button(tr("Importer des icônes…"), self._import_icons))
        r.addWidget(W.button(tr("Utiliser comme logo"), self._icon_as_logo))
        r.addWidget(W.button(tr("Ouvrir le dossier"), self._open_folder))
        r.addStretch(1)
        ll.addLayout(r)
        ll.addWidget(W.muted(tr("Les icônes importées servent aux barres d'outils personnalisées "
                             "(page « Barres d'outils ») et au logo. Elles sont copiées dans le dossier "
                             "du plugin et incluses dans les profils exportés.")))
        self.body.addWidget(lib)

        pal = QtWidgets.QGroupBox(tr("Palettes de couleurs"))
        pl = QtWidgets.QVBoxLayout(pal)
        self.palettes = QtWidgets.QListWidget()
        self.palettes.setMaximumHeight(130)
        pl.addWidget(self.palettes)
        r2 = QtWidgets.QHBoxLayout()
        r2.addWidget(W.button(tr("Palette du thème actif"), self._palette_from_theme))
        r2.addWidget(W.button(tr("Nouvelle palette…"), self._new_palette))
        r2.addWidget(W.button(tr("Créer un thème depuis la palette"), self._theme_from_palette))
        r2.addWidget(W.button(tr("Supprimer"), self._del_palette))
        r2.addStretch(1)
        pl.addLayout(r2)
        self.body.addWidget(pal)
        self.finish()
        self.refresh()

    def _set(self, key, value):
        self.ctl.update(lambda d: d["branding"].__setitem__(key, value), ("branding",))
        self.refresh()

    def refresh(self):
        b = self.ctl.doc["branding"]
        for w, key in ((self.prefix, "title_prefix"), (self.badge, "badge_text"), (self.status, "status_text"),
                       (self.logo, "logo_path")):
            w.blockSignals(True)
            w.setText(b.get(key, ""))
            w.blockSignals(False)
        for w, key in ((self.show_badge, "show_badge"), (self.app_icon, "app_icon_from_logo")):
            w.blockSignals(True)
            w.setChecked(bool(b.get(key)))
            w.blockSignals(False)
        pm = QtGui.QPixmap(b.get("logo_path") or "")
        self.logo_view.setPixmap(pm.scaledToHeight(48, Qt.TransformationMode.SmoothTransformation)
                                 if not pm.isNull() else QtGui.QPixmap())
        self.library.clear()
        for p in self.ctl.branding.library():
            it = QtWidgets.QListWidgetItem(QtGui.QIcon(p), os.path.basename(p))
            it.setData(Qt.ItemDataRole.UserRole, p)
            self.library.addItem(it)
        self.palettes.clear()
        for pal in b.get("palettes", []):
            pm = QtGui.QPixmap(16 * max(1, len(pal["colors"])), 16)
            p = QtGui.QPainter(pm)
            for i, c in enumerate(pal["colors"]):
                p.fillRect(i * 16, 0, 16, 16, QtGui.QColor(c))
            p.end()
            self.palettes.addItem(QtWidgets.QListWidgetItem(QtGui.QIcon(pm), pal["name"]))
        self.palettes.setIconSize(QtCore.QSize(96, 16))

    def _pick_logo(self):
        path, _ = QtWidgets.QFileDialog.getOpenFileName(self, tr("Logo"), "", tr("Images (*.svg *.png *.jpg *.jpeg *.ico)"))
        if path:
            try:
                path = self.ctl.branding.import_icon(path)
            except Exception as exc:
                QtWidgets.QMessageBox.warning(self, "Logo", str(exc))
                return
            self._set("logo_path", path)

    def _import_icons(self):
        paths, _ = QtWidgets.QFileDialog.getOpenFileNames(self, tr("Importer des icônes"), "",
                                                          tr("Images (*.svg *.png *.jpg *.jpeg *.ico *.bmp *.gif *.webp)"))
        errors = []
        for p in paths:
            try:
                self.ctl.branding.import_icon(p)
            except Exception as exc:
                errors.append(str(exc))
        self.refresh()
        if errors:
            QtWidgets.QMessageBox.warning(self, "Icônes", "\n".join(errors))

    def _icon_as_logo(self):
        it = self.library.currentItem()
        if it:
            self._set("logo_path", it.data(Qt.ItemDataRole.UserRole))

    def _open_folder(self):
        QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(self.ctl.storage.path("icons")))

    def _palette_from_theme(self):
        tk = self.ctl.resolve_tokens()
        if not tk:
            return
        th = self.ctl.themes.get(self.ctl.effective_theme_id())
        cols = [tk[k] for k in ("bg", "bar", "fg", "accent", "accent2", "sel")]
        self._add_palette(th["name"], cols)

    def _new_palette(self):
        name = W.ask_text(self, tr("Nouvelle palette"), tr("Nom de la palette"))
        if not name:
            return
        cols = []
        for _ in range(6):
            c = QtWidgets.QColorDialog.getColor(QtGui.QColor("#1F6FB2"), self,
                                                tr("Couleur %d (Annuler pour terminer)") % (len(cols) + 1))
            if not c.isValid():
                break
            cols.append(c.name().upper())
        if cols:
            self._add_palette(name, cols)

    def _add_palette(self, name, cols):
        self.ctl.update(lambda d: d["branding"]["palettes"].append({"name": name, "colors": cols}), ("branding",))
        self.refresh()

    def _del_palette(self):
        i = self.palettes.currentRow()
        if i >= 0:
            self.ctl.update(lambda d: d["branding"]["palettes"].pop(i), ("branding",))
            self.refresh()

    def _theme_from_palette(self):
        i = self.palettes.currentRow()
        pals = self.ctl.doc["branding"].get("palettes", [])
        if i < 0 or i >= len(pals):
            return
        cols = pals[i]["colors"]
        dark = TH.luminance(cols[0]) < 0.3
        fg = next((c for c in cols if TH.contrast_ratio(c, cols[0]) >= 4.5), "#FFFFFF" if dark else "#1F2933")
        acc = next((c for c in cols[1:] if c != fg), "#1F6FB2")
        theme = {"name": pals[i]["name"], "dark": dark, "description": tr("Créé depuis une palette"),
                 "tokens": TH.complete_tokens({"bg": cols[0], "fg": fg, "accent": acc}, dark)}
        self.studio.goto("themes")
        self.studio.pages["themes"].editor.open(theme, None)
