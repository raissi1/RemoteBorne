#!/usr/bin/env python3
"""Generate the four V18 delivery DOCX files and synchronize their public copies.

Install authoring dependencies with: python -m pip install -r scripts/requirements-docs.txt
V15–V17 files remain historical archives, not V18 delivery inputs.
"""
from pathlib import Path
import re
import shutil
from copy import deepcopy
from datetime import datetime, timezone
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parents[1]
SECTIONS = [
('1. Démarrage et version portable', '1. Startup and portable delivery',
 ['Extraire et conserver tout le dossier RBM, y compris _internal, config, tools, imgs et documents. Lancer RBM.exe depuis un dossier accessible en écriture. Python n’est pas requis sur le PC destinataire.',
  'Un compte standard suffit normalement ; les règles de l’entreprise, le pare-feu et les droits du dossier restent applicables. Ne pas désactiver le pare-feu ni lancer systématiquement en administrateur.',
  'Le premier affichage ne lance pas automatiquement une connexion. Les menus et le simulateur restent disponibles. Vérifier la cible dans Machines et dans le titre avant toute commande.'],
 ['Extract and keep the entire RBM folder, including _internal, config, tools, imgs and documents. Start RBM.exe from a writable folder. Python is not required on the receiving PC.',
  'A standard account normally works; company policy, firewall rules and folder permissions still apply. Do not disable the firewall or routinely run as administrator.',
  'Startup does not automatically connect. Menus and the simulator remain available. Check the target in Machines and the title before issuing a command.'], 'v18-machines-light.png'),
('2. Profils et sessions de bornes', '2. Machine profiles and sessions',
 ['Sous les logos, + Add ouvre le formulaire : nom, IP ou nom réseau, port SSH, utilisateur et mot de passe. Save enregistre ; Close ou Échap ferme sans enregistrer. Ctrl+S enregistre.',
  'Choisir une borne dans la liste affiche sa session ; Connect lance la connexion. Le changement de sélection ne reconnecte pas une session déjà ouverte. Les sessions précédentes peuvent rester connectées avec leurs propres files de commandes et journaux.',
  'Edit modifie le profil après déconnexion et fin des opérations. Delete demande confirmation. Modifier l’IP conserve les autres valeurs du formulaire. Disconnect concerne la session affichée ; Exit ferme l’application.',
  'config/machines.ini, à côté du programme, conserve les profils et les mots de passe en clair. Ne diffuser ce fichier qu’aux destinataires autorisés. Le build l’inclut par défaut, depuis le projet ou l’ancienne portable ; sans fichier existant, un fichier vide est créé. machines.example.ini reste un exemple.',
  'Une Session courante / Current session temporaire permet d’utiliser le logiciel sans profil enregistré. Son existence seule ne crée pas un profil permanent.'],
 ['Below the logos, + Add opens name, IP/hostname, SSH port, username and password fields. Save persists the profile; Close or Escape cancels. Ctrl+S saves.',
  'Selecting a machine displays its session; Connect starts the connection. Selecting an existing session does not reconnect it. Earlier sessions can remain connected with their own queues and logs.',
  'Edit requires the machine to be disconnected and its operations finished. Delete asks for confirmation. Changing the IP keeps the other form values. Disconnect affects the displayed session; Exit closes the application.',
  'config/machines.ini beside the program stores profiles and plaintext passwords. Share it only with authorized recipients. The build includes it by default from the project or previous portable folder; otherwise it creates an empty file. machines.example.ini remains an example.',
  'A temporary Current session supports use without saved profiles. Its existence alone does not create a persistent profile.'], 'v18-profile-dialog.png'),
('3. Connexion SSH et identité de la cible', '3. SSH connection and target identity',
 ['Mettre le PC sur le réseau de la borne, vérifier l’adresse et le port puis cliquer sur Connect. Lors de la première connexion, vérifier l’empreinte de clé serveur auprès du propriétaire de la borne avant de l’accepter.',
  'Attendre Connected et la fin du rafraîchissement des fichiers. Lire les journaux en cas d’erreur ; ne pas multiplier les clics Connect. Une reconnexion après perte réseau ne prouve pas qu’une commande précédente a été appliquée.',
  'Un fichier EnergyManager.log absent ou une consigne introuvable n’est pas une preuve de panne SSH. Vérifier séparément la connexion et les données disponibles. Ne pas accepter aveuglément une nouvelle clé parce qu’une IP a été réutilisée.'],
 ['Put the PC on the charger network, check address and port, then click Connect. On first connection, verify the server-key fingerprint with the charger owner before accepting it.',
  'Wait for Connected and a completed file-list refresh. Read the logs on failure; avoid repeated Connect clicks. Reconnection after a network interruption does not prove that an earlier command was applied.',
  'A missing EnergyManager.log or unavailable setpoint is not proof of SSH failure. Check connectivity and available data separately. Do not blindly accept a changed key when an IP has been reused.'], None),
('4. Retrouver l’adresse avec Bonjour', '4. Find an address with Bonjour',
 ['Ouvrir Network → Discover devices (Bonjour), ou Discover devices… dans Add / Edit machine. La recherche lit les annonces IPv4 du réseau local ; elle ne teste pas les mots de passe et ne balaie pas de plage IP.',
  'Le filtre Charging stations retient _charging-station._tcp.local. et les noms ou hôtes PBX-. Les annonces _sftp-ssh._tcp.local. et _ssh._tcp.local. sont recherchées directement. Une même IP est regroupée ; SSH est préféré à SFTP si les deux sont disponibles. PBX est un indice de famille, pas une authentification.',
  'All services affiche aussi les autres équipements. Refresh relance la découverte. Choisir le nom/IP puis Use this IP : seul le champ adresse du profil est prérempli. Vérifier puis Save ; le mot de passe et le port du profil ne sont pas remplacés automatiquement.',
  'La découverte peut déclencher une autorisation du pare-feu Windows pour Python ou RBM.exe : Bonjour utilise UDP 5353 multicast. Les VLAN, le Wi-Fi et les règles de l’entreprise peuvent filtrer ces annonces. Solliciter une règle adaptée au réseau de test ; l’IP peut toujours être saisie manuellement.',
  'Exemple confirmé par Discovery : PBX-0007291.local, 192.168.1.134, service SFTP/SSH port 22. L’adresse peut changer ; ne pas l’utiliser comme une valeur fixe pour toutes les bornes.'],
 ['Open Network → Discover devices (Bonjour), or Discover devices… in Add / Edit machine. Browsing reads local IPv4 advertisements; it neither tests passwords nor scans an IP range.',
  'Charging stations matches _charging-station._tcp.local. and PBX- names/hosts. _sftp-ssh._tcp.local. and _ssh._tcp.local. are queried directly. Announcements sharing an IP are grouped; SSH is preferred over SFTP when both exist. PBX is a family hint, not authentication.',
  'All services also displays other equipment. Refresh repeats discovery. Select a name/IP and Use this IP: only the profile address is prefilled. Check it and Save; the profile password and port are not replaced automatically.',
  'Discovery may trigger a Windows Firewall prompt for Python or RBM.exe: Bonjour uses UDP 5353 multicast. VLANs, Wi-Fi and company policy may filter announcements. Request a rule scoped to the test network; manual IP entry remains available.',
  'Example confirmed in Discovery: PBX-0007291.local, 192.168.1.134, SFTP/SSH port 22. The address can change; do not treat it as a fixed address for all chargers.'], 'v18-bonjour.png'),
('5. Diagnostic de connexion', '5. Connection diagnostic',
 ['Ouvrir Network → Connection diagnostic. Cliquer sur Run diagnostic dans la barre fixe en bas : cocher une case seule ne lance aucun test.',
  'Le contrôle vérifie TCP puis la bannière SSH. Pour une seule tentative d’authentification avec les identifiants du profil, cocher Test SSH login with saved credentials. Aucune clé serveur inconnue n’est acceptée par ce contrôle.',
  'Le diagnostic utilise un backend distinct et ne change ni l’état SSHManager ni les reconnexions de la session active. Les résultats distinguent résolution de nom, refus, délai, bannière SSH et authentification lorsque cette dernière est testée.',
  'Un délai ne distingue pas à lui seul un équipement éteint d’un filtrage. Vérifier l’interface réseau, l’IP, le port, la route et les règles autorisées. Les résultats peuvent défiler ; Close ferme le diagnostic.'],
 ['Open Network → Connection diagnostic. Click Run diagnostic in the fixed footer: ticking the login option alone does not start a check.',
  'The check tests TCP and then the SSH greeting. Select Test SSH login with saved credentials for one authentication attempt using the profile credentials. This check never accepts an unknown server key.',
  'A separate backend leaves SSHManager state and active-session reconnects unchanged. Results distinguish name resolution, refusal, timeout, SSH greeting and authentication when requested.',
  'A timeout alone cannot distinguish a powered-off device from network filtering. Check the interface, IP, port, route and permitted firewall rules. Results can be scrolled; Close ends the diagnostic.'], 'v18-connection-diagnostic.png'),
('6. Fichiers et recherche', '6. Files and search',
 ['Le panneau gauche affiche le chemin distant, généralement /etc/iotecha/configs/GridCodes. Utiliser Go, Up, Root et le double-clic pour naviguer, puis attendre la fin du rafraîchissement.',
  'Find filtre les entrées et peut chercher dans les sous-dossiers ; Find ou Entrée lance la recherche, Clear rétablit la liste. Vérifier le dossier et le nom du résultat avant Edit ou Apply Grid Code.',
  'Download copie un fichier sur le PC. Upload transfère les fichiers choisis vers le dossier distant courant. Print génère la sortie locale prévue par l’interface. Ces actions ne passent pas par la revue de l’éditeur.',
  'Apply Grid Code remplace la référence active GridCodes.properties avec le fichier sélectionné. Vérifier le fichier et suivre les confirmations ; conserver un original récupérable.'],
 ['The left panel shows the remote path, usually /etc/iotecha/configs/GridCodes. Navigate with Go, Up, Root and double-click, then wait for refresh completion.',
  'Find filters entries and can search subfolders; Find or Enter starts the search and Clear restores the list. Check the folder and result name before Edit or Apply Grid Code.',
  'Download copies a file to the PC. Upload transfers chosen files to the current remote folder. Print generates the local output provided by the interface. These actions do not use the editor review workflow.',
  'Apply Grid Code replaces the active GridCodes.properties reference with the selected file. Check the file and follow confirmations; retain a recoverable original.'], None),
('7. Éditeur, Review et sauvegarde locale facultative', '7. Editor, review and optional local backup',
 ['Sélectionner un fichier puis Edit. Find / Ctrl+F cherche dans le texte sans modifier le contenu. Compare ouvre une vue des ajouts/suppressions sans envoi.',
  'Save prépare le remplacement du fichier ouvert ; Save As demande un nom ou chemin distant et conserve sa confirmation de remplacement si nécessaire. Les deux ouvrent Review changes avant l’envoi.',
  'La case Save backup and review in export/review est cochée par défaut. Cochée : le fichier distant existant est téléchargé sur le PC avant l’envoi. Décochée : aucun nouveau dossier de review ni téléchargement de sauvegarde n’est effectué.',
  'Cliquer Upload pour envoyer le contenu édité, ou Close pour annuler. Si la sauvegarde demandée échoue, l’envoi est bloqué. Aucun nouveau backup n’est créé sur la borne ; les anciens backups ne sont pas supprimés automatiquement.',
  'Les fichiers locaux sont dans export/review/<date UTC>_<adresse>_<identifiant>/ : original-<nom> (si la destination existait), edited.txt, review.diff et context.json. Le contexte contient cible, port, chemin et date, sans identifiants SSH. L’original conserve ses octets exacts.',
  'La vue Save compare au contenu chargé dans l’éditeur ; Save As montre le contenu complet à envoyer. La sauvegarde locale utilise le fichier distant présent juste avant l’envoi. Les prévisualisations sont limitées explicitement à 250 000 caractères / 5 000 lignes ; edited.txt et l’envoi conservent le contenu complet.',
  'La sauvegarde locale reste disponible si l’envoi échoue. Pour restaurer un original, vérifier context.json et la cible puis utiliser volontairement les fonctions de transfert ; il n’y a pas de restauration automatique.'],
 ['Select a file and Edit. Find / Ctrl+F searches text without changing it. Compare shows additions/removals without uploading.',
  'Save prepares replacement of the opened file; Save As asks for a remote name/path and retains overwrite confirmation where needed. Both open Review changes before transfer.',
  'Save backup and review in export/review is checked by default. Checked: download the existing remote original to the PC before upload. Unchecked: no new review folder or backup download is performed.',
  'Click Upload to send edited content or Close to cancel. A requested backup failure blocks upload. No new backup file is created on the charger; old remote backups are not removed automatically.',
  'Local files are in export/review/<UTC date>_<address>_<identifier>/: original-<name> if the destination existed, edited.txt, review.diff and context.json. Context records target, port, path and date without SSH credentials. Original bytes are preserved exactly.',
  'Save previews compare with the editor’s loaded content; Save As shows the full proposed content. Local backup retrieves the remote original immediately before upload. Previews are explicitly limited to 250,000 characters / 5,000 lines; edited.txt and upload retain the complete content.',
  'Local backup remains available if upload subsequently fails. To restore an original, check context.json and target, then deliberately use file-transfer functions; restoration is not automatic.'], 'v18-file-review.png'),
('8. Puissance P/Q, CosPhi et Idle', '8. P/Q power, CosPhi and Idle',
 ['Renseigner Pn max ou Read Pn. P doit rester dans ±Pn ; Q dans ±11000 var. Laisser Q vide omet l’option réactive : ce n’est pas un envoi implicite de Q=0. Cliquer Send puis lire le résultat avant une nouvelle commande.',
  'En mode CosPhi, vérifier P et le facteur de puissance : intervalle −0,99 à 1,00, zéro exclu ; le défaut est 1. Les valeurs non finies et les entrées invalides sont refusées.',
  'Mode Idle se trouve à côté de Send dans P / Q Setpoint. La commande de référence est : LD_LIBRARY_PATH=/usr/local/lib EnergyManagerTestingTool -S -a -s ocpp -m Idle. Elle est envoyée à la session concernée ; attendre son résultat.',
  'Un retour de commande réussi ne remplace pas l’observation des mesures et de l’état réel de la borne. Last confirmed P lit la dernière consigne acceptée disponible dans EnergyManager.log ; Refresh P relit cette valeur.'],
 ['Enter Pn max or use Read Pn. P must remain within ±Pn and Q within ±11000 var. Leaving Q blank omits the reactive-power option; it does not implicitly send Q=0. Click Send and read the outcome before another command.',
  'For CosPhi mode, check P and power factor: −0.99 to 1.00, excluding zero; default is 1. Non-finite values and invalid input are rejected.',
  'Mode Idle is next to Send in P / Q Setpoint. Reference command: LD_LIBRARY_PATH=/usr/local/lib EnergyManagerTestingTool -S -a -s ocpp -m Idle. It targets the selected session; wait for its result.',
  'Command success does not replace checking measurements and real charger state. Last confirmed P reads the latest available accepted setpoint from EnergyManager.log; Refresh P rereads it.'], None),
('9. Energy Manager PRO et séquences automatisées', '9. Energy Manager PRO and automated sequences',
 ['Energy → Energy Manager PRO ouvre les commandes et leur historique dédiés. Vérifier la cible indiquée dans le titre ; les limites de consignes restent communes à l’application.',
  'Dans Test Sequence, préparer les paliers, durées et modes, enregistrer/charger les séquences avec les commandes proposées puis vérifier la liste avant Start. Le journal de séquence et la barre de progression permettent de suivre l’exécution.',
  'Utiliser les actions Pause / Resume / Stop / Abort selon le scénario et leur retour dans les logs. Ne pas changer de cible ou lancer un transfert concurrent pour forcer une séquence bloquée. Les commandes de puissance sont protégées pendant une séquence.'],
 ['Energy → Energy Manager PRO provides dedicated controls and command history. Check the target in the title; shared setpoint limits still apply.',
  'In Test Sequence, prepare steps, durations and modes, save/load sequences using the provided commands and review the list before Start. Sequence log and progress bar track execution.',
  'Use Pause / Resume / Stop / Abort as appropriate to the scenario and inspect their logged outcomes. Do not change target or start a competing transfer to force a blocked sequence. Power commands are protected during a sequence.'], None),
('10. Logs, OCPP et capture d’incident', '10. Logs, OCPP and incident capture',
 ['Ouvrir Debug Logs pour les flux disponibles. Le diagnostic OCPP exploite ocpp-service.log : connexion, BootNotification, état, défauts et activité protocolaire lorsqu’ils figurent dans les logs.',
  'Dans Live diagnostic, Find recherche dans les flux affichés et peut exporter les résultats avec leur contexte. Le filtre de recherche ne remplace pas la capture complète d’un incident.',
  'Capture incident démarre l’enregistrement ; les flux nécessaires sont lancés si besoin. Reproduire le problème, puis arrêter explicitement la capture. Les enregistrements se trouvent dans export/incident, dans un sous-dossier daté ; les logs de suivi sont dans export/logs.',
  'Vérifier la place disque et les heures, conserver les journaux utiles et le contexte de la cible avant de partager un rapport. Une absence de données peut venir de fichiers non présents sur cette borne.'],
 ['Open Debug Logs for available streams. OCPP diagnosis reads ocpp-service.log: connection, BootNotification, status, faults and protocol activity when present in the logs.',
  'In Live diagnostic, Find searches displayed streams and can export matching results with context. A search filter does not replace complete incident recording.',
  'Capture incident starts recording; required streams start if needed. Reproduce the issue and explicitly stop capture. Recordings are under export/incident in a dated folder; monitoring logs are under export/logs.',
  'Check disk space and timestamps, retain useful logs and target context before sharing a report. Missing data can mean the corresponding files are absent on that charger.'], None),
('11. Migration et terminal', '11. Migration and terminal',
 ['GridCodes Migration analyse les fichiers localement, présente les changements et permet d’exporter le résultat. Relire le rapport avant tout transfert volontaire sur la borne ; conserver les sources originales.',
  'Le terminal intégré sert aux commandes de diagnostic adaptées au banc. Vérifier le titre/cible et le résultat. Éviter les programmes interactifs non pris en charge ; ne pas exécuter une maintenance concurrente à une séquence.',
  'Restart services et Reboot device exigent leurs confirmations, notamment câble de charge débranché selon le dialogue. Attendre la fin du redémarrage et vérifier la connexion avant la suite du test.'],
 ['GridCodes Migration analyzes local files, reviews changes and exports the result. Review its report before deliberately uploading to the charger; retain original inputs.',
  'The integrated terminal supports diagnostic commands suitable for the bench. Check title/target and outcome. Avoid unsupported interactive programs and maintenance competing with a sequence.',
  'Restart services and Reboot device require their confirmations, including unplugging the charging cable as directed. Wait for restart completion and verify connection before continuing.'], None),
('12. Simulation, affichage et fin de session', '12. Simulation, display and session end',
 ['Tools → Start local simulator and connect ou Connect to local simulator permet des essais hors borne. Le titre et le bandeau SIMULATION signalent ce mode ; il ne valide pas les comportements physiques d’une borne réelle.',
  'View permet Flatly ou Darkly. Les fenêtres secondaires s’ouvrent sur le moniteur de leur parent. Sur petit écran, les panneaux peuvent défiler ; les logs gardent une zone réservée d’au moins cinq lignes. Garder une taille de caractères lisible plutôt que réduire le zoom pour tout faire tenir.',
  'Terminer ou arrêter les séquences, stopper les captures, attendre les transferts, puis Disconnect ou Exit. Conserver les preuves utiles dans le dossier export unique de l’application.'],
 ['Tools → Start local simulator and connect or Connect to local simulator supports offline testing. The title and SIMULATION banner identify this mode; it does not validate physical behavior on a real charger.',
  'View selects Flatly or Darkly. Secondary windows open on their parent monitor. On small screens, panels may scroll while logs retain at least five reserved lines. Keep readable font sizing rather than shrinking zoom simply to fit everything.',
  'Finish or stop sequences, stop captures and wait for transfers, then Disconnect or Exit. Keep required evidence in the application’s single export folder.'], None),
('13. Construction, dépannage et documents livrés', '13. Build, troubleshooting and delivery documents',
 ['Sur le PC de compilation, fermer RBM et lancer build_rbm.ps1 après une mise à jour Git réussie. Python 3.10–3.14 est accepté ; 3.12 est recommandé. Le script privilégie RBM_PYTHON, puis .venv-build, puis .venv, et installe les dépendances manquantes.',
  'Le contrôle qualité précède la construction en staging. Les bibliothèques Tcl/Tk sont incluses et l’exécutable doit réussir [OK] Packaged Tcl/Tk startup avant publication. Le dossier final est dist/RBM ; l’ancienne version est conservée en sauvegarde.',
  'Une erreur « Can’t find a usable tk.tcl » impose de vérifier/reconstruire la livraison complète. Ne pas copier des DLL ou scripts d’une autre version Python au hasard. Le spec généré reste en staging et ne modifie plus RBM.spec suivi par Git.',
  'Si Git bloque sur un ancien RBM.spec local, le sauvegarder séparément avant pull. Si Move-Item indique un fichier utilisé, fermer l’application et les terminaux dans dist/RBM. Ne pas contourner les tests de build.',
  'Le dossier documents de la portable contient uniquement les deux documents V18 FR et les deux documents V18 EN : guide et plan de validation. Les fichiers V15–V17 du dépôt sont des archives. Ce guide n’atteste pas de résultats de validation sur un banc particulier.'],
 ['On the build PC, close RBM and run build_rbm.ps1 after a successful Git update. Python 3.10–3.14 is accepted; 3.12 is recommended. The script prefers RBM_PYTHON, then .venv-build, then .venv, and installs missing dependencies.',
  'Quality checks precede the staging build. Tcl/Tk libraries are included and the executable must pass [OK] Packaged Tcl/Tk startup before publication. Output is dist/RBM and the earlier version is kept as a backup.',
  'A “Can’t find a usable tk.tcl” error requires checking/rebuilding the complete package. Do not randomly copy DLLs or scripts from another Python version. Generated specs stay in staging and no longer overwrite the tracked RBM.spec.',
  'If Git is blocked by an older local RBM.spec, save that file separately before pulling. If Move-Item reports a file in use, close RBM and terminals located inside dist/RBM. Do not bypass build checks.',
  'The portable documents folder contains only two V18 FR and two V18 EN documents: guide and validation plan. Repository V15–V17 files are archives. This guide does not certify validation results on a particular bench.'], None),
]

