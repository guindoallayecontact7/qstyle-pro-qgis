# QStyle Pro

Extension QGIS de personnalisation de l'environnement de travail : thèmes, espaces de travail par métier, barres d'outils personnelles, raccourcis, centre de commandes, identité visuelle, typographie, tableau de bord de démarrage et profils partageables.

Version 1.0.0 (stable). Interface en anglais et en français : elle suit la langue de QGIS et se règle dans Démarrage › Langue. Vérifiée sur QGIS 3.44.15 LTR sous Windows 11.

Installation depuis QGIS : Extensions › Installer/Gérer les extensions, chercher « QStyle Pro ». Fiche officielle : https://plugins.qgis.org/plugins/qstyle_pro/

![Assistant de bienvenue](docs/img/welcome_en.png)

![Thèmes et mode automatique](docs/img/themes_en.png)

## Installation

1. Construire le paquet : `python tools/package.py` (crée `dist/qstyle_pro-1.0.0.zip`).
2. Dans QGIS : Extensions › Installer/Gérer les extensions › Installer depuis un ZIP, choisir ce fichier.
3. Au premier lancement, l'assistant de bienvenue pose trois questions sur un seul écran : apparence (clair, sombre, automatique, QGIS d'origine), métier (un des neuf espaces de travail ou la disposition actuelle) et taille des éléments. L'aperçu est immédiat et « Annuler » remet tout comme avant.
4. Le menu Extensions › QStyle Pro et une petite barre d'outils apparaissent. Le bouton Thème bascule entre clair et sombre d'un clic ; sa flèche ouvre la liste des thèmes, le mode automatique, « Coller un code de partage » et « Revenir à QGIS d'origine ». Le centre de commandes s'ouvre avec Ctrl+Maj+P.

Les réglages sont rangés dans le dossier du profil QGIS, sous `qstyle_pro/` (profils, thèmes et espaces personnels, icônes importées, sauvegardes, journal). Le dossier du plugin lui-même n'est jamais modifié, ce qui permet de mettre le plugin à jour sans perdre sa configuration.

## Ce que fait le plugin

| Module du cahier des charges | Où le trouver | État en 1.0.0 |
|---|---|---|
| 1. Gestionnaire de thèmes | Centre de configuration › Thèmes | 7 thèmes intégrés (clair professionnel, sombre professionnel, bleu nuit, gris graphite, contraste élevé, sable du Sahel, forêt) et « QGIS d'origine ». Éditeur de 22 couleurs avec aperçu, génération à partir de 3 couleurs, contrôle du contraste, ajustements rapides du thème actif (menus, bordures, séparateurs, barre d'état, titres de panneaux), import/export JSON. Mode automatique qui suit le mode clair/sombre de Windows, avec un thème clair et un thème sombre au choix. Code de partage d'une ligne. |
| 2. Concepteur d'interface | Concepteur d'interface | Afficher ou masquer menus, panneaux et barres ; schéma de la fenêtre ; verrouillage des barres ; barre d'état ; menu personnel dans la barre de menus. |
| 3. Espaces de travail | Espaces de travail, menu de la barre QStyle Pro | 9 espaces prédéfinis (cartographie, télédétection, analyse spatiale, géomarketing, cadastre, hydrologie, données, développement Python, collecte). Chacun a ses panneaux, barres, thème, raccourcis, barres personnelles et favoris. Création depuis la disposition actuelle (capture exacte), modification, duplication, retour à la définition d'usine, import/export, code de partage d'une ligne. |
| 4. Barres d'outils | Barres d'outils | Barres faites de commandes QGIS, d'extensions et de traitements ; glisser-déposer depuis la bibliothèque ; groupes (bouton avec menu) ; icône et libellé personnels ; position, style, taille ; barres propres au profil ou à un espace. |
| 5. Icônes et identité | Icônes et identité | Bibliothèque d'icônes (SVG, PNG, JPG, ICO…), logo, badge en haut à droite, préfixe du titre, texte de barre d'état, logo comme icône de fenêtre, palettes de couleurs et thème créé depuis une palette. |
| 6. Typographie et affichage | Typographie et affichage | Police, taille, espacement des lettres, densité (compacte, standard, confortable), taille des icônes, arrondis, contraste, avec aperçu. |
| 7. Centre de commandes | Ctrl+Maj+P | Recherche dans plus de 1 100 commandes (menus, barres, extensions, algorithmes de traitement), favoris (Ctrl+D), récentes, fréquentes, espaces et thèmes. Raccourci d'ouverture réglable. |
| 8. Profils | Profils | Création, duplication, renommage, suppression avec copie de sécurité, export `.qsprofile` (thèmes, espaces et icônes inclus), import, sauvegarde et restauration, dossier d'équipe partagé. |
| 9. Configuration et aperçu | En-tête du centre de configuration | Application immédiate, annuler/rétablir (50 niveaux), bouton « Avant / après », sauvegarde automatique, réinitialisation par section, journal, mode sans échec. |
| 10. Démarrage | Démarrage | Tableau de bord : logo et nom du profil, message, projets récents, espaces, outils favoris. |

