# -*- coding: utf-8 -*-
"""Pages Système : démarrage, centre de commandes, profils, journal et sauvegardes."""
import os

from ..core.compat import Qt, QtCore, QtGui, QtWidgets
from ..core import config as C
from ..core import i18n
from ..engine.shortcut_engine import portable
from ..core.compat import key_sequence_text
from . import widgets as W
from ..core.i18n import tr

UR = Qt.ItemDataRole.UserRole


# ============================================================ Démarrage
class StartupPage(W.Page):
    section = "startup"

    def __init__(self, studio):
        super().__init__(studio, tr("Démarrage"),
                         tr("Tableau de bord affiché à l'ouverture de QGIS : message, logo du profil, "
                         "projets récents, espaces de travail et commandes favorites."))
        form = QtWidgets.QFormLayout()
        self.show = QtWidgets.QCheckBox(tr("Afficher le tableau de bord au démarrage"))
        self.welcome = QtWidgets.QPlainTextEdit()
        self.welcome.setMaximumHeight(80)
        self.recent = QtWidgets.QCheckBox(tr("Projets récents"))
        self.count = QtWidgets.QSpinBox()
        self.count.setRange(3, 20)
        self.ws = QtWidgets.QCheckBox(tr("Raccourcis vers les espaces de travail"))
        self.favs = QtWidgets.QCheckBox(tr("Commandes favorites"))
        form.addRow("", self.show)
        form.addRow(tr("Message de bienvenue"), self.welcome)
        form.addRow("", self.recent)
        form.addRow(tr("Nombre de projets"), self.count)
        form.addRow("", self.ws)
        form.addRow("", self.favs)
        self.body.addLayout(form)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(W.button(tr("Afficher le tableau de bord maintenant"), studio.plugin.show_dashboard, primary=True))
        row.addWidget(W.button(tr("Relancer l'assistant de bienvenue"), studio.plugin.show_welcome, icon_name="magic"))
        row.addStretch(1)
        self.body.addLayout(row)
        lrow = QtWidgets.QHBoxLayout()
        lrow.addWidget(QtWidgets.QLabel(tr("Langue de QStyle Pro")))
        self.lang = QtWidgets.QComboBox()
        from .welcome import LANG_LABELS
        for key, label in LANG_LABELS:
            self.lang.addItem(label, key)
        self.lang.setCurrentIndex(max(0, self.lang.findData(i18n.preference())))
        self.lang.activated.connect(self._lang_changed)
        lrow.addWidget(self.lang)
        lrow.addWidget(W.muted(tr("Prend effet au prochain démarrage de QGIS.")))
        lrow.addStretch(1)
        self.body.addLayout(lrow)
        self.body.addWidget(W.muted(tr("Le logo vient de la page « Icônes et identité ». Le tableau de bord ne "
                                    "fait qu'ouvrir des projets existants : il ne les modifie jamais.")))
        self.finish()
        self.refresh()
        self.show.toggled.connect(lambda v: self._set("show_dashboard", v))
        self.recent.toggled.connect(lambda v: self._set("show_recent", v))
        self.ws.toggled.connect(lambda v: self._set("show_workspaces", v))
        self.favs.toggled.connect(lambda v: self._set("show_favorites", v))
        self.count.valueChanged.connect(lambda v: self._set("recent_count", v))
        self.welcome.textChanged.connect(self._welcome_changed)
        self._wtimer = QtCore.QTimer(self)
        self._wtimer.setSingleShot(True)
        self._wtimer.setInterval(600)
        self._wtimer.timeout.connect(lambda: self._set("welcome", self.welcome.toPlainText()))

    def _lang_changed(self, _i):
        try:
            i18n.set_preference(self.lang.currentData())
        except ImportError:
            return

    def _welcome_changed(self):
        self._wtimer.start()

    def _set(self, key, value):
        self.ctl.update(lambda d: d["startup"].__setitem__(key, value), ("startup",))

    def refresh(self):
        s = self.ctl.doc["startup"]
        for w in (self.show, self.recent, self.ws, self.favs, self.count, self.welcome):
            w.blockSignals(True)
        self.show.setChecked(s.get("show_dashboard", True))
        self.recent.setChecked(s.get("show_recent", True))
        self.ws.setChecked(s.get("show_workspaces", True))
        self.favs.setChecked(s.get("show_favorites", True))
        self.count.setValue(s.get("recent_count", 8))
        if self.welcome.toPlainText() != s.get("welcome", ""):
            self.welcome.setPlainText(s.get("welcome", ""))
        for w in (self.show, self.recent, self.ws, self.favs, self.count, self.welcome):
            w.blockSignals(False)