# New V18 cases complement the original campaign T01–T114 without inventing results.
CASES = [
('T120', 'Profils : ajout et annulation', 'Profiles: add and cancel',
 'Sans borne connectée, ouvrir + Add. Renseigner un profil puis Close ; rouvrir et Save.',
 'With no charger connected, open + Add. Fill a profile and Close; reopen and Save.',
 'Close ne modifie pas machines.ini ; Save crée un profil relisible sans altérer le mot de passe, y compris avec %. Aucun démarrage SSH implicite.',
 'Close leaves machines.ini unchanged; Save persists a reloadable profile without changing the password, including %. No implicit SSH startup.'),
('T121', 'Changement de session', 'Session switching',
 'Connecter deux bornes de test différentes. Alterner la sélection ; envoyer une commande autorisée sur une seule cible.',
 'Connect two different test chargers. Switch selection and issue a permitted command to only one target.',
 'La cible du titre, les fichiers et les journaux correspondent à la sélection. Une sélection ne reconnecte pas une session existante ; aucune commande ne part vers l’autre borne.',
 'Title, files and logs match selection. Selection does not reconnect an existing session; no command is sent to the other charger.'),
('T122', 'Protection des profils occupés', 'Busy-profile protection',
 'Tenter Edit et Delete sur une borne connectée ou pendant transfert/séquence, puis réessayer après déconnexion et fin des opérations.',
 'Attempt Edit and Delete while connected or during transfer/sequence; retry after disconnection and operation completion.',
 'Modification/suppression refusée pendant l’activité. Après déconnexion, changer l’IP conserve utilisateur et mot de passe ; Delete reste confirmé.',
 'Edits/deletion are blocked during activity. After disconnection, changing IP preserves username/password; Delete still requires confirmation.'),
('T123', 'Profils invalides ou modifiés ailleurs', 'Invalid or externally changed profiles',
 'Sur une copie de test, charger un machines.ini invalide ; modifier ensuite le fichier hors RBM avant une sauvegarde.',
 'On a test copy, load an invalid machines.ini; then change it externally before a save.',
 'Erreur explicite et conservation des données ; aucun écrasement silencieux. Rechargement après redémarrage avec fichier corrigé.',
 'Explicit error and retained data; no silent overwrite. Corrected data reloads after restart.'),
('T124', 'Bonjour PBX et services', 'Bonjour PBX and services',
 'Sur le même réseau, annoncer SSH/SFTP et _charging-station._tcp ; ouvrir Discover devices, attendre la fin puis tester les deux filtres.',
 'On the same network advertise SSH/SFTP and _charging-station._tcp; open Discover devices, wait and test both filters.',
 'Charging stations regroupe les IP éligibles ; All services affiche aussi les autres équipements. Nom, IP, service et port correspondent aux annonces, sans authentification automatique.',
 'Charging stations groups eligible IPs; All services also lists other equipment. Name, IP, service and port match announcements with no automatic authentication.'),
('T125', 'Use this IP et conservation des identifiants', 'Use this IP and credential preservation',
 'Depuis un formulaire déconnecté, choisir une IP détectée. Vérifier les champs avant Save et tester aussi Close.',
 'From a disconnected form, choose a detected IP. Inspect fields before Save and also test Close.',
 'Seule l’adresse est préremplie ; port, utilisateur et mot de passe restent inchangés. Aucun profil n’est enregistré sans Save.',
 'Only the address is prefilled; port, username and password remain unchanged. No profile is saved without Save.'),
('T126', 'Bonjour filtré, vide et fermeture', 'Filtered/empty Bonjour and closing',
 'Tester sur un réseau sans annonce ou avec multicast bloqué. Fermer pendant la recherche puis rouvrir et Refresh.',
 'Test with no advertisements or blocked multicast. Close during browsing, reopen and Refresh.',
 'Message compréhensible, UI réactive, fermeture sans erreur tardive. Aucun contournement du pare-feu ; saisie IP manuelle disponible.',
 'Useful message, responsive UI and no late error after close. No firewall bypass; manual IP entry remains available.'),
('T127', 'Diagnostic TCP/SSH', 'TCP/SSH diagnostic',
 'Run diagnostic avec cible valide, nom non résolu, port refusé et délai réseau ; laisser le login décoché.',
 'Run diagnostic for a valid target, unresolved name, refused port and network timeout; keep login unchecked.',
 'Résultats cohérents avec chaque cas, sans tentative de mot de passe ni modification de la session/reconnexion active. Ready seul n’est pas un résultat de test.',
 'Results match each condition, without password attempts or active-session/reconnect changes. Ready alone is not a test result.'),
('T128', 'Login facultatif et clé serveur', 'Optional login and server key',
 'Cocher le login puis lancer une fois avec identifiants valides, invalides et clé inconnue sur des cibles de test.',
 'Enable login and run once for valid credentials, invalid credentials and an unknown key on test targets.',
 'Une tentative par clic, résultat d’authentification compréhensible, aucune clé inconnue acceptée par le diagnostic. Aucun mot de passe dans le résultat affiché.',
 'One attempt per click, understandable authentication result and no unknown key accepted by diagnostics. No password appears in displayed results.'),
('T129', 'Review : comparaison et annulation', 'Review: compare and cancel',
 'Modifier un fichier UTF-8 de test. Compare puis Close ; Save puis Close. Comparer les octets distants avant/après.',
 'Edit a UTF-8 test file. Compare then Close; Save then Close. Compare remote bytes before/after.',
 'Différences visibles et accents lisibles ; aucune écriture distante ou nouvelle sauvegarde de review après annulation.',
 'Visible changes and readable accents; cancellation causes no remote write or new review backup.'),
('T130', 'Sauvegarde locale choisie', 'Selected local backup',
 'Save avec la case Save backup and review in export/review cochée, puis Upload sur un fichier existant.',
 'Save with Save backup and review in export/review checked, then Upload to an existing file.',
 'Original exact, edited.txt, review.diff et context.json dans un dossier daté export/review. Contexte sans identifiants SSH ; aucune nouvelle copie backup sur la borne.',
 'Exact original, edited.txt, review.diff and context.json in a dated export/review folder. Context has no SSH credentials; no new remote backup copy.'),
('T131', 'Envoi sans sauvegarde', 'Upload without backup',
 'Décocher la sauvegarde, noter l’arborescence export/review puis Upload.',
 'Uncheck backup, record the export/review tree and Upload.',
 'Fichier modifié envoyé ; aucun téléchargement d’original ni nouveau dossier de review. La disponibilité des autres fonctions reste inchangée.',
 'Edited file uploads; no original download or new review folder. Other functions retain their availability.'),
('T132', 'Échec de sauvegarde et d’envoi', 'Backup and upload failure',
 'Avec sauvegarde cochée, simuler un téléchargement échoué ou un export non inscriptible ; puis tester un échec SCP après sauvegarde réussie.',
 'With backup checked, simulate failed download or unwritable export; then test SCP failure after successful backup.',
 'Échec de sauvegarde : aucun upload et erreur visible. Échec d’upload ultérieur : sauvegarde locale conservée. L’état occupé se libère après résultat.',
 'Backup failure blocks upload and reports an error. Later upload failure retains the local backup. Busy state clears after completion.'),
('T133', 'Save As et destination nouvelle', 'Save As and new destination',
 'Tester Save As vers un nouveau nom puis vers un fichier existant ; accepter/refuser les confirmations.',
 'Test Save As to a new name and an existing destination; accept/refuse confirmations.',
 'La revue montre le contenu complet. Une destination existante reste protégée par confirmation ; une destination nouvelle n’est pas déclarée sauvegardée comme original dans context.json.',
 'Review shows full content. Existing destinations retain confirmation; new destinations are not reported as having an original backup in context.json.'),
('T134', 'Mode Idle et isolation', 'Idle mode and isolation',
 'Sur deux sessions de test, lancer Mode Idle sur une seule. Tester hors connexion et pendant séquence.',
 'With two test sessions, run Mode Idle on only one. Also test disconnected and during a sequence.',
 'Commande Idle vers la seule cible concernée ; actions répétées protégées, indisponibilité pendant les états interdits. Distinguer succès de commande et état physique mesuré.',
 'Idle targets only the intended session; repeated actions are guarded and prohibited states block it. Distinguish command success from measured physical state.'),
('T135', 'Petits écrans, zoom et thèmes', 'Small screens, scaling and themes',
 'Tester Flatly/Darkly à 100/150/200 %, écran compact puis redimensionnement : profils, diagnostic, découverte, Review, Energy, Migration et séquence.',
 'Test Flatly/Darkly at 100/150/200%, compact display and resizing: profiles, diagnostic, discovery, Review, Energy, Migration and sequence.',
 'Boutons utiles visibles ou accessibles, Run diagnostic/Upload/Close non masqués, texte lisible, logs principaux ≥5 lignes et progression/journal de séquence accessibles.',
 'Required controls visible or reachable, Run diagnostic/Upload/Close not hidden, readable text, main logs ≥5 lines and reachable sequence progress/log.'),
('T136', 'Deux moniteurs', 'Two monitors',
 'Déplacer RBM sur chaque moniteur, dont un à gauche/au-dessus si possible, puis ouvrir Network, Energy, Review et diagnostic.',
 'Move RBM to each monitor, including one to the left/above if available, then open Network, Energy, Review and diagnostics.',
 'Chaque fenêtre apparaît sur l’écran du parent dans sa zone utile, sans être forcée vers l’écran principal. Noter résolutions et zoom Windows.',
 'Each window opens in its parent monitor work area rather than being forced to the primary display. Record resolutions and Windows scaling.'),
('T137', 'Portable et Tcl/Tk', 'Portable and Tcl/Tk',
 'Construire avec build_rbm.ps1, vérifier le probe Tk, copier tout le dossier dans un nouvel emplacement puis sur un PC sans Python.',
 'Build with build_rbm.ps1, check the Tk probe, copy the complete folder to a new location and then to a PC without Python.',
 'Le build affiche [OK] Packaged Tcl/Tk startup ; RBM démarre avec _internal complet. Une ressource Tk manquante bloque le contrôle de livraison ; ancien dist conservé en cas d’échec avant publication.',
 'Build reports [OK] Packaged Tcl/Tk startup; RBM starts with complete _internal data. A missing Tk resource fails delivery checks; previous dist is retained on pre-publication failure.'),
('T138', 'Compte standard et réseau', 'Standard account and network policy',
 'Exécuter depuis un dossier inscriptible en compte standard ; tester SSH autorisé puis découverte avec règles réseau autorisées/refusées.',
 'Run from a writable folder as a standard user; test permitted SSH and discovery with allowed/blocked network rules.',
 'Pas de dépendance systématique à l’élévation ; restrictions réseau expliquées sans désactivation du pare-feu. Une découverte bloquée ne rend pas obligatoire la recherche pour saisir une IP.',
 'No routine elevation dependency; network restrictions are explained without disabling the firewall. Blocked discovery does not prevent manual IP entry.'),
('T139', 'Documents, exports et capture', 'Documents, exports and capture',
 'Vérifier quatre DOCX V18 FR/EN dans la portable. Démarrer/arrêter une capture d’incident et une recherche globale de logs ; sauvegarder une review.',
 'Check four V18 FR/EN DOCX files in the portable folder. Start/stop incident recording and global log search; save a review.',
 'Documents cohérents avec la version, export/incident et export/review sous le même export de l’application ; capture arrêtée proprement, preuves liées à la bonne cible.',
 'Documents match the version, export/incident and export/review share the application export root; recording stops cleanly and evidence matches the target.'),
]


