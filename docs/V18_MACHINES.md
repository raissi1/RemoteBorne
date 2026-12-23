# V18 — Mes bornes et Idle

Cette branche conserve les panneaux, les thèmes et les fonctions de la V17.1.
Elle ajoute une **liste déroulante de bornes sur une seule ligne sous les logos et le titre** et le bouton
**Mode Idle** à côté de **Send**, dans la zone **P / Q Setpoint** existante.

## Utilisation

- **+ Add** : nom, adresse IP ou nom réseau, port, utilisateur et mot de passe.
  Les boutons **Save** et **Close** sont dans une barre fixe en bas.
  La taille initiale suit les caractères affichés et le formulaire seul défile
  si nécessaire. **Ctrl+S** enregistre ; **Échap** ferme sans enregistrer.
- **Liste Borne** : sélectionne la machine à afficher. Une session déjà ouverte
  reste connectée ; le changement d'affichage n'envoie aucune commande SSH.
- **Connect / Entrée** : ouvre la borne sélectionnée, sans doubler une connexion
  déjà en cours. Les bornes précédentes restent connectées en arrière-plan.
- **Edit** ou **Network** : modifie le profil après déconnexion de cette borne.
  Changer l'IP conserve les identifiants. Les opérations en cours sont protégées.
- **Delete** : supprime un profil déconnecté après confirmation.
- Le bouton **Disconnect** existant déconnecte seulement la borne affichée.
  **Exit** ferme l'application, comme avant.

Il n'y a ni panneau latéral, ni rangée d'onglets, ni bandeau de cible supplémentaire.
Le cadre compact « Machines » est intégré juste sous les logos et le nom de
l’application. La liste s’adapte à la largeur disponible ; les boutons Connect, Add,
Edit et Delete sont regroupés à côté. Une fine séparation distingue la connexion
de la gestion des profils. Le cadre complet occupe la largeur disponible et se réduit sur petit écran.
Ses quatre côtés sont tracés explicitement, même si le thème Windows omet la
bordure des cadres ttk. Les panneaux principaux ont aussi un contour plus contrasté
en clair et en sombre, sans grand titre.
La fenêtre Add / Edit machine regroupe ses champs dans un cadre Connection settings
et conserve Save / Close dans une barre fixe. Tous les nouveaux libellés et messages
sont en anglais, comme le reste de RBM ; les noms personnels des bornes sont conservés.

La présentation reprend la maquette validée : connexion sur une ligne avec des
boutons de taille normale, carte Test Configuration indépendante, champs P/Q et
CosPhi et boutons Send alignés, titres courts et boutons compacts. Les logos et
les menus d'origine sont conservés. Le bloc de logs reste sombre dans les deux
thèmes, y compris au premier affichage.
En Flatly, les boutons neutres ont un fond gris bleuté et les champs un contour
contrasté pour rester repérables sur les écrans de bureau lumineux. Le texte des
commandes désactivées reste lisible, sans modifier leur disponibilité.
Les panneaux RBM existants conservent toute la largeur. Les logs disposent
d’une zone réservée en bas avec au moins cinq lignes, entièrement visible au redimensionnement.
L’espace vertical supplémentaire va aux logs. Le bandeau de simulation n’occupe
une ligne que lorsque ce mode est actif.
Sur petit écran, seul le haut de l’interface défile ; les logs restent accessibles. L'interface complète et
les menus classiques sont disponibles dès le lancement, même sans connexion.
Sélectionner une borne fermée affiche ses propres panneaux déconnectés, jamais
les données ou les commandes d'une autre borne. Aucun écran d'accueil ne masque
les menus Tools, Energy, Network, Terminal et Tests.

Le simulateur reste dans **Tools → Start local simulator and connect** et
**Tools → Connect to local simulator**, avec les mêmes commandes que précédemment.
Si aucun profil n'est enregistré, une **Current session** temporaire permet
notamment d'utiliser le simulateur. Elle n'est pas ajoutée au fichier personnel.

La connexion de `config/config.ini` est importée au premier lancement, si elle
existe et si `config/machines.ini` n'existe pas. Rien ne se connecte automatiquement
avant une action Connecter ou une commande de connexion du menu Tools. L'ancien fichier n'est pas réécrit.