# ============================================================ Centre de commandes
class CommandCenterPage(W.Page):
    section = "command_center"

    def __init__(self, studio):
        super().__init__(studio, tr("Centre de commandes"),
                         tr("Recherche globale des commandes de QGIS, des extensions et des traitements. "
                         "Ouvrez-le avec le raccourci ci-dessous ; les favoris apparaissent en premier."))
        form = QtWidgets.QFormLayout()
        hk = QtWidgets.QHBoxLayout()
        self.hotkey = QtWidgets.QKeySequenceEdit()
        hk.addWidget(self.hotkey)
        hk.addWidget(W.button(tr("Enregistrer"), self._save_hotkey))
        hk.addStretch(1)
        form.addRow(tr("Raccourci d'ouverture"), hk)
        self.body.addLayout(form)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(W.button(tr("Ouvrir le centre de commandes"), studio.plugin.show_palette, primary=True))
        row.addWidget(W.button(tr("Effacer l'historique"), self._clear_history))
        row.addWidget(W.button(tr("Actualiser la liste des commandes"), self._refresh_registry))
        row.addStretch(1)
        self.body.addLayout(row)
        grid = QtWidgets.QHBoxLayout()
        fbox = QtWidgets.QGroupBox(tr("Favoris"))
        fl = QtWidgets.QVBoxLayout(fbox)
        self.favs = QtWidgets.QListWidget()
        fl.addWidget(self.favs)
        fr = QtWidgets.QHBoxLayout()
        fr.addWidget(W.button(tr("Monter"), lambda: self._move(-1)))
        fr.addWidget(W.button(tr("Descendre"), lambda: self._move(1)))
        fr.addWidget(W.button(tr("Retirer"), self._remove))
        fl.addLayout(fr)
        grid.addWidget(fbox)
        pbox = QtWidgets.QGroupBox(tr("Ajouter des favoris"))
        pl = QtWidgets.QVBoxLayout(pbox)
        self.picker = W.CommandPicker(self.ctl.registry)
        self.picker.activated.connect(lambda i: self._add([i]))
        pl.addWidget(self.picker)
        pl.addWidget(W.button(tr("← Ajouter la sélection"), lambda: self._add(self.picker.selected_ids())))
        grid.addWidget(pbox)
        self.body.addLayout(grid, 1)
        self.stats = W.muted("")
        self.body.addWidget(self.stats)
        self.refresh()

    def refresh(self):
        cc = self.ctl.doc["command_center"]
        self.hotkey.setKeySequence(QtGui.QKeySequence(cc.get("hotkey", "")))
        self.favs.clear()
        for ident in cc.get("favorites", []):
            cmd = self.ctl.registry.commands.get(ident)
            it = QtWidgets.QListWidgetItem(cmd.icon() if cmd else QtGui.QIcon(), W.item_label(self.ctl.registry, ident))
            it.setData(UR, ident)
            self.favs.addItem(it)
        freq = self.ctl.usage.frequent(5)
        self.stats.setText(tr("%d commandes indexées. Les plus utilisées : %s") % (
            len(self.ctl.registry.commands),
            ", ".join(W.item_label(self.ctl.registry, i) for i in freq) or tr("aucune pour l'instant")))

    def _favs(self):
        return list(self.ctl.doc["command_center"].get("favorites", []))

    def _store(self, favs):
        self.ctl.update(lambda d: d["command_center"].__setitem__("favorites", favs), ("command_center",))
        self.refresh()

    def _add(self, ids):
        favs = self._favs()
        favs += [i for i in ids if i not in favs]
        self._store(favs)

    def _move(self, step):
        favs = self._favs()
        i = self.favs.currentRow()
        j = i + step
        if 0 <= i < len(favs) and 0 <= j < len(favs):
            favs[i], favs[j] = favs[j], favs[i]
            self._store(favs)
            self.favs.setCurrentRow(j)

    def _remove(self):
        favs = self._favs()
        i = self.favs.currentRow()
        if 0 <= i < len(favs):
            favs.pop(i)
            self._store(favs)

    def _save_hotkey(self):
        seq = portable(key_sequence_text(self.hotkey.keySequence())) or "Ctrl+Shift+P"
        self.ctl.update(lambda d: d["command_center"].__setitem__("hotkey", seq), ("command_center",))
        self.studio.plugin.update_hotkey()

    def _clear_history(self):
        self.ctl.usage.clear()
        self.refresh()

    def _refresh_registry(self):
        self.ctl.registry.refresh()
        self.picker.fill()
        self.refresh()