def decorate(doc, language, title):
    section = doc.sections[0]
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    section.top_margin = section.bottom_margin = Cm(1.8)
    section.left_margin = section.right_margin = Cm(2)
    normal = doc.styles['Normal']
    normal.font.name = 'Calibri'; normal.font.size = Pt(10.5)
    normal.paragraph_format.space_after = Pt(6)
    for name in ('Heading 1', 'Heading 2', 'Heading 3'):
        doc.styles[name].font.name = 'Calibri'
        doc.styles[name].font.color.rgb = RGBColor.from_string('263E55')
    seen = set()
    for part in doc.sections:
        for header in (part.header, part.first_page_header, part.even_page_header):
            if header._element in seen:
                continue
            seen.add(header._element)
            for child in list(header._element):
                header._element.remove(child)
            paragraph = header.add_paragraph('RBM V18 | ' + title)
            for run in paragraph.runs:
                run.font.size = Pt(9)
        for footer in (part.footer, part.first_page_footer, part.even_page_footer):
            if footer._element in seen:
                continue
            seen.add(footer._element)
            for child in list(footer._element):
                footer._element.remove(child)
            paragraph = footer.add_paragraph('V18 • RAISSI Nabil | ')
            field = OxmlElement('w:fldSimple'); field.set(qn('w:instr'), 'PAGE'); paragraph._p.append(field)
            for run in paragraph.runs:
                run.font.size = Pt(9)
    doc.core_properties.title = 'RBM V18 — ' + title
    doc.core_properties.author = 'RAISSI Nabil'
    doc.core_properties.subject = 'Remote Borne Control Interface — V18'
    doc.core_properties.version = '18.0.0'
    doc.core_properties.modified = datetime.now(timezone.utc)
    doc.core_properties.language = 'fr-FR' if language == 'FR' else 'en-GB'


