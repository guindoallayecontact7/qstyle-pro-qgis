# -*- coding: utf-8 -*-
"""Tests sans Qt : configuration, migrations, thèmes, espaces, profils.

Lancer : python -I tests/test_pure.py
"""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from qstyle_pro.core import config as C  # noqa: E402
from qstyle_pro.core.library import ProfileManager  # noqa: E402
from qstyle_pro.core.usage import Usage  # noqa: E402
from qstyle_pro.core import sharecode as SC  # noqa: E402
from qstyle_pro.core.i18n_en import EN  # noqa: E402
from qstyle_pro.engine import themes as TH  # noqa: E402
from qstyle_pro.engine import workspaces as WS  # noqa: E402


class ConfigTests(unittest.TestCase):
    def test_migration_v1(self):
        doc, steps = C.normalize({"schema": 1, "theme": {"name": "pro_dark"}, "typography": {"size": 16}})
        self.assertEqual(doc["schema"], C.SCHEMA_VERSION)
        self.assertEqual(doc["theme"]["active"], "pro_dark")
        self.assertEqual(doc["typography"]["size_pt"], 12)
        self.assertIn("1→2", steps)

    def test_future_schema_refused(self):
        with self.assertRaises(C.ConfigError):
            C.normalize({"schema": 99})

    def test_corrupt_sections_reset(self):
        doc, steps = C.normalize({"schema": 2, "theme": "oops", "toolbars": {"custom": "x"},
                                  "typography": {"size_pt": 400, "density": "zz"}})
        self.assertIsInstance(doc["theme"], dict)
        self.assertEqual(doc["toolbars"]["custom"], [])
        self.assertEqual(doc["typography"]["size_pt"], 24)
        self.assertEqual(doc["typography"]["density"], "standard")

    def test_defaults_added(self):
        doc, _ = C.normalize({"schema": 2})
        self.assertIn("custom_menu", doc["interface"])

    def test_slugify(self):
        self.assertEqual(C.slugify("Télédétection & Images"), "teledetection_images")


class ThemeTests(unittest.TestCase):
    def test_builtins_complete_and_readable(self):
        for ident, th in TH.BUILTIN_THEMES.items():
            if th.get("native"):
                continue
            tk = TH.resolve_theme(th)
            self.assertEqual(set(TH.TOKEN_KEYS) - set(tk), set(), ident)
            self.assertGreaterEqual(TH.contrast_ratio(tk["fg"], tk["bg"]), 7.0, ident)
            self.assertGreaterEqual(TH.contrast_ratio(tk["selfg"], tk["sel"]), 4.5, ident)

    def test_qss_has_no_placeholders(self):
        for ident in TH.BUILTIN_ORDER:
            tk = TH.resolve_theme(TH.BUILTIN_THEMES[ident])
            if tk is None:
                continue
            for dens in ("compact", "standard", "confortable"):
                qss = TH.build_qss(tk, {"density": dens, "family": "Segoe UI", "size_pt": 10, "radius": 6},
                                   {"down": "a.svg", "up": "b.svg"})
                self.assertNotIn("$", qss)
                self.assertIn('font-family: "Segoe UI"', qss)

    def test_complete_from_three_colors(self):
        tk = TH.complete_tokens({"bg": "#101010", "fg": "#F0F0F0", "accent": "#FF8800"}, True)
        self.assertTrue(all(TH.is_hex(tk[k]) for k in TH.TOKEN_KEYS))

    def test_validate_theme(self):
        clean, warn = TH.validate_theme({"name": "X", "tokens": {"bg": "#FFFFFF", "fg": "#EEEEEE",
                                                                 "zz": "#000000", "accent": "red"}})
        self.assertEqual(clean["tokens"], {"bg": "#FFFFFF", "fg": "#EEEEEE"})
        self.assertTrue(any("inconnu" in w for w in warn))
        self.assertTrue(any("Contraste" in w for w in warn))
        with self.assertRaises(ValueError):
            TH.validate_theme({"tokens": {}})

    def test_contrast_adjust(self):
        th = TH.BUILTIN_THEMES["pro_light"]
        lo = TH.resolve_theme(th, contrast=-2)
        hi = TH.resolve_theme(th, contrast=2)
        self.assertGreater(TH.contrast_ratio(hi["fg"], hi["bg"]), TH.contrast_ratio(lo["fg"], lo["bg"]))

    def test_overrides(self):
        tk = TH.resolve_theme(TH.BUILTIN_THEMES["pro_dark"], {"accent": "#123456", "bad": "#000000", "bg": "nope"})
        self.assertEqual(tk["accent"], "#123456")
        self.assertNotEqual(tk["bg"], "nope")