# ============================================================ Profils
class ProfilesPage(W.Page):
    section = None

    def __init__(self, studio):
        super().__init__(studio, tr("Profils"),
                         tr("Un profil conserve tout : thème, typographie, espaces, barres, raccourcis, identité, "
                         "démarrage. Exportez-le pour le partager avec vos collègues."))
        self.list = QtWidgets.QListWidget()
        self.list.setMinimumHeight(200)
        self.list.itemDoubleClicked.connect(lambda *_: self._activate())
        self.body.addWidget(self.list)
        r1 = QtWidgets.QHBoxLayout()
        for text, slot, prim in ((tr("Activer"), self._activate, True), (tr("Nouveau…"), self._new, False),
                                 (tr("Dupliquer…"), self._duplicate, False), (tr("Renommer…"), self._rename, False),
                                 (tr("Supprimer"), self._delete, False)):
            r1.addWidget(W.button(text, slot, primary=prim))
        r1.addStretch(1)
        self.body.addLayout(r1)
        r2 = QtWidgets.QHBoxLayout()
        r2.addWidget(W.button(tr("Exporter…"), self._export))
        r2.addWidget(W.button(tr("Importer…"), self._import))
        r2.addWidget(W.button(tr("Sauvegarder maintenant"), self._backup))
        r2.addWidget(W.button(tr("Restaurer une sauvegarde…"), self._restore))
        r2.addStretch(1)
        self.body.addLayout(r2)
        team = QtWidgets.QGroupBox(tr("Partage d'équipe"))
        tl = QtWidgets.QVBoxLayout(team)
        trow = QtWidgets.QHBoxLayout()
        self.team = QtWidgets.QLineEdit()
        self.team.setReadOnly(True)
        self.team.setPlaceholderText(tr("Dossier partagé (réseau, OneDrive, SharePoint synchronisé…)"))
        trow.addWidget(self.team, 1)
        trow.addWidget(W.button(tr("Choisir…"), self._pick_team))
        trow.addWidget(W.button(tr("Publier le profil actif"), self._publish))
        tl.addLayout(trow)
        self.team_list = QtWidgets.QListWidget()
        self.team_list.setMaximumHeight(140)
        tl.addWidget(self.team_list)
        tl.addWidget(W.button(tr("Importer le profil sélectionné"), self._import_team))
        self.body.addWidget(team)
        self.info = W.muted("")
        self.body.addWidget(self.info)
        self.finish()
        self.refresh()

    def refresh(self):
        pm = self.ctl.profiles
        active = pm.active_id()
        self.list.clear()
        for ident in pm.ids():
            try:
                doc = C.read_json(self.ctl.storage.path("profiles", ident + ".json"))
                name = doc.get("profile", {}).get("name", ident)
                mod = doc.get("profile", {}).get("modified", "")
            except (OSError, ValueError):
                name, mod = ident + tr(" (illisible)"), ""
            it = QtWidgets.QListWidgetItem("%s%s    %s" % (name, tr("  ● actif") if ident == active else "",
                                                          (tr("modifié le ") + mod.replace("T", " ")) if mod else ""))
            it.setData(UR, ident)
            self.list.addItem(it)
            if ident == active:
                self.list.setCurrentItem(it)
        folder = self.ctl.doc["options"].get("team_folder", "")
        self.team.setText(folder)
        self.team_list.clear()
        if folder:
            for p in pm.shared_bundles(folder):
                it = QtWidgets.QListWidgetItem(os.path.basename(p))
                it.setData(UR, p)
                self.team_list.addItem(it)
        self.info.setText(tr("Données du plugin : ") + self.ctl.storage.root)

    def _cur(self):
        it = self.list.currentItem()
        return it.data(UR) if it else None

    def _activate(self):
        ident = self._cur()
        if ident and ident != self.ctl.profiles.active_id():
            report = self.ctl.switch_profile(ident)
            self.studio.refresh_all()
            if report:
                self.info.setText("\n".join(report))

    def _new(self):
        name = W.ask_text(self, tr("Nouveau profil"), tr("Nom du profil"))
        if name:
            self.ctl.profiles.create(name)
            self.refresh()

    def _duplicate(self):
        ident = self._cur()
        if ident:
            self.ctl.save_now()
            name = W.ask_text(self, tr("Dupliquer"), tr("Nom de la copie"))
            if name:
                self.ctl.profiles.duplicate(ident, name)
                self.refresh()

    def _rename(self):
        ident = self._cur()
        if not ident:
            return
        name = W.ask_text(self, tr("Renommer"), tr("Nouveau nom"))
        if not name:
            return
        if ident == self.ctl.profiles.active_id():
            self.ctl.update(lambda d: d["profile"].__setitem__("name", name), ("profile",))
            self.ctl.save_now()
        else:
            self.ctl.profiles.rename(ident, name)
        self.refresh()

    def _delete(self):
        ident = self._cur()
        if not ident:
            return
        if not W.confirm(self, tr("Supprimer"), tr("Supprimer ce profil ? Une copie reste dans les sauvegardes.")):
            return
        try:
            self.ctl.profiles.delete(ident)
        except ValueError as exc:
            QtWidgets.QMessageBox.information(self, tr("Profil"), str(exc))
        self.refresh()

    def _export(self):
        ident = self._cur()
        if not ident:
            return
        self.ctl.save_now()
        path, _ = QtWidgets.QFileDialog.getSaveFileName(self, tr("Exporter le profil"), ident + ".qsprofile",
                                                        tr("Profil QStyle Pro (*.qsprofile)"))
        if path:
            try:
                self.ctl.profiles.export_bundle(ident, path)
                self.info.setText(tr("Profil exporté : ") + path)
            except Exception as exc:
                QtWidgets.QMessageBox.warning(self, "Export impossible", str(exc))

    def _import(self, path=None):
        if not path:
            path, _ = QtWidgets.QFileDialog.getOpenFileName(self, tr("Importer un profil"), "",
                                                            tr("Profil (*.qsprofile *.xpprofile *.json)"))
        if not path:
            return
        try:
            ident, report = self.ctl.profiles.import_bundle(path)
        except Exception as exc:
            QtWidgets.QMessageBox.warning(self, "Import impossible", str(exc))
            return
        self.refresh()
        self.info.setText("\n".join(report))
        if W.confirm(self, tr("Profil importé"), tr("Activer le profil importé maintenant ?")):
            self.ctl.switch_profile(ident)
            self.studio.refresh_all()

    def _backup(self):
        self.ctl.save_now()
        dst = self.ctl.profiles.backup(self.ctl.profiles.active_id())
        self.info.setText(tr("Sauvegarde : ") + dst)

    def _restore(self):
        ident = self.ctl.profiles.active_id()
        files = self.ctl.profiles.backups_of(ident)
        if not files:
            QtWidgets.QMessageBox.information(self, tr("Sauvegardes"), tr("Aucune sauvegarde pour ce profil."))
            return
        f, ok = QtWidgets.QInputDialog.getItem(self, tr("Restaurer"), tr("Sauvegarde à restaurer"), files, 0, False)
        if ok and f:
            self.ctl.save_now()
            self.ctl.profiles.restore_backup(ident, f)
            self.ctl.switch_profile(ident)
            self.studio.refresh_all()
            self.info.setText(tr("Profil restauré depuis ") + f)

    def _pick_team(self):
        d = QtWidgets.QFileDialog.getExistingDirectory(self, tr("Dossier partagé de l'équipe"))
        if d:
            self.ctl.update(lambda doc: doc["options"].__setitem__("team_folder", d), ("options",))
            self.refresh()

    def _publish(self):
        folder = self.ctl.doc["options"].get("team_folder")
        if not folder:
            return self._pick_team()
        self.ctl.save_now()
        ident = self.ctl.profiles.active_id()
        name = C.slugify(self.ctl.doc["profile"]["name"], ident)
        path = os.path.join(folder, "%s_%s.qsprofile" % (name, C.stamp()))
        self.ctl.profiles.export_bundle(ident, path)
        self.refresh()
        self.info.setText(tr("Publié : ") + path)

    def _import_team(self):
        it = self.team_list.currentItem()
        if it:
            self._import(it.data(UR))


