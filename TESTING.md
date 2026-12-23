# Vérification et livraison RBM

## Lancer depuis les sources

Depuis la racine du projet dans PowerShell :

```powershell
.\.venv\Scripts\python.exe -B scripts/pre_commit_quality_gate.py
.\.venv\Scripts\python.exe .\src\RemoteBorneManager.py
```

## Vérifier les fenêtres sans contacter une borne

Le contrôle ci-dessous ouvre les fenêtres avec des transports SSH simulés,
vérifie que les boutons sont visibles ou accessibles par défilement, puis les ferme.
Il utilise uniquement des fichiers temporaires pour tester la configuration.

```powershell
.\.venv\Scripts\python.exe scripts/check_window_layout.py --scale 1.3333
.\.venv\Scripts\python.exe scripts/check_window_layout.py --scale 2
.\.venv\Scripts\python.exe scripts/check_window_layout.py --scale 2.6667 --compact
```

Ces trois échelles correspondent approximativement à 100 %, 150 % et 200 %.
`--compact` limite les fenêtres à un espace de travail de 1024 × 600 pixels.
Les commandes exigent une session graphique. Les tests Linux ne remplacent pas
la vérification de la barre de titre, des icônes et de la mise à l'échelle Windows.

## Générer une version portable sous Windows

```powershell
.\build_rbm.ps1
```

Le script privilégie `RBM_PYTHON`, puis `.venv-build\Scripts\python.exe`, puis `.venv\Scripts\python.exe`, même sans activation.
`RBM_PYTHON` permet de sélectionner explicitement un autre interpréteur.
Utiliser Python 3.10 à 3.14 ; Python 3.12 est recommandé. Si des dépendances manquent :

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

La compilation est préparée et vérifiée dans `dist\.rbm-staging`.
Une erreur de version Python, de dépendances, de tests ou de PyInstaller arrête
le script sans supprimer la version portable précédente. Après réussite,
l'ancien dossier est conservé dans `dist\RBM-backup-<date>` et le nouveau dans
`dist\RBM`. Distribuer tout ce nouveau dossier.

La livraison inclut les modèles de configuration et **`config/machines.ini`**, avec
les mots de passe enregistrés. Le fichier du projet est prioritaire, sinon celui de
l’ancienne portable est repris ; sans fichier existant, un fichier vide est créé.
Aucun `config.ini` personnel ni état de simulateur n’est copié automatiquement.

Le build inclut explicitement Tcl/Tk et exige `[OK] Packaged Tcl/Tk startup` avant
publication. Les fichiers `init.tcl`, `tk.tcl` et `ttk/ttk.tcl` doivent être présents
sous `_internal`. Copier toute la portable, jamais seulement `RBM.exe`.
Le spec généré reste en staging et ne modifie plus le `RBM.spec` suivi par Git.

Les quatre documents courants sont les **V18** de `src/documents/FR` et `EN`.
Leurs copies publiques dans `documents/FR` et `EN` doivent être identiques.
Le contrôle qualité vérifie la structure DOCX et les rubriques V18 ; le build
ne distribue plus les archives V15–V17.

## Régénérer les documents V18

Uniquement sur un poste de rédaction (pas nécessaire pour construire l’EXE) :

```powershell
python -m pip install -r scripts/requirements-docs.txt
python scripts/generate_v18_documents.py
python -B scripts/pre_commit_quality_gate.py
```

Le générateur conserve les cas historiques du PVAL, adapte T02/T14/T30 au flux
V18 et ajoute T120–T139. Les cases de résultat sont à renseigner par la campagne ;
les documents ne constituent pas une attestation de validation.

## Essai manuel de la livraison

- Vérifier Save/Cancel dans Network Configuration, y compris avec une forte mise à l'échelle.
- Vérifier l'aide, l'éditeur, Energy Manager, Test Sequence, Debug Logs et les recherches.
- Démarrer le simulateur : tester P/Q, CosPhi, Pause/Reprise, logs continus, Find et export.
- Pour une migration, choisir un dossier d'export vide ; vérifier le rapport avant transfert.
- Tester le paquet copié dans un autre dossier avant livraison sur un autre PC.
