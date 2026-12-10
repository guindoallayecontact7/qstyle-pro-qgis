# -*- coding: utf-8 -*-
"""Essai d'intégration dans un vrai QGIS (lancé par tools/run_it.py avec --code).

Écrit tests/out/it_result.json et des captures PNG. Ne touche à aucun projet.
"""
import json
import os
import sys
import traceback

from qgis.PyQt.QtCore import QTimer
from qgis.PyQt.QtWidgets import QApplication, QToolBar
from qgis.utils import iface, plugins
import qgis.utils

OUT = os.environ.get("XP_OUT") or os.path.join(os.path.expanduser("~"), "xp_it_out")
os.makedirs(OUT, exist_ok=True)
R = {"checks": [], "errors": [], "exceptions": []}
_old_hook = sys.excepthook


def hook(t, v, tb):
    R["exceptions"].append("".join(traceback.format_exception(t, v, tb)))


sys.excepthook = hook


def check(name, cond, detail=""):
    R["checks"].append({"name": name, "ok": bool(cond), "detail": str(detail)[:500]})


def shot(widget, name):
    try:
        QApplication.processEvents()
        widget.grab().save(os.path.join(OUT, name + ".png"))
    except Exception as exc:
        R["errors"].append("capture %s : %s" % (name, exc))


def pump(n=5):
    from qgis.PyQt.QtCore import QEvent
    for _ in range(n):
        QApplication.processEvents()
        QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def wait(ms):
    import time
    end = time.monotonic() + ms / 1000.0
    while time.monotonic() < end:
        pump(1)
        time.sleep(0.02)