## Codes de partage

Un thème ou un espace de travail tient dans une ligne de texte qui commence par `QSTYLE-THEME:` ou `QSTYLE-WS:`. « Copier le code de partage » (pages Thèmes et Espaces de travail) la met dans le presse-papiers ; on la colle dans un courriel, un forum ou une messagerie. La personne qui la reçoit choisit « Coller un code de partage » dans le bouton Thème : le thème ou l'espace est ajouté à sa bibliothèque et appliqué. Le code ne contient que des couleurs et des réglages (JSON compressé) ; il n'exécute rien et sa taille décompressée est limitée à 512 Ko.

## Garanties

Le plugin ne lit ni ne modifie les projets, couches, données ou styles cartographiques. Il ne fait aucune connexion réseau et ne collecte rien : l'historique du centre de commandes reste dans `usage.json` sur le poste.

Désactiver ou désinstaller le plugin remet l'interface d'origine : feuille de style, palette, police, taille des icônes, disposition, raccourcis, menus, titre et icône de fenêtre. Les raccourcis sont posés sur les actions et non dans le gestionnaire de raccourcis de QGIS, qui reste intact.

Une seule réserve : à la fermeture, QGIS enregistre lui-même la position des panneaux. Si vous quittez QGIS avec un espace de travail actif, la disposition de cet espace sera celle de QGIS au prochain démarrage, même plugin désactivé. Il suffit alors de réarranger les panneaux ou de réactiver le plugin.

Si QGIS se ferme brutalement pendant l'application de la configuration, le démarrage suivant passe en mode sans échec : rien n'est appliqué et un message l'indique.

## Développement

```
qstyle_pro/
  core/       configuration versionnée, bibliothèques, profils, contrôleur, journal
  engine/     moteurs : thèmes, disposition, barres, raccourcis, identité, registre des commandes
  ui/         centre de configuration, palette de commandes, tableau de bord
  resources/  icônes SVG (générées par tools/make_icons.py)
tests/
  test_pure.py   32 tests sans Qt (python -I tests/test_pure.py)
  it_qgis.py     essai dans un vrai QGIS (python -I tools/run_it.py)
tools/
  package.py, run_it.py, make_icons.py, dump_ui.py, ui_inventory_qgis344.json
  i18n_extract.py, i18n_wrap.py   textes à traduire, ajout des appels tr()
```

`tools/run_it.py` installe le plugin dans un profil QGIS isolé (`.test_profiles/`), lance QGIS, déroule 77 contrôles (assistant de bienvenue, bouton Thème, mode automatique, codes de partage, thèmes, espaces, barres, raccourcis, concepteur, annuler, avant/après, pages, palette, profils, déchargement et rechargement) et enregistre des captures dans `tests/out/`. Avec la variable `QSTYLE_LANG=fr` ou `QSTYLE_LANG=en`, l'essai force la langue du plugin et range les captures dans `tests/out_fr/` ou `tests/out_en/`. Le profil QGIS habituel n'est pas touché.

## Traduction

Les textes sont écrits en français dans le code et passent par `tr()` (`qstyle_pro/core/i18n.py`). La traduction anglaise est dans `qstyle_pro/core/i18n_en.py`, indexée par le texte français. Pour un nouveau texte : l'écrire en français, ajouter sa traduction dans `i18n_en.py`, puis lancer `python -I tools/i18n_wrap.py`, qui entoure de `tr()` les textes traduits (les docstrings et messages du journal ne sont pas touchés). Le test `test_placeholders_match` vérifie que les `%s` et `%d` correspondent entre les deux langues.

L'analyse des extensions concurrentes et des besoins des utilisateurs qui a guidé la 1.0.0 est dans [docs/ANALYSE_MARCHE_1.0.md](docs/ANALYSE_MARCHE_1.0.md).

La conception détaillée (analyse de GIS in Style, architecture, format des fichiers, compatibilité QGIS 4, suite prévue) est dans [docs/CONCEPTION.md](docs/CONCEPTION.md).

## Licence

GNU GPL v2 ou ultérieure (fichier `qstyle_pro/LICENSE`), comme l'exige le dépôt officiel des extensions QGIS.
