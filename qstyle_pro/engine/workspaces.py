# -*- coding: utf-8 -*-
"""Espaces de travail prédéfinis (module sans Qt).

Un espace de travail décrit l'état voulu de l'interface :
  - panels_show / panels_hide : objectName des panneaux (QDockWidget)
  - toolbars_show / toolbars_hide : objectName des barres d'outils
  - hide_others : masquer les barres QGIS d'origine non listées dans toolbars_show
  - theme : thème imposé (facultatif)
  - custom_toolbars : barres personnalisées propres à l'espace
  - shortcuts : raccourcis propres à l'espace (s'ajoutent à ceux du profil)
  - favorites : commandes mises en avant au démarrage
  - window_state : disposition exacte capturée (base64 de QMainWindow.saveState)

Les noms internes viennent de l'inventaire de QGIS 3.44 (tools/ui_inventory_qgis344.json).
Un nom absent dans la version de QGIS en cours est simplement ignoré.
"""
import copy
from ..core.i18n import tr

# Barres d'outils natives de QGIS (objectName)
NATIVE_TOOLBARS = [
    "mFileToolBar", "mDataSourceManagerToolBar", "mLayerToolBar", "mMapNavToolBar",
    "mSelectionToolBar", "mAttributesToolBar", "mDigitizeToolBar", "mAdvancedDigitizeToolBar",
    "mShapeDigitizeToolBar", "mSnappingToolBar", "mLabelToolBar", "mPluginToolBar",
    "mHelpToolBar", "mRasterToolBar", "mVectorToolBar", "mDatabaseToolBar", "mWebToolBar",
    "mMeshToolBar", "mAnnotationsToolBar", "mGpsToolBar",
]

BASE = ["mFileToolBar", "mDataSourceManagerToolBar", "mMapNavToolBar", "mAttributesToolBar",
        "mSelectionToolBar"]


def W(name, description, icon, theme="", panels_show=(), panels_hide=(), toolbars=(),
      favorites=(), hide_others=True):
    return {
        "name": name, "description": description, "icon": icon, "builtin": True,
        "theme": theme, "panels_show": list(panels_show), "panels_hide": list(panels_hide),
        "toolbars_show": list(BASE) + [t for t in toolbars if t not in BASE],
        "toolbars_hide": [], "hide_others": hide_others,
        "custom_toolbars": [], "shortcuts": {}, "favorites": list(favorites),
        "window_state": "",
    }


ALL_TOOL_PANELS = ["AdvancedDigitizingTools", "StatisticalSummaryDockWidget", "BookmarksDockWidget",
                   "VertexEditor", "LayerOrder", "Overview", "QgsGeometryValidationDockBase",
                   "LayerStyling", "DevTools", "Browser2", "GPSInformation", "MessageLog",
                   "theTileScaleDock", "Temporal Controller", "undo/redo dock",
                   "ProcessingToolbox", "ResultsViewer"]


def _hide_except(keep):
    return [p for p in ALL_TOOL_PANELS if p not in keep]