class WorkspaceTests(unittest.TestCase):
    def test_nine_builtins(self):
        self.assertEqual(len(WS.BUILTIN_WS_ORDER), 9)
        for ident in WS.BUILTIN_WS_ORDER:
            ws = WS.BUILTIN_WORKSPACES[ident]
            self.assertTrue(set(WS.BASE) <= set(ws["toolbars_show"]))
            self.assertFalse(set(ws["panels_show"]) & set(ws["panels_hide"]), ident)
            if ws["theme"]:
                self.assertIn(ws["theme"], TH.BUILTIN_THEMES)

    def test_inventory_names_exist(self):
        inv = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools", "ui_inventory_qgis344.json")
        if not os.path.exists(inv):
            self.skipTest("inventaire absent")
        with open(inv, encoding="utf-8") as fh:
            data = json.load(fh)
        docks = {d[0] for d in data["docks"]} | {"ProcessingToolbox", "ResultsViewer"}
        tbs = {t[0] for t in data["toolbars"]}
        for ws in WS.BUILTIN_WORKSPACES.values():
            for p in ws["panels_show"] + ws["panels_hide"]:
                self.assertIn(p, docks)
            for t in ws["toolbars_show"]:
                self.assertIn(t, tbs)


class ProfileTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.st = C.Storage(self.tmp.name)
        self.pm = ProfileManager(self.st)

    def tearDown(self):
        self.tmp.cleanup()

    def test_default_profile_created(self):
        self.assertEqual(self.pm.ids(), ["default"])
        self.assertEqual(self.pm.active_id(), "default")

    def test_duplicate_rename_delete(self):
        new = self.pm.duplicate("default", "Terrain")
        self.assertEqual(new, "terrain")
        self.pm.rename(new, "Terrain 2026")
        doc, _ = self.pm.load(new)
        self.assertEqual(doc["profile"]["name"], "Terrain 2026")
        with self.assertRaises(ValueError):
            self.pm.delete("default")          # profil actif
        self.assertTrue(self.pm.delete(new))
        self.assertTrue(any(f.startswith("profiles_terrain_supprime") for f in self.st.list_backups()))

    def test_corrupt_profile_kept_aside(self):
        with open(self.st.path("profiles", "default.json"), "w") as fh:
            fh.write("{not json")
        doc, msgs = self.pm.load("default")
        self.assertEqual(doc["theme"]["active"], "pro_light")
        self.assertTrue(any(f.startswith("profil_illisible") for f in self.st.list_backups()))

    def test_migration_backup(self):
        C.write_json_atomic(self.st.path("profiles", "old.json"), {"schema": 1, "theme": {"name": "graphite"}})
        doc, steps = self.pm.load("old")
        self.assertEqual(doc["theme"]["active"], "graphite")
        self.assertTrue(any(f.startswith("profil_avant_migration_old") for f in self.st.list_backups()))
        self.assertEqual(C.read_json(self.st.path("profiles", "old.json"))["schema"], C.SCHEMA_VERSION)

    def test_bundle_roundtrip_with_theme_workspace_icon(self):
        icon = os.path.join(self.tmp.name, "mon logo.svg")
        with open(icon, "w") as fh:
            fh.write('<svg xmlns="http://www.w3.org/2000/svg"/>')
        tid, _ = self.pm.themes.save({"name": "Maison", "dark": False,
                                      "tokens": {"bg": "#FFFFFF", "fg": "#111111", "accent": "#AA0000"}})
        ws = WS.new_workspace("Mon espace")
        ws["theme"] = tid
        ws["custom_toolbars"] = [{"id": "a", "name": "A", "items": [{"action": "x", "icon": icon}]}]
        self.pm.workspaces.save(ws)
        doc, _ = self.pm.load("default")
        doc["theme"]["active"] = tid
        doc["branding"]["logo_path"] = icon
        self.pm.save(doc)
        out = os.path.join(self.tmp.name, "p.qsprofile")
        bundle = self.pm.export_bundle("default", out)
        self.assertIn("mon logo.svg", bundle["icons"])
        self.assertIn(tid, bundle["themes"])
        other = tempfile.TemporaryDirectory()      # autre poste
        try:
            pm2 = ProfileManager(C.Storage(other.name))
            ident, report = pm2.import_bundle(out, name="Collègue")
            d2, _ = pm2.load(ident)
            self.assertEqual(d2["profile"]["name"], "Collègue")
            self.assertTrue(d2["branding"]["logo_path"].startswith(other.name))
            self.assertTrue(os.path.exists(d2["branding"]["logo_path"]))
            self.assertIsNotNone(pm2.themes.get(d2["theme"]["active"]))
            wid = [w for w in pm2.workspaces.ids() if w not in WS.BUILTIN_WORKSPACES][0]
            w2 = pm2.workspaces.get(wid)
            self.assertTrue(w2["custom_toolbars"][0]["items"][0]["icon"].startswith(other.name))
        finally:
            other.cleanup()

    def test_import_rejects_unsafe_icons(self):
        bundle = {"format": "qstyle_pro.profile", "profile": {"schema": 2},
                  "icons": {"../../evil.exe": "AAAA", "ok.png": "AAAA"}}
        p = os.path.join(self.tmp.name, "b.qsprofile")
        C.write_json_atomic(p, bundle)
        ident, report = self.pm.import_bundle(p)
        self.assertTrue(any("ignorée" in r for r in report))
        self.assertFalse(os.path.exists(os.path.join(self.tmp.name, "evil.exe")))
        self.assertTrue(os.path.exists(self.st.path("icons", "ok.png")))

    def test_import_legacy_experience_pro_files(self):
        """Fichiers exportés sous l'ancien nom « Experience Pro »."""
        p = os.path.join(self.tmp.name, "ancien.xpprofile")
        C.write_json_atomic(p, {"format": "qgis_experience_pro.profile", "profile": {
            "schema": 2, "profile": {"name": "Ancien"}, "theme": {"active": "forest"}},
            "themes": {}, "workspaces": {}, "icons": {}})
        ident, _ = self.pm.import_bundle(p)
        doc, _ = self.pm.load(ident)
        self.assertEqual(doc["theme"]["active"], "forest")
        t = os.path.join(self.tmp.name, "ancien.xptheme")
        C.write_json_atomic(t, {"format": "qgis_experience_pro.theme",
                                "theme": {"name": "Vieux", "tokens": {"bg": "#000000", "fg": "#FFFFFF"}}})
        tid, _ = self.pm.themes.import_file(t)
        self.assertEqual(self.pm.themes.get(tid)["name"], "Vieux")
        self.assertEqual(self.pm.shared_bundles(self.tmp.name)[0], p)

    def test_backup_restore(self):
        doc, _ = self.pm.load("default")
        doc["theme"]["active"] = "forest"
        self.pm.save(doc)
        self.pm.backup("default")
        doc["theme"]["active"] = "graphite"
        self.pm.save(doc)
        f = [x for x in self.pm.backups_of("default") if "_manuel_" in x][0]
        d2, _ = self.pm.restore_backup("default", f)
        self.assertEqual(d2["theme"]["active"], "forest")

    def test_builtin_workspace_override_and_reset(self):
        ws = self.pm.workspaces.get("cadastre")
        ws["description"] = "modifié"
        self.pm.workspaces.save(ws, ident="cadastre")
        self.assertTrue(self.pm.workspaces.get("cadastre").get("modified"))
        self.pm.workspaces.reset_builtin("cadastre")
        self.assertNotEqual(self.pm.workspaces.get("cadastre")["description"], "modifié")

    def test_usage(self):
        u = Usage(self.st, max_recent=3)
        for i in ("a", "b", "a", "c", "d"):
            u.record(i)
        self.assertEqual(u.recent, ["d", "c", "a"])
        self.assertEqual(u.frequent(1), ["a"])
        self.assertEqual(Usage(self.st).counts["a"], 2)


class ShareCodeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.st = C.Storage(self.tmp.name)
        self.pm = ProfileManager(self.st)

    def tearDown(self):
        self.tmp.cleanup()

    def test_theme_roundtrip(self):
        code = self.pm.themes.share_code("midnight_blue")
        self.assertTrue(code.startswith("QSTYLE-THEME:"))
        self.assertLess(len(code), 1200)
        ident, _w = self.pm.themes.import_code("Regarde ce thème : " + code + "  à plus")
        th = self.pm.themes.get(ident)
        self.assertFalse(th.get("builtin"))
        self.assertTrue(th["dark"])
        self.assertEqual(th["tokens"]["accent"], TH.BUILTIN_THEMES["midnight_blue"]["tokens"]["accent"])

    def test_workspace_roundtrip(self):
        code = self.pm.workspaces.share_code("hydrologie")
        ident = self.pm.workspaces.import_code(code)
        self.assertNotEqual(ident, "hydrologie")
        self.assertEqual(self.pm.workspaces.get(ident)["name"], WS.BUILTIN_WORKSPACES["hydrologie"]["name"])

    def test_native_theme_not_shared(self):
        with self.assertRaises(ValueError):
            self.pm.themes.share_code("qgis_native")

    def test_bad_codes(self):
        for bad in ("", "bonjour", "QSTYLE-THEME:!!!!", "QSTYLE-THEME:" + "A" * 50):
            with self.assertRaises(SC.ShareCodeError):
                SC.decode(bad)
        with self.assertRaises(SC.ShareCodeError):   # mauvais type
            SC.decode(self.pm.themes.share_code("forest"), "workspace")

    def test_zip_bomb_refused(self):
        import base64
        import zlib
        bomb = zlib.compress(b'{"a":"' + b"x" * (SC.MAX_JSON * 4) + b'"}', 9)
        code = "QSTYLE-THEME:" + base64.urlsafe_b64encode(bomb).decode().rstrip("=")
        with self.assertRaises(SC.ShareCodeError):
            SC.decode(code)

    def test_not_a_dict(self):
        code = SC.PREFIX["theme"] + SC.encode("theme", {"x": 1})[len(SC.PREFIX["theme"]):]
        self.assertEqual(SC.decode(code)[1], {"x": 1})


