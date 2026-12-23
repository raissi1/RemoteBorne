# Documentation de livraison — RBM V18

Les documents courants sont les quatre fichiers suivants :

| Langue | Guide utilisateur | Plan de validation |
|---|---|---|
| Français | [Guide V18](FR/RBM_V18_Client_Guide_Step_By_Step.docx) | [PVAL V18](FR/RBM_V18_Campaign_Validation_Plan.docx) |
| English | [V18 user guide](EN/RBM_V18_Client_Guide_Step_By_Step_EN.docx) | [V18 validation plan](EN/RBM_V18_Campaign_Validation_Plan_EN.docx) |

Le build copie leurs versions identiques depuis `src/documents/FR` et `EN`.
Les fichiers V15–V17 restent des archives historiques ; ils ne sont pas inclus
par `build_rbm.ps1` dans la portable V18.

Les guides décrivent les profils, les commandes existantes, Bonjour/PBX,
le diagnostic, Review avec sauvegarde locale facultative, les captures,
l'affichage et la construction portable avec contrôle Tcl/Tk.
Les PVAL conservent les cas historiques et ajoutent T120–T139. Les résultats
sont à compléter : ces documents ne sont pas des comptes rendus d'exécution.

Pour régénérer les quatre DOCX et leurs copies, voir [TESTING.md](../TESTING.md).
`python-docx` est une dépendance de rédaction uniquement, pas du runtime RBM.