BUILTIN_WORKSPACES = {
    "cartographie": W(
        tr("Cartographie et production"), tr("Mise en page, étiquettes, styles et signets."), "map",
        panels_show=["Layers", "Browser", "LayerStyling", "BookmarksDockWidget"],
        panels_hide=_hide_except(["LayerStyling", "BookmarksDockWidget"]),
        toolbars=["mLabelToolBar", "mAnnotationsToolBar", "mLayerToolBar"],
        favorites=["mActionNewPrintLayout", "mActionShowLayoutManager", "mActionStyleManager"]),
    "teledetection": W(
        tr("Télédétection et images"), tr("Rasters, histogrammes, traitements et calculatrice raster."),
        "satellite", theme="midnight_blue",
        panels_show=["Layers", "Browser", "LayerStyling", "ProcessingToolbox", "Overview"],
        panels_hide=_hide_except(["LayerStyling", "ProcessingToolbox", "Overview"]),
        toolbars=["mRasterToolBar", "mLayerToolBar"],
        favorites=["mActionShowRasterCalculator", "mActionAddRasterLayer"]),
    "analyse": W(
        tr("Analyse spatiale"), tr("Boîte à outils de traitements, statistiques et sélection."), "chart",
        panels_show=["Layers", "Browser", "ProcessingToolbox", "StatisticalSummaryDockWidget",
                     "ResultsViewer"],
        panels_hide=_hide_except(["ProcessingToolbox", "StatisticalSummaryDockWidget", "ResultsViewer"]),
        toolbars=["mVectorToolBar", "mRasterToolBar"],
        favorites=["mActionShowStatisticalSummary", "mActionOpenFieldCalc"]),
    "geomarketing": W(
        tr("Géomarketing"), tr("Tables attributaires, sélection, statistiques et étiquettes."), "target",
        panels_show=["Layers", "Browser", "StatisticalSummaryDockWidget", "LayerStyling"],
        panels_hide=_hide_except(["StatisticalSummaryDockWidget", "LayerStyling"]),
        toolbars=["mLabelToolBar", "mVectorToolBar"],
        favorites=["mActionOpenTable", "mActionSelectByExpression", "mActionOpenFieldCalc"]),
    "cadastre": W(
        tr("Cadastre et urbanisme"), tr("Numérisation précise, accrochage, sommets et validation."),
        "parcel",
        panels_show=["Layers", "Browser", "AdvancedDigitizingTools", "VertexEditor",
                     "QgsGeometryValidationDockBase", "undo/redo dock"],
        panels_hide=_hide_except(["AdvancedDigitizingTools", "VertexEditor",
                                  "QgsGeometryValidationDockBase", "undo/redo dock"]),
        toolbars=["mDigitizeToolBar", "mAdvancedDigitizeToolBar", "mShapeDigitizeToolBar",
                  "mSnappingToolBar"],
        favorites=["mActionToggleEditing", "mActionAddFeature", "mActionVertexTool"]),
    "hydrologie": W(
        tr("Hydrologie et environnement"), tr("Traitements raster, MNT, maillages et contrôle temporel."),
        "water", theme="forest",
        panels_show=["Layers", "Browser", "ProcessingToolbox", "LayerStyling", "Temporal Controller"],
        panels_hide=_hide_except(["ProcessingToolbox", "LayerStyling", "Temporal Controller"]),
        toolbars=["mRasterToolBar", "mMeshToolBar"],
        favorites=["mActionShowRasterCalculator", "mActionAddMeshLayer"]),
    "donnees": W(
        tr("Géomatique et gestion des données"), tr("Sources de données, bases, explorateur double."),
        "database",
        panels_show=["Layers", "Browser", "Browser2", "LayerOrder", "MessageLog"],
        panels_hide=_hide_except(["Browser2", "LayerOrder", "MessageLog"]),
        toolbars=["mLayerToolBar", "mDatabaseToolBar", "mVectorToolBar"],
        favorites=["mActionDataSourceManager", "mActionNewGeoPackageLayer"]),
    "developpement": W(
        tr("Développement SIG et Python"), tr("Console Python, journal, outils de débogage."), "code",
        theme="pro_dark",
        panels_show=["Layers", "Browser", "MessageLog", "DevTools", "ProcessingToolbox"],
        panels_hide=_hide_except(["MessageLog", "DevTools", "ProcessingToolbox"]),
        toolbars=["mPluginToolBar", "mHelpToolBar"],
        favorites=["mActionShowPythonDialog", "mActionShowPluginManager"]),
    "collecte": W(
        tr("Collecte et contrôle des données"), tr("Numérisation, GPS, validation et attributs."),
        "check",
        panels_show=["Layers", "Browser", "GPSInformation", "QgsGeometryValidationDockBase",
                     "VertexEditor"],
        panels_hide=_hide_except(["GPSInformation", "QgsGeometryValidationDockBase", "VertexEditor"]),
        toolbars=["mDigitizeToolBar", "mSnappingToolBar", "mGpsToolBar"],
        favorites=["mActionToggleEditing", "mActionOpenTable", "mActionIdentify"]),
}

BUILTIN_WS_ORDER = ["cartographie", "teledetection", "analyse", "geomarketing", "cadastre",
                    "hydrologie", "donnees", "developpement", "collecte"]


def new_workspace(name, base=None):
    ws = copy.deepcopy(base) if base else W(name, "", "star")
    ws["name"] = name
    ws["builtin"] = False
    return ws


def validate_workspace(ws):
    if not isinstance(ws, dict) or not str(ws.get("name") or "").strip():
        raise ValueError(tr("Espace de travail invalide (nom manquant)."))
    tpl = W("x", "", "star")
    out = {}
    for k, default in tpl.items():
        v = ws.get(k, default)
        if isinstance(default, list) and not isinstance(v, list):
            v = list(default)
        if isinstance(default, dict) and not isinstance(v, dict):
            v = dict(default)
        out[k] = v
    out["builtin"] = False
    return out