Les profils personnels sont dans **`config/machines.ini` à côté du programme**.
Leur sauvegarde utilise un remplacement atomique, une sauvegarde précédente
`machines.ini.bak` et un verrou système `machines.ini.lock`. Un fichier invalide
ou modifié par une autre instance n'est pas écrasé. Après une modification manuelle,
redémarrer RBM pour recharger les profils. Les mots de passe sont en clair, comme
demandé, et ne sont pas inclus dans les logs.
Le build inclut automatiquement `config/machines.ini` avec les identifiants enregistrés.
Il prend le fichier du projet en priorité, sinon celui de l'ancienne version `dist/RBM`.
Si aucun fichier n'existe, il crée un fichier vide : les bornes d'exemple ne deviennent
pas des profils réels. Le fichier copié est vérifié avant de remplacer la version portable.
Le script privilégie `.venv-build` et installe les dépendances manquantes.
Lancer ` .\build_rbm.ps1` suffit lorsque Python 3.12 est installé.

Les fenêtres secondaires sont centrées sur le moniteur de leur fenêtre parente.
La zone utile de cet écran tient compte de la barre des tâches et des écrans
placés à gauche ou au-dessus du principal. Le positionnement est recalculé à l’ouverture.

## Isolation des sessions

Chaque session possède son instance RBM, sa configuration en mémoire, son SSHManager,
sa file SSH, ses journaux, son enregistreur de diagnostic et ses fenêtres.
Le nom et l'adresse de la cible sont visibles dans le sélecteur, la barre de titre et les fenêtres
secondaires. Les thèmes restent communs à l'application, comme dans la V17.1.
Une déconnexion de borne ne ferme pas les fenêtres de l'autre session.
Les délais SSH corrigés en V17.1 restent conservés.

## Bonjour et diagnostic de connexion

**Network → Discover devices (Bonjour)** affiche en huit secondes environ les
services IPv4 annoncés sur le réseau local : nom, adresse, type de service et port.
Il ne scanne pas de plage IP et ne tente aucune authentification. Le filtre par défaut
**Charging stations** retient le service `_charging-station._tcp.local.` et les noms
PBX- observés dans Discovery. Une adresse n'est affichée qu'une fois ; SSH est
privilégié devant SFTP lorsque les deux sont annoncés. **All services** conserve
l'accès à tous les appareils. Vérifier le nom avant de choisir : le préfixe PBX est
un indice de famille, pas une authentification de la borne. SFTP et Charging station
sont interrogés directement même si l'énumération des types Bonjour est filtrée. Les VLAN, pare-feux ou réseaux Wi-Fi peuvent filtrer le multicast.

**Use this IP** préremplit le formulaire du profil sélectionné. Les identifiants
et le port SSH restent inchangés ; **Save** reste nécessaire. Une borne connectée
ou occupée reste protégée contre la modification. Le bouton **Discover devices…**
est également présent dans Add / Edit machine, et Discover dans Network Configuration.
Le nouveau module `zeroconf` est inclus par le build portable.

**Network → Connection diagnostic** : cliquer sur **Run diagnostic** dans la barre
fixe du bas pour lancer le test. Les boutons de diagnostic et de découverte restent
visibles au redimensionnement et au zoom élevé ; les résultats peuvent défiler.
Le diagnostic vérifie le port TCP puis la bannière SSH sans
modifier SSHManager, ses reconnexions ou la session active. L'authentification est
facultative : cocher **Check SSH login with saved credentials** pour une seule
tentative avec les identifiants du profil. Aucune clé serveur inconnue n'est acceptée
par ce diagnostic. Un délai dépassé ne permet pas de distinguer à lui seul un appareil
éteint d'un filtrage réseau ; le message propose les éléments à vérifier.

## Comparaison des fichiers édités

Dans l'éditeur, **Compare** ouvre une vue des ajouts/suppressions sans sauvegarde.
**Save** et **Save As** ouvrent une revue ; **Close** annule sans écriture sur la borne.
La case **Save backup and review in export/review**, cochée par défaut, permet de
conserver une sauvegarde locale avant **Upload**. Décochée, aucun dossier de review
ni sauvegarde n'est créé. Aucun nouveau fichier backup n'est écrit sur la borne.