class AutoThemeTests(unittest.TestCase):
    def test_defaults_and_corruption(self):
        doc, _ = C.normalize({"schema": 2, "theme": {"active": 3, "auto_dark": None}})
        self.assertEqual(doc["theme"]["active"], "pro_light")
        self.assertEqual(doc["theme"]["auto_dark"], "pro_dark")
        self.assertFalse(doc["startup"]["welcome_done"])


class TranslationTests(unittest.TestCase):
    def test_placeholders_match(self):
        import re
        pat = re.compile(r"%[-+ #0]*\d*(?:\.\d+)?[sdrfx%]")
        for fr, en in EN.items():
            self.assertEqual(sorted(pat.findall(fr)), sorted(pat.findall(en)), fr)

    def test_english_mode(self):
        import subprocess
        code = ("import sys; sys.path.insert(0, %r); "
                "from qstyle_pro.engine import themes as TH, workspaces as WS; "
                "from qstyle_pro.core import config as C; "
                "print(TH.BUILTIN_THEMES['pro_dark']['name']); print(C.DEFAULT_PROFILE['profile']['name']); "
                "print(WS.BUILTIN_WORKSPACES['hydrologie']['name'])") % os.path.join(os.path.dirname(
                    os.path.abspath(__file__)), "..")
        env = dict(os.environ, QSTYLE_LANG="en")
        out = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True,
                             encoding="utf-8", check=True).stdout.split(chr(10))
        self.assertEqual(out[:3], ["Professional dark", "Main profile", "Hydrology and environment"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
