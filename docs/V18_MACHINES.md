# V18 — Mes bornes et Idle

Cette branche conserve les panneaux, les thèmes et les fonctions de la V17.1.
Elle ajoute le panneau **Mes bornes**, des onglets de session et le bouton
**Mode Idle** à côté de **Send**, dans la zone **P / Q Setpoint** existante.

## Utilisation

- **Ajouter** : nom, adresse IP ou nom réseau, port, utilisateur et mot de passe.
- **Double-clic / Entrée / Connecter** : ouvre la borne dans son propre onglet.
  Un onglet existant est sélectionné ; une connexion en cours n'est pas doublée.
- **Masquer Mes bornes** ou **F8** : libère la largeur du panneau sans couper les
  connexions. Les onglets restent accessibles.
- **Fermer la session** ferme uniquement l'onglet actif. Les autres restent ouverts.
- **Modifier** ou **Network** : ferme d'abord l'onglet de cette borne, puis modifie
  son profil. Changer l'IP conserve les identifiants. Les autres bornes restent
  connectées. Une commande, un transfert ou une séquence doit être terminé avant
  de fermer son onglet.

La connexion de `config/config.ini` est importée au premier lancement, si elle
existe et si `config/machines.ini` n'existe pas. Rien ne se connecte automatiquement
avant la sélection d'une borne. L'ancien fichier n'est pas réécrit.

Les profils personnels sont dans **`config/machines.ini` à côté du programme**.
Leur sauvegarde utilise un remplacement atomique, une sauvegarde précédente
`machines.ini.bak` et un verrou système `machines.ini.lock`. Un fichier invalide
ou modifié par une autre instance n'est pas écrasé. Après une modification manuelle,
redémarrer RBM pour recharger les profils. Les mots de passe sont en clair, comme
demandé, et ne sont pas inclus dans les logs ni dans le package distribué.
Le build copie uniquement `machines.example.ini`. Copier volontairement son fichier
personnel dans la nouvelle version portable permet de conserver ses bornes.

## Isolation des sessions

Chaque onglet possède son instance RBM, sa configuration en mémoire, son SSHManager,
sa file SSH, ses journaux, son enregistreur de diagnostic et ses fenêtres.
Le nom et l'adresse de la cible sont visibles dans l'onglet actif et les fenêtres
secondaires. Les thèmes restent communs à l'application, comme dans la V17.1.
Une déconnexion de borne ne ferme pas les fenêtres de l'autre session.
Les délais SSH corrigés en V17.1 restent conservés.

## Mode Idle

La commande est envoyée uniquement dans la file de la borne concernée :

```sh
LD_LIBRARY_PATH=/usr/local/lib EnergyManagerTestingTool -S -a -s ocpp -m Idle
```

RBM conserve sa recherche existante de l'outil dans le PATH, `/usr/local/bin` et
`/usr/bin`. L'envoi n'est pas relancé automatiquement ; les clics répétés sont
bloqués jusqu'au résultat. Idle est indisponible hors connexion et pendant une
séquence de tests. Un succès indique le retour de la commande, sans prétendre
confirmer un état matériel qui n'a pas été relu.

## Vérification

```powershell
python -B scripts/pre_commit_quality_gate.py
python -B scripts/check_machines_ui.py
```

Le deuxième contrôle nécessite un affichage. Il ouvre deux instances réelles de
l'interface avec des backends SSH simulés, vérifie le dispatch Idle dans deux files
réelles, les menus et Find, la fermeture isolée, le masquage du panneau, le
redimensionnement et les fenêtres Energy, Migration et Test Sequence.
Les tests de profils couvrent les mots de passe avec `%`, les IP modifiées, les
fichiers endommagés, l'échec d'écriture et les écritures concurrentes.
Les tests hors borne ne remplacent pas un essai du nouveau mode Idle sur l'EVSE.

Captures réelles de l'interface sous Linux, données d'exemple (rendu Windows différent) :

![Mes bornes](previews/v18-machines-light.png)

![Panneau masqué](previews/v18-machines-hidden.png)
