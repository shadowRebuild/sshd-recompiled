# Changements

## 0.2.0
- Prise en charge de RecompLauncher : choix de la copie, construction, réglages et sauvegardes depuis le lanceur.
- Zip portable à la place de l'installeur : rien n'est installé, aucun droit administrateur. Les sauvegardes sont dans `recompdata/saves`. Celles de l'installeur sont dans son dossier `save` : copiez-en le contenu (le dossier `account`) dans `recompdata/saves` pour continuer votre partie.
- Les copies `.nup` sont acceptées, compressées ou non.
- Les outils C++ de Microsoft sont téléchargés sans installation s'ils manquent.
- Moins de saccades au premier affichage des scènes : la conversion des textures réutilise ses contextes de calcul.
- Un clic dans la fenêtre de construction ne met plus la construction en pause.