def guide(language):
    fr = language == 'FR'
    doc = Document()
    title = 'Guide utilisateur pas à pas' if fr else 'Step-by-step user guide'
    decorate(doc, language, title)
    doc.add_heading('REMOTE BORNE CONTROL', 0)
    doc.add_heading('V18 — ' + title, 1)
    doc.add_paragraph('AVL • Renault Group • RAISSI Nabil')
    doc.add_paragraph('Version application : 18.0.0 | Révision documentaire : V18-1' if fr else 'Application version: 18.0.0 | Document revision: V18-1')
    doc.add_paragraph('Les libellés de commandes sont conservés en anglais pour correspondre à l’interface.' if fr else 'Command labels match the English application interface.')
    doc.add_heading('Évolutions depuis V17.2' if fr else 'Changes since V17.2', 2)
    doc.add_paragraph('Profils multiples ; découverte Bonjour PBX/charging-station ; diagnostic TCP/SSH ; Mode Idle ; comparaison et sauvegarde locale facultative ; contraste, petits écrans et multi-moniteurs ; build portable avec Tcl/Tk vérifié.' if fr else 'Multiple profiles; PBX/charging-station Bonjour discovery; TCP/SSH diagnostic; Idle; comparison and optional local backup; contrast, small screens and multi-monitor placement; portable build with verified Tcl/Tk.')
    doc.add_heading('Sommaire' if fr else 'Contents', 2)
    for section in SECTIONS:
        doc.add_paragraph(section[0 if fr else 1])
    doc.add_page_break()
    for fr_title, en_title, fr_body, en_body, image in SECTIONS:
        doc.add_heading(fr_title if fr else en_title, 1)
        for paragraph in fr_body if fr else en_body:
            doc.add_paragraph(paragraph)
        if image:
            path = ROOT / 'docs/previews' / image
            if path.exists():
                doc.add_picture(str(path), width=Cm(16))
                caption = doc.add_paragraph('Illustration de l’interface sous Linux ; données d’exemple, résultats réseau simulés. Le rendu Windows peut différer.' if fr else 'Linux interface illustration; example data and simulated network results. Windows rendering may differ.')
                caption.style = 'Caption'
    return doc


