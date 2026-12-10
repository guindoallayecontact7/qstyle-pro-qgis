# QStyle Pro : conception

Document de conception de la version 0.1.0 (13/11/2026).

## 1. Point de départ : GIS in Style 0.5.0

Analyse faite sur l'archive `gis_in_style-0.5.0.zip` (2 475 lignes de Python, auteur Daniel Ibarra-Marinas, GPL v2).

Fonctionnement : une « livrée » est un dictionnaire d'une vingtaine de couleurs. Le moteur en tire une feuille QSS et une `QPalette`, insère la feuille dans celle de l'application entre deux commentaires repères, teinte éventuellement les icônes, place un badge (symbole et nom) dans le coin de la barre de menus, préfixe le titre de la fenêtre et redessine l'icône de l'application. Tout est défait au déchargement. Polices Barlow embarquées, chargées depuis la mémoire pour ne pas verrouiller les fichiers sous Windows. Extras : curseur personnalisé, introduction animée, chronomètre de session, animaux qui suivent la souris.

Ce qui est repris : l'insertion de la feuille de style entre repères (on retire la nôtre sans toucher aux autres), la sauvegarde de la palette d'origine et sa restauration seulement si personne ne l'a changée entre-temps, le garde de titre, les petites flèches SVG à la couleur du thème.

Limites constatées :

- 24 livrées figées dans le code, aucun éditeur, aucun import ni export ;
- rien sur les barres d'outils, panneaux, menus, raccourcis ou dispositions ;
- pas de profils, pas d'annulation, pas de sauvegarde ;
- un seul réglage de typographie (la police de la livrée), pas de densité ni de taille d'icônes ;
- réglages éparpillés dans `QgsSettings` sans numéro de version.

## 2. Architecture

```
plugin.py            cycle de vie QGIS (initGui, unload), menu, barre, fenêtres
core/compat.py       Qt5 / Qt6 : QAction, exec(), séquences de touches
core/config.py       schéma du profil (v2), migrations, normalisation, écriture atomique, Storage
core/library.py      ThemeLibrary, WorkspaceLibrary, ProfileManager (export/import, sauvegardes)
core/controller.py   profil en mémoire, application section par section, annuler/rétablir,
                     sauvegarde automatique différée, mode sans échec, avant/après
core/usage.py        historique local du centre de commandes
core/log.py          journal tournant (512 Ko × 4) + panneau Journal des messages de QGIS
engine/themes.py     jetons, thèmes intégrés, contraste, génération QSS (sans Qt)
engine/workspaces.py espaces prédéfinis (sans Qt)
engine/theme_engine.py   applique QSS, palette, police, taille d'icônes ; restaure
engine/layout_engine.py  panneaux, barres, menus, barre d'état, menu personnel ; restaure
engine/toolbar_engine.py barres personnelles, groupes, actions miroirs
engine/shortcut_engine.py raccourcis posés sur les actions, conflits ; restaure
engine/branding.py       titre, badge, barre d'état, icône de fenêtre, bibliothèque d'icônes
engine/actions.py        registre des commandes (menus, barres, extensions, traitements)
ui/studio.py         centre de configuration (navigation latérale + 12 pages)
ui/pages_*.py        pages Apparence, Organisation, Système
ui/palette.py        centre de commandes
ui/dashboard.py      tableau de bord de démarrage
```

Les modules `config`, `library`, `usage`, `themes` et `workspaces` n'importent pas Qt : ils se testent avec un Python ordinaire.

Ordre d'application : le thème est posé dès `initGui` pour éviter un éclair à l'ouverture. La disposition, les barres et les raccourcis attendent `initializationCompleted`, parce que QGIS restaure sa propre disposition après le chargement des extensions. Chaque section est appliquée dans son propre `try` : une erreur dans l'une est écrite au journal, la section revient à l'état d'origine et les autres continuent.

Actions miroirs : une commande à laquelle on donne une icône ou un libellé personnel passe par une `QAction` du plugin qui déclenche l'action QGIS et recopie son état (activée, cochée). L'action d'origine n'est jamais modifiée.

Identifiants de commandes : `objectName` de l'action quand QGIS en donne un (`mActionOpenTable`), sinon `menu:<chemin des libellés>`, et `processing:<id>` pour les algorithmes. Une commande introuvable (extension désactivée) est signalée et ignorée, jamais une erreur.

## 3. Fichiers

Dossier `<profil QGIS>/qstyle_pro/` :

