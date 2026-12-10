# QStyle Pro : extensions concurrentes et besoins des utilisateurs (10/12/2026)

Sources : index officiel plugins.qgis.org (QGIS 3.44, téléchargé le 10/12/2026), fiches des extensions, tickets GitHub publics des dépôts cités. Les chiffres de téléchargement sont ceux de l'index à cette date.

## Extensions proches

| Extension | Téléch. | Dernière version | Ce qu'elle fait | Limites relevées |
|---|---|---|---|---|
| Customize ToolBars | 58 235 | 1.1 (2019) | Barres d'outils personnelles par glisser-déposer | Plus maintenue, QGIS 3 seulement ; position des barres perdue au redémarrage (ticket 3), barres non masquables (ticket 7) |
| Load QSS – UI themes | 50 327 | 1.6.0 (07/2026) | Charge des feuilles .qss, thèmes fournis | Thème oublié après redémarrage sous QGIS 4 (ticket 8, corrigé) ; il faut écrire du QSS soi-même |
| Menu Builder | 31 388 | 0.9.2 (2018) | Menus de couches favorites | Plus maintenue |
| QGIS Studio Themes | 5 446 | 0.2 sur le dépôt, 1.8 sur GitHub | Thèmes, jeu d'icônes complet, ruban façon ArcGIS Pro | QGIS 4 uniquement ; caractère masqué dans la barre d'état (ticket 8) ; détection clair/sombre trompée chez d'autres extensions (ticket 1) |
| QGIS Light | 4 061 | 0.1.3 | Interface simplifiée (moins de barres) | Retour à l'interface normale peu visible (ticket 1, « sens unique ») ; identifiants d'actions introuvables pour la configuration (ticket 2) |
| QGIST Workbench | 3 463 | 0.0.4 (2019) | Organisation des barres et panneaux | Expérimentale, abandonnée |
| Interface Locker | 2 734 | 1.2 | Enregistre et restaure la disposition | Une seule fonction |
| Plugin Hub | 2 181 | 1.5.0 | Lanceur d'extensions, favoris, historique | Limité aux extensions |
| GIS in Style | 728 | 0.5.0 | Livrées ludiques, nom, curseur, animaux | Usage récréatif |
| **QStyle Pro** | **113** | 0.1.0 (14/11) | Tout ce qui précède dans un seul outil | Interface en français seulement, statut expérimental, pas d'accueil guidé |

## Ce que les utilisateurs demandent

Les tickets et les fiches montrent cinq attentes qui reviennent :

1. Que le réglage tienne après un redémarrage, y compris sous QGIS 4 (Load QSS, Customize ToolBars).
2. Pouvoir revenir à QGIS d'origine sans chercher (QGIS Light). QStyle Pro le fait déjà, mais l'option est rangée dans le menu Extensions.
3. Ne pas avoir à connaître les noms internes des barres et actions (QGIS Light). QStyle Pro les présente déjà par leur libellé.
4. Des thèmes propres qui ne coupent pas de texte (Studio Themes, barre d'état).
5. Choisir sans écrire de code : Load QSS demande du QSS, QGIS Light un fichier JSON.

Deux freins propres à QStyle Pro expliquent la diffusion lente : l'interface est uniquement en français, alors que la majorité des utilisateurs de QGIS lisent l'anglais, et le premier lancement ouvre un tableau de bord sans dire quoi choisir.

## Améliorations retenues pour la 1.0.0

| Besoin | Réponse dans la 1.0.0 |
|---|---|
| Public international | Interface en anglais et en français, choisie selon la langue de QGIS (modifiable dans Options) |
| Prise en main | Assistant de premier lancement sur un seul écran : apparence, métier, taille des éléments |
| Changer de thème vite | Bouton « Thème » dans la barre QStyle Pro, avec bascule clair/sombre en un clic |
| Mode sombre automatique | Thème « Automatique » qui suit le mode clair/sombre de Windows |
| Bouche-à-oreille | Codes de partage : un thème ou un espace de travail tient dans une ligne de texte à coller dans un courriel, un forum ou WhatsApp |
| Retour arrière visible | « Revenir à QGIS d'origine » dans le bouton Thème |
| Texte coupé dans la barre d'état | Marges des champs de la barre d'état réduites |
| Confiance | Statut stable (non expérimental), version 1.0.0 |

Écartés pour cette version : un jeu d'icônes complet (gros travail graphique, Studio Themes le fait déjà) et le ruban façon ArcGIS Pro (Studio Themes, QGIS 4 seulement). Ces deux pistes pourront venir plus tard.

## Points ouverts

- Les champs `repository` et `tracker` de metadata.txt pointent toujours vers `https://github.com/`. Pour une version stable, les relecteurs attendent un vrai dépôt public. `homepage` pointe désormais vers la fiche plugins.qgis.org.
- QGIS 4 n'est pas installé sur le poste : la compatibilité Qt6 est vérifiée dans le code, pas en exécution.