def all_paragraphs(doc):
    yield from doc.paragraphs
    for table in doc.tables:
        seen = set()
        for row in table.rows:
            for cell in row.cells:
                if cell._tc in seen:
                    continue
                seen.add(cell._tc)
                yield from cell.paragraphs
    for section in doc.sections:
        yield from section.header.paragraphs
        yield from section.footer.paragraphs


def plan(language):
    fr = language == 'FR'
    suffix = '' if fr else '_EN'
    source = ROOT / f'src/documents/{language}/RBM_V17_Campaign_Validation_Plan{suffix}.docx'
    doc = Document(source)
    if 'Table Grid' not in doc.styles:
        doc.styles.element.append(deepcopy(Document().styles['Table Grid'].element))
    for paragraph in all_paragraphs(doc):
        text = paragraph.text
        updated = text.replace('17.0.0', '18.0.0').replace('V17', 'V18').replace('Version 17', 'Version 18')
        updated = updated.replace('RemoteBorneManager.exe', 'RBM.exe').replace('Host key auto', 'Vérification clé serveur' if fr else 'Server-key verification')
        updated = updated.replace('Startup time <3 s.', 'Record startup time on the test PC.')
        updated = updated.replace('Temps de démarrage <3 s.', 'Relever le temps de démarrage sur le PC de test.')
        if updated != text:
            paragraph.text = updated
    # Update changed baseline workflows, keeping all other original test cases.
    corrections = {
        'T02': (('Charger config.ini et config/machines.ini, puis vérifier les profils avant Connect.', 'La configuration et les profils valides sont lus sans connexion implicite ; un fichier invalide est signalé sans écrasement.') if fr else ('Load config.ini and config/machines.ini, then inspect profiles before Connect.', 'Valid configuration and profiles load without implicit connection; invalid profiles are reported without overwrite.')),
        'T14': (('Borne connectée : tenter Edit du profil. Déconnecter, modifier l’IP puis Save et Connect.', 'Modification refusée tant que la session est connectée/occupée. Après Save, seule la nouvelle cible est utilisée ; les identifiants sont conservés.') if fr else ('While connected, try profile Edit. Disconnect, edit IP, Save and Connect.', 'Editing is blocked while connected/busy. After Save, only the new target is used and credentials are preserved.')),
        'T30': (('Sélectionner GridCodes.properties → Edit → modifier → Save → Review → choisir la sauvegarde locale → Upload.', 'Review précède le remplacement. Close annule. La sauvegarde facultative va dans export/review, jamais sur la borne ; erreur de sauvegarde bloque l’envoi. Redémarrage seulement si confirmé.') if fr else ('Select GridCodes.properties → Edit → modify → Save → Review → choose local backup → Upload.', 'Review precedes replacement. Close cancels. Optional backup goes to export/review, never to the charger; backup failure blocks upload. Services restart only if confirmed.')),
    }
    for table in doc.tables:
        heading = table.cell(0, 0).text.strip() if table.rows else ''
        match = re.match(r'(T\d+)\s*[–-]', heading)
        if match and match.group(1) in corrections:
            steps, expected = corrections[match.group(1)]
            for row in table.rows:
                if len(row.cells) < 2:
                    continue
                label = row.cells[0].text.strip()
                if label in ('Étapes', 'Steps'):
                    row.cells[-1].text = steps
                elif label in ('Résultat attendu', 'Expected Result'):
                    row.cells[-1].text = expected
                elif label in ('Pré-conditions', 'Preconditions') and match.group(1) == 'T14':
                    row.cells[-1].text = 'Profil de test enregistré.' if fr else 'Saved test profile.'
    doc.add_page_break()
    doc.add_heading('Extension V18 — exécution et preuves' if fr else 'V18 extension — execution and evidence', 1)
    doc.add_paragraph('Ce plan décrit des contrôles à exécuter ; il ne constitue pas un compte rendu de validation. Reporter les résultats de campagne et leurs preuves, sans déduire une validation matérielle des seuls tests automatiques ou du simulateur.' if fr else 'This plan defines checks to execute, not a validation report. Record campaign outcomes and evidence; automated tests and simulator runs alone do not establish hardware validation.')
    form = doc.add_table(rows=0, cols=2); form.style = 'Table Grid'
    fields = ['Commit / version portable', 'Windows / compte / profil réseau', 'PC / écrans / résolution / zoom', 'Borne / firmware / IP / port', 'Opérateur / date / référence campagne', 'Résultats / anomalies / preuves'] if fr else ['Commit / portable version', 'Windows / account / network profile', 'PC / monitors / resolution / scaling', 'Charger / firmware / IP / port', 'Operator / date / campaign reference', 'Outcomes / issues / evidence']
    for field in fields:
        cells = form.add_row().cells; cells[0].text = field; cells[1].text = '____________________________'
    doc.add_paragraph('Les cas T01–T114 sont conservés comme socle de régression ; T02, T14 et T30 suivent le flux V18. Les cas T120–T139 complètent ce socle. Utiliser uniquement des fichiers et équipements de test autorisés.' if fr else 'T01–T114 remain the regression baseline; T02, T14 and T30 follow the V18 workflow. T120–T139 extend the baseline. Use only authorized test files and equipment.')
    for id_, fr_title, en_title, fr_steps, en_steps, fr_expected, en_expected in CASES:
        doc.add_heading(id_ + ' — ' + (fr_title if fr else en_title), 2)
        table = doc.add_table(rows=0, cols=2); table.style = 'Table Grid'
        for label, value in [
            ('Étapes' if fr else 'Steps', fr_steps if fr else en_steps),
            ('Résultat attendu' if fr else 'Expected result', fr_expected if fr else en_expected),
            ('Résultat' if fr else 'Result', '☐ Non exécuté  ☐ OK  ☐ KO  ☐ Non applicable' if fr else '☐ Not executed  ☐ PASS  ☐ FAIL  ☐ Not applicable'),
            ('Preuves / anomalies' if fr else 'Evidence / issues', '________________________________')]:
            cells = table.add_row().cells; cells[0].text = label; cells[1].text = value
        for index, row in enumerate(table.rows):
            row._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    paragraph.paragraph_format.keep_with_next = index < len(table.rows) - 1
    decorate(doc, language, 'Plan de validation campagne' if fr else 'Campaign validation plan')
    return doc


def main():
    for language in ('FR', 'EN'):
        suffix = '' if language == 'FR' else '_EN'
        for stem, document in [('Client_Guide_Step_By_Step', guide(language)), ('Campaign_Validation_Plan', plan(language))]:
            filename = f'RBM_V18_{stem}{suffix}.docx'
            source = ROOT / 'src/documents' / language / filename
            source.parent.mkdir(parents=True, exist_ok=True)
            document.save(source)
            destination = ROOT / 'documents' / language / filename
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, destination)
            print(source.relative_to(ROOT))


if __name__ == '__main__':
    main()