| Fichier | Contenu |
|---|---|
| `state.json` | profil actif, drapeau du mode sans échec |
| `profiles/<id>.json` | un profil complet, schéma 2 |
| `themes/<id>.json` | thèmes personnels |
| `workspaces/<id>.json` | espaces personnels, ou surcharge d'un espace intégré du même nom |
| `icons/` | icônes importées |
| `backups/` | copies horodatées (avant suppression, migration, restauration ; 15 copies automatiques gardées par profil) |
| `usage.json` | commandes récentes et fréquentes |
| `qstyle_pro.log` | journal technique |

Formats d'échange : `.qstheme` (`format: qstyle_pro.theme`), `.qsworkspace` et `.qsprofile`. Un `.qsprofile` embarque les thèmes et espaces personnels utilisés ainsi que les icônes (base64, 2 Mo maximum chacune) ; à l'import, les chemins d'icônes sont réécrits vers le poste qui importe. Les noms de fichiers d'icônes sont réduits à leur nom de base et filtrés par extension, ce qui bloque l'écriture hors du dossier `icons/`.

Migrations : `MIGRATIONS[v]` transforme un document du schéma v au schéma v+1. Un profil migré est sauvegardé avant réécriture. Un profil d'un schéma plus récent que le plugin est refusé avec un message clair. Un profil illisible est copié dans `backups/` et remplacé par les valeurs par défaut.

## 4. Vérifications faites

- 22 tests unitaires (migrations, sections corrompues, contraste de tous les thèmes ≥ 7:1 pour le texte et ≥ 4,5:1 pour la sélection, QSS complète pour chaque densité, noms de panneaux et de barres des espaces vérifiés contre l'inventaire réel de QGIS 3.44, profils, export/import entre deux « postes », icônes dangereuses rejetées, sauvegarde/restauration).
- 63 contrôles dans QGIS 3.44.12 LTR sur profil isolé, dont le déchargement (feuille de style, raccourci, menus et barres revenus) et le rechargement à chaud.

Défauts trouvés et corrigés pendant ces essais : les algorithmes de traitement disparaissaient de la recherche quand une barre contenait une commande introuvable ; le panneau « Validation de la géométrie », qui n'appartient à aucune zone tant que QGIS ne l'a pas montré, se posait sur la carte quand un espace l'affichait (il est maintenant rattaché à droite).

Non vérifié : QGIS 4 (pas installé sur ce poste), Windows 10, écrans à haute densité, extensions tierces nombreuses.

## 5. Compatibilité QGIS 4 (Qt6)

Le code suit les règles qui font tourner une extension sous Qt5 et Qt6 :

- énumérations écrites avec leur portée (`Qt.AlignmentFlag.AlignLeft`, `QPalette.ColorRole.Window`…) ;
- `QAction`, `QActionGroup`, `QShortcut` importés via `core/compat.py` (QtWidgets en Qt5, QtGui en Qt6) ;
- `exec()` partout, jamais `exec_()` ;
- `event.position()` utilisé quand il existe, `event.pos()` sinon ;
- pas de `QRegExp`, `QDesktopWidget` ni `QFontMetrics.width` ;
- `metadata.txt` déclare `supportsQt6=True` et `qgisMaximumVersion=4.99`.

Reste à faire avant d'annoncer QGIS 4 : lancer `tools/run_it.py` avec l'exécutable de QGIS 4 et vérifier les noms internes des panneaux et barres (`tools/dump_ui.py`), qui peuvent changer d'une version majeure à l'autre. Un nom absent est ignoré sans erreur, mais l'espace concerné serait incomplet.

## 6. Écarts avec le cahier des charges et suite proposée

Le texte du cahier des charges reçu s'arrête au milieu de la section 7 (« Aucune collecte de… ») ; les sections suivantes n'ont pas été lues. La version 0.1.0 suppose qu'elles demandent l'absence de collecte de données, ce qui est respecté.

Points faits partiellement ou pas encore faits :

- teinte des icônes de QGIS selon le thème (présente dans GIS in Style) : non reprise ; les icônes personnalisées passent par la bibliothèque ;
- personnalisation des dialogues de QGIS autres que par la feuille de style : non ;
- réorganisation des entrées à l'intérieur des menus d'origine : non, le concepteur masque des menus entiers et ajoute un menu personnel ;
- aperçu « en direct » : l'aperçu se fait dans QGIS lui-même (application immédiate, annuler, avant/après) et dans une maquette pour l'éditeur de thème et la typographie ;
- traduction anglaise de l'interface : à faire avant une diffusion sur le dépôt officiel (`i18n/`, `QCoreApplication.translate`) ;
- dépôt Git, page d'accueil et suivi des tickets à renseigner dans `metadata.txt` avant publication.