Avec la case cochée, RBM télécharge le fichier distant existant sous son format exact
puis conserve dans `export/review/<date UTC>_<adresse>_<identifiant>/` :
- `original-<nom>` : original, si la destination existait ;
- `edited.txt` : contenu édité ;
- `review.diff` : différences ;
- `context.json` : cible, chemin distant et date, sans identifiants SSH.

Un échec de vérification, de téléchargement ou d'écriture locale bloque l'envoi.
La sauvegarde locale reste disponible si l'envoi échoue ensuite. Les dossiers
incomplets dus à un téléchargement échoué sont retirés. Une destination nouvelle
peut avoir un rapport de review sans original ; le contexte le précise.

La vue Save utilise le contenu chargé dans l'éditeur, pas une nouvelle lecture
du fichier distant. Save As montre le contenu complet à envoyer ; sa confirmation de
remplacement reste présente. L'original téléchargé pour la sauvegarde correspond au
fichier distant présent juste avant l'envoi. Les grosses prévisualisations sont
explicitement limitées à 250 000 caractères / 5 000 lignes ; l'envoi concerne le fichier complet.
Les boutons Upload de fichiers et l'assistant de migration gardent leur fonctionnement.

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
python -B scripts/check_network_tools_ui.py
python -B scripts/check_find_theme_ui.py
```

Le deuxième contrôle nécessite un affichage. Il ouvre deux instances réelles de
l'interface avec des backends SSH simulés, vérifie le dispatch Idle dans deux files
réelles, les menus et Find, la fermeture isolée, le sélecteur compact, le
redimensionnement et les fenêtres Energy, Migration et Test Sequence. Il vérifie également les menus
avant toute connexion, l'action du simulateur avec un serveur simulé, le bouton
Supprimer et le comportement Exit. Des tests sans affichage vérifient que le
chargement des profils ne remplace jamais l'interface par un écran sans menus.
Les tests de profils couvrent les mots de passe avec `%`, les IP modifiées, les
fichiers endommagés, l'échec d'écriture et les écritures concurrentes.
Les tests hors borne ne remplacent pas un essai du nouveau mode Idle sur l'EVSE.

Captures réelles de l'interface sous Linux, données d'exemple (rendu Windows différent) :

![Mes bornes](previews/v18-machines-light.png)

![Thème sombre](previews/v18-machines-dark.png)

Captures des nouveaux outils (interfaces réelles, résultats réseau simulés pour l'illustration) :
- [Découverte Bonjour](previews/v18-bonjour.png)
- [Diagnostic de connexion](previews/v18-connection-diagnostic.png)
- [Comparaison avant envoi](previews/v18-file-review.png)

## Vérification de Tcl/Tk dans la portable Windows

Le build lit les chemins Tcl/Tk du Python de compilation en initialisant réellement
Tk, puis les inclut explicitement sous `_internal/_tcl_data` et `_internal/_tk_data`.
Il vérifie `init.tcl`, `tk.tcl` et `ttk/ttk.tcl` et lance l'exécutable en mode
`--check-tk-runtime` avant de remplacer la version précédente. Ce test n'ouvre pas
RBM ni ses connexions : il charge Tk et vérifie que les scripts proviennent du
bundle, pas d'une installation Python externe. Un échec arrête la publication.
Le spec généré par PyInstaller reste dans le dossier de staging ; le build ne
réécrit plus le fichier `RBM.spec` suivi par Git.

Après compilation, transférer tout le dossier `dist/RBM`, y compris `_internal`,
vers un nouveau dossier sur le PC de test. Python n'est pas requis sur le PC destinataire.

## Documents de livraison

Les guides utilisateur et plans de validation FR/EN V18 sont indexés dans
[documents/README.md](../documents/README.md). Le build distribue ces quatre DOCX
V18. Les archives V15–V17 restent dans le dépôt et ne sont pas copiées dans la portable.
Le générateur `scripts/generate_v18_documents.py` tient à jour les copies publiques
et celles de `src/documents`, dont l'identité est contrôlée par le quality gate.