# ============================================================ Journal
class JournalPage(W.Page):
    section = None

    def __init__(self, studio):
        super().__init__(studio, tr("Journal et diagnostic"),
                         tr("Messages techniques du plugin, état de l'application des réglages et retour "
                         "complet à QGIS d'origine."))
        self.text = QtWidgets.QPlainTextEdit()
        self.text.setReadOnly(True)
        self.text.setMinimumHeight(320)
        f = QtGui.QFontDatabase.systemFont(QtGui.QFontDatabase.SystemFont.FixedFont)
        self.text.setFont(f)
        self.body.addWidget(self.text, 1)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(W.button(tr("Actualiser"), self.refresh))
        row.addWidget(W.button(tr("Ouvrir le dossier des données"), lambda: QtGui.QDesktopServices.openUrl(
            QtCore.QUrl.fromLocalFile(self.ctl.storage.root))))
        row.addWidget(W.button(tr("Réappliquer toute la configuration"), self._reapply))
        row.addStretch(1)
        row.addWidget(W.button(tr("Tout réinitialiser…"), self._reset_all))
        self.body.addLayout(row)

    def refresh(self):
        path = self.ctl.storage.path("qstyle_pro.log")
        lines = []
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as fh:
                lines = fh.readlines()[-300:]
        except OSError:
            pass
        head = [tr("Profil : %s") % self.ctl.doc["profile"]["name"],
                tr("Mode sans échec : %s") % ("oui" if self.ctl.safe_mode else "non"),
                tr("Commandes indexées : %d") % len(self.ctl.registry.commands),
                tr("Dernière application : %s") % ("; ".join(self.ctl.last_report) or tr("sans erreur")),
                "-" * 60]
        self.text.setPlainText("\n".join(head) + "\n" + "".join(lines))
        self.text.moveCursor(QtGui.QTextCursor.MoveOperation.End)

    def _reapply(self):
        self.ctl.registry.refresh()
        self.ctl.apply_all()
        self.refresh()

    def _reset_all(self):
        if not W.confirm(self, tr("Tout réinitialiser"),
                         tr("Remettre le profil actif aux valeurs par défaut ? Une sauvegarde est faite avant. "
                         "Les autres profils, thèmes et espaces personnels sont conservés.")):
            return
        self.ctl.save_now()
        self.ctl.profiles.backup(self.ctl.profiles.active_id(), "avant_reinitialisation")
        keep = dict(self.ctl.doc["profile"])

        def mut(d):
            d.clear()
            d.update(C.deep_merge(C.DEFAULT_PROFILE, {"profile": keep}))
        self.ctl.update(mut, tuple(C.DEFAULT_PROFILE.keys()))
        self.ctl.restore_all()
        self.ctl.apply_all()
        self.studio.refresh_all()