def run():
    app = QApplication.instance()
    win = iface.mainWindow()
    try:
        p = plugins.get("qstyle_pro")
        check("plugin chargé", p is not None)
        ctl = p.ctl
        wait(2500)      # indexation différée des traitements
        check("profil appliqué au démarrage", ctl.applied, ctl.last_report)
        check("réglages experience_pro repris", ctl.doc["profile"]["name"] == "Profil repris",
              ctl.doc["profile"]["name"])
        check("feuille de style posée", "qstyle_pro begin" in app.styleSheet())
        n_cmd = len(ctl.registry.commands)
        check("registre de commandes", n_cmd > 300, n_cmd)
        shot(win, "01_demarrage_pro_light")
        from qstyle_pro.core import i18n
        R["lang"] = i18n.LANG

        # assistant de premier lancement
        check("assistant affiché au 1er lancement", p.welcome is not None and p.welcome.isVisible())
        if p.welcome is not None:
            shot(p.welcome, "00_assistant_bienvenue")
            before = ctl.doc["theme"]["active"]
            btn = [b for b in p.welcome.look.buttons() if b.property("xp_theme") == "pro_dark"][0]
            btn.click()
            pump()
            check("assistant : aperçu sombre en direct", ctl.effective_theme_id() == "pro_dark")
            shot(p.welcome, "00b_assistant_sombre")
            p.welcome.reject()
            pump()
            check("assistant : Annuler remet le thème", ctl.doc["theme"]["active"] == before,
                  ctl.doc["theme"]["active"])
            check("assistant : pas marqué comme vu après Annuler", not ctl.doc["startup"]["welcome_done"])
            p.show_welcome()
            pump()
            p.welcome._finish()
            pump()
            check("assistant : marqué comme vu", ctl.doc["startup"]["welcome_done"])

        # bouton Thème, bascule clair/sombre, mode automatique
        from qgis.PyQt.QtWidgets import QToolButton
        tbtn = win.findChild(QToolButton, "xp_theme_button")
        check("bouton Thème présent", tbtn is not None and tbtn.isVisible())
        ctl.set_theme("pro_light")
        p.toggle_dark()
        pump()
        check("bascule : sombre", ctl.effective_is_dark(), ctl.effective_theme_id())
        p.toggle_dark()
        pump()
        check("bascule : retour clair", ctl.effective_theme_id() == "pro_light", ctl.effective_theme_id())
        p._fill_theme_menu()
        check("menu Thème rempli", len(p.theme_menu.actions()) >= 10, len(p.theme_menu.actions()))
        real = ctl.system_dark
        ctl.system_dark = lambda: True
        ctl.set_theme("auto")
        pump()
        check("auto : sombre si système sombre", ctl.effective_theme_id() == "pro_dark")
        dark_qss = app.styleSheet()
        ctl.system_dark = lambda: False
        p._system_theme_tick()
        pump()
        check("auto : suit le passage au clair", ctl.effective_theme_id() == "pro_light"
              and app.styleSheet() != dark_qss)
        ctl.system_dark = real
        ctl.set_theme("pro_light")

        # codes de partage
        code = ctl.themes.share_code("graphite")
        tid, _w = ctl.themes.import_code(code)
        ctl.set_theme(tid)
        pump()
        check("code de partage : thème importé et appliqué", ctl.effective_theme_id() == tid
              and "qstyle_pro begin" in app.styleSheet())
        ctl.themes.delete(tid)
        ctl.set_theme("pro_light")

        # thèmes
        for tid in ctl.themes.ids():
            rep = ctl.set_theme(tid)
            pump()
            check("thème %s" % tid, not [r for r in rep if "Échec" in r], rep)
        ctl.set_theme("midnight_blue")
        pump(10)
        shot(win, "02_theme_bleu_nuit")
        ctl.set_theme("qgis_native")
        pump()
        check("thème natif : pas de couleurs", "QMenuBar" not in app.styleSheet())

        # espaces
        missing_all = {}
        for wid in ctl.workspaces.ids():
            ctl.set_workspace(wid)
            pump(5)
            ws = ctl.workspaces.get(wid)
            vis = {d.objectName() for d in ctl.layout.docks() if d.isVisible()}
            shown = [n for n in ws["panels_show"] if n in {d.objectName() for d in ctl.layout.docks()}]
            check("espace %s : panneaux affichés" % wid, all(n in vis for n in shown), sorted(set(shown) - vis))
            tbvis = {t.objectName() for t in ctl.layout.toolbars() if t.isVisible()}
            check("espace %s : barre Navigation visible" % wid, "mMapNavToolBar" in tbvis)
            from qgis.PyQt.QtCore import Qt as _Qt
            loose = [d.objectName() for d in ctl.layout.docks() if d.isVisible() and not d.isFloating()
                     and win.dockWidgetArea(d) == _Qt.DockWidgetArea.NoDockWidgetArea]
            check("espace %s : aucun panneau hors zone" % wid, not loose, loose)
            missing_all[wid] = [n for n in ws["panels_show"] if n not in {d.objectName() for d in ctl.layout.docks()}]
        R["missing_panels"] = missing_all
        ctl.set_workspace("cadastre")
        wait(1200)
        R["cadastre_docks"] = [(d.objectName(), int(win.dockWidgetArea(d)), d.isFloating(),
                                d.geometry().getRect()) for d in ctl.layout.docks() if d.isVisible()]
        shot(win, "03_espace_cadastre")
        ctl.set_workspace("")

        # barre personnalisée
        icon = os.path.join(os.path.dirname(sys.modules["qstyle_pro"].__file__),
                            "resources", "icons", "ws_star.svg")
        defs = [{"id": "essai", "name": "Essai", "visible": True, "area": "top", "style": "icon_text", "icon_size": 0,
                 "items": ["mActionOpenTable", "|",
                           {"group": "Sélection", "icon": icon, "items": ["mActionSelectFeatures", "mActionDeselectAll"]},
                           {"action": "mActionIdentify", "icon": icon, "label": "Infos"}, "inexistant_xyz"]}]
        rep = ctl.update(lambda d: d["toolbars"].__setitem__("custom", defs), ("toolbars",))
        pump(5)
        tb = win.findChild(QToolBar, "xp_tb_essai")
        check("barre perso créée", tb is not None and tb.isVisible())
        check("barre perso : 4 éléments + séparateur", tb is not None and len(tb.actions()) == 4,
              tb and [a.text() for a in tb.actions()])
        check("commande introuvable signalée", any("inexistant_xyz" in r for r in rep), rep)
        mirror = [a for a in tb.actions() if a.objectName().startswith("xp_mirror")] if tb else []
        check("action miroir avec libellé", mirror and mirror[0].text() == "Infos")
        orig_identify = ctl.registry.action("mActionIdentify")
        check("action QGIS d'origine intacte", orig_identify is not None and orig_identify.text() != "Infos")
        shot(win, "04_barre_perso")

        # raccourci
        act = ctl.registry.action("mActionOpenTable")
        before = act.shortcut().toString()
        ctl.update(lambda d: d["shortcuts"].__setitem__("mActionOpenTable", "Ctrl+Alt+Shift+T"), ("shortcuts",))
        check("raccourci posé", act.shortcut().toString() == "Ctrl+Alt+Shift+T", act.shortcut().toString())

        # concepteur : menu masqué, menu perso
        ctl.update(lambda d: d["interface"].update(
            hidden_menus=["mMeshMenu"], custom_menu={"enabled": True, "title": "Mes outils",
                                                     "items": ["mActionOpenTable", "|", "mActionIdentify"]}),
                   ("interface",))
        pump()
        mesh = [a for a in win.menuBar().actions() if a.menu() and a.menu().objectName() == "mMeshMenu"]
        check("menu Maillage masqué", mesh and not mesh[0].isVisible())
        check("menu personnel présent", any(a.text() == "Mes outils" for a in win.menuBar().actions()))

        # typographie
        ctl.update(lambda d: d["typography"].update(density="confortable", icon_size=32, radius=8, contrast=1),
                   ("typography",))
        pump()
        check("taille d'icônes 32", win.iconSize().width() == 32, win.iconSize())

        # annuler / rétablir
        ctl.undo()
        check("annuler : icônes revenues", win.iconSize().width() != 32, win.iconSize())
        ctl.redo()
        check("rétablir : icônes 32", win.iconSize().width() == 32)

        # avant / après
        ctl.set_theme("pro_dark")
        ctl.compare(True)
        pump()
        check("avant/après : origine affichée", "qstyle_pro begin" not in app.styleSheet()
              and win.findChild(QToolBar, "xp_tb_essai") is None)
        ctl.compare(False)
        pump()
        check("avant/après : retour", "qstyle_pro begin" in app.styleSheet()
              and win.findChild(QToolBar, "xp_tb_essai") is not None)

        # centre de configuration : toutes les pages
        p.open_studio()
        pump(10)
        st = p.studio
        from qstyle_pro.ui import widgets as W
        broken = [k for k, pg in st.pages.items() if type(pg) is W.Page]
        check("pages du centre de configuration", not broken, broken)
        for key in st.pages:
            st.goto(key)
            pump(5)
            if key in ("overview", "themes", "toolbars", "workspaces", "interface", "shortcuts", "profiles",
                       "typography"):
                shot(st, "10_studio_" + key)
        st.goto("themes")
        pump(3)
        check("page Thèmes : mode auto présent", hasattr(st.pages["themes"], "auto"))
        st.pages["themes"]._duplicate()
        pump(5)
        shot(st, "11_studio_editeur_theme")
        st.close()
        pump()

        # palette
        p.show_palette()
        pump(5)
        from qgis.core import QgsApplication
        qgis_fr = QgsApplication.locale().lower().startswith("fr")
        R["qgis_locale"] = QgsApplication.locale()
        p.palette.edit.setText("table attributaire" if qgis_fr else "attribute table")
        pump(5)
        n = p.palette.list.count()
        check("palette : résultats", n > 0, n)
        shot(p.palette, "12_palette")
        p.palette.edit.setText("tampon" if qgis_fr else "buffer")
        pump(5)
        check("palette : traitements indexés", any("processing:" in str(p.palette.list.item(i).data(256))
                                                   for i in range(p.palette.list.count())),
              [p.palette.list.item(i).text() for i in range(min(5, p.palette.list.count()))])
        p.palette.close()

        # tableau de bord
        p.show_dashboard()
        pump(5)
        shot(p.dashboard, "13_tableau_de_bord")
        p.dashboard.close()

        # profils
        ctl.save_now()
        pm = ctl.profiles
        exp = os.path.join(OUT, "profil_essai.qsprofile")
        pm.export_bundle(pm.active_id(), exp)
        ident, rep = pm.import_bundle(exp, name="Profil importé")
        ctl.switch_profile(ident)
        pump()
        check("profil importé actif", ctl.doc["profile"]["name"] == "Profil importé"
              and win.findChild(QToolBar, "xp_tb_essai") is not None)
        ctl.switch_profile("default")

        # déchargement : tout revient
        qgis.utils.unloadPlugin("qstyle_pro")
        pump(10)
        check("déchargé : feuille de style retirée", "qstyle_pro" not in app.styleSheet())
        check("déchargé : barre perso retirée", win.findChild(QToolBar, "xp_tb_essai") is None
              or not win.findChild(QToolBar, "xp_tb_essai").isVisible())
        check("déchargé : raccourci d'origine", act.shortcut().toString() == before, act.shortcut().toString())
        mesh = [a for a in win.menuBar().actions() if a.menu() and a.menu().objectName() == "mMeshMenu"]
        check("déchargé : menu Maillage revenu", mesh and mesh[0].isVisible())
        check("déchargé : menu perso retiré", not any(a.text() == "Mes outils" and a.isVisible()
                                                      for a in win.menuBar().actions()))
        shot(win, "20_apres_dechargement")
        # rechargement
        qgis.utils.loadPlugin("qstyle_pro")
        qgis.utils.startPlugin("qstyle_pro")
        wait(1500)
        p2 = plugins.get("qstyle_pro")
        check("rechargé et réappliqué", p2 is not None and p2.ctl.applied, p2 and p2.ctl.last_report)
    except Exception:
        R["errors"].append(traceback.format_exc())
    finally:
        with open(os.path.join(OUT, "it_result.json"), "w", encoding="utf-8") as fh:
            json.dump(R, fh, ensure_ascii=False, indent=1)
        sys.excepthook = _old_hook
        QTimer.singleShot(500, lambda: QApplication.instance().exit(0))


QTimer.singleShot(int(os.environ.get("XP_DELAY", "6000")), run)
