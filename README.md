# OpenDNC

OpenDNC est une base logicielle Windows destinée à la gestion et au transfert
sécurisé de programmes d'usinage vers des machines-outils à commande numérique.

Le projet est conçu pour être **copié et adapté machine par machine**. Le dépôt
OpenDNC constitue la base commune ; chaque machine possède ensuite son propre
dépôt indépendant, par exemple `OpenDNC-SOMAB250` ou `OpenDNC-Machine02`.

```text
Base OpenDNC
    |
    +-- copie / fork --> OpenDNC-SOMAB250  (version et installateur propres)
    |
    +-- copie / fork --> OpenDNC-Machine02 (version et installateur propres)
```

Chaque dépôt machine peut évoluer à son rythme et rester compatible avec une
génération donnée de machine ou de commande numérique. Il n'existe pas
d'assemblage automatique entre un dépôt Core et un dépôt de configuration
externe : une copie du logiciel correspond à une machine.

## Objectifs

- Gestion sécurisée des programmes d'usinage : copie locale contrôlée par
  empreinte SHA-256, sans modification du fichier d'origine.
- Utilisation en atelier, sur PC Windows hors ligne.
- Installation et mise à jour manuelles par installateur Windows autonome.
- Identité et paramètres adaptés à chaque machine sans dupliquer le
  développement fonctionnel en amont.
- Préservation systématique des programmes, journaux, historiques et
  paramètres locaux lors des mises à jour.
- Architecture extensible pour les futurs échanges RS232 et le drip-feed, sans
  inventer de protocole ni de paramètres de commande numérique.

## Fonctionnalités opérationnelles

- Interface graphique sombre et industrielle (PySide6).
- Chargement de la configuration machine depuis `config/`.
- Validation stricte du manifeste, des paramètres par défaut et des
  fonctionnalités activées.
- Surcharges locales persistantes dans les données utilisateur, prioritaires
  sur les valeurs livrées.
- Exploration récursive du NAS avec recherche et filtrage par extensions.
- Gestion des indisponibilités réseau, des chemins absents et des erreurs de
  permission avec messages explicites.
- Copie sécurisée vers le stockage local :
  - copie en flux vers `Temp/` ;
  - calcul SHA-256 de la source et de la copie ;
  - comparaison et contrôle de stabilité de la source ;
  - remplacement atomique dans `Programs/` ;
  - conservation du programme actif précédent en cas d'échec.
- Suivi du programme actif et enregistrement des métadonnées.
- Historique JSON Lines et journalisation rotative.
- Visualiseur ISO en lecture seule : numéros de ligne, taille, encodage,
  recherche, navigation par pages pour les fichiers volumineux.
- Page À propos avec versions du Core, du profil machine, commit, numéro de
  build, date de compilation et modules.
- Validation de configuration, scripts de compilation PyInstaller et Inno
  Setup, workflows GitHub Actions.

## Fonctionnalités prévues ou non activées

- Transfert RS232 classique, réception et drip-feed : architecture de pilotes
  présente, mais aucune transmission réelle n'est implémentée dans cette
  version. Les fonctionnalités `serial_transfer` et `drip_feed` sont refusées
  si elles sont activées dans `features.json`.
- Pilotes spécifiques aux commandes numériques (NUM, Fanuc, Siemens) : interface
  commune définie, aucun pilote réel fourni.
- Site Internet vitrine : dépôt indépendant prévu, non nécessaire au
  fonctionnement du logiciel.
- Mise à jour automatique : volontairement absente. La mise à jour est
  manuelle et hors ligne.

## Architecture

```text
OpenDNC/
├── config/
│   ├── machine.json          Manifeste de la machine
│   ├── defaults.json         Valeurs par défaut livrées
│   └── features.json         Fonctionnalités activées
├── assets/
│   ├── logo.svg              Logo personnalisable par machine
│   └── app.ico               Icône Windows
├── src/opendnc/
│   ├── app.py                Point d'entrée graphique
│   ├── config/               Validation, chemins, surcharges, migrations
│   ├── core/                 NAS, copie sécurisée, SHA-256, état, historique
│   ├── communication/        Interface de pilotes et pilote désactivé
│   └── ui/                   Fenêtre principale, visualiseur, paramètres
├── packaging/
│   ├── OpenDNC.spec          Spécification PyInstaller
│   ├── installer.iss         Script Inno Setup
│   └── entrypoint.py         Point d'entrée du binaire
├── tools/
│   ├── validate_profile.py   Validation du profil machine
│   ├── build_metadata.py     Génération de build_info.json
│   ├── build_installer.py    Compilation exe + installateur
│   ├── check_project.py      Contrôles de cohérence
│   ├── check_version.py      Contrôle tag / version
│   └── run_tests.py          Lanceur de tests
├── tests/                    Tests automatisés sans machine réelle
├── docs/                     Documentation technique
└── .github/workflows/        Tests, compilation Windows, publication
```

Chaque dépôt machine reprend cette arborescence et personnalise en priorité
`config/`, `assets/`, `src/opendnc/version.py`, la documentation et le nom du
dépôt. Les noms de machine et chemins NAS ne sont jamais codés en dur dans le
code.

## Configuration et données

Trois niveaux sont distingués :

1. Valeurs internes du logiciel et valeurs livrées dans `config/`.
2. Surcharges locales du poste dans
   `Documents/OpenDNC/Config/overrides.json`.
3. Données utilisateur dans `Documents/OpenDNC/` :

```text
Documents/OpenDNC/
├── Programs/   Programmes copiés localement
├── History/    Historique des opérations
├── Logs/       Journaux applicatifs
├── Config/     Surcharges locales et état du programme actif
├── Temp/       Copies temporaires supprimées après contrôle
└── Backups/    Sauvegardes avant migration
```

Les valeurs locales ont priorité sur les valeurs livrées. Lors d'une mise à
jour, seules les valeurs livrées sont remplacées ; les surcharges locales et
les données utilisateur restent intactes. Une réinitialisation de paramètre
est possible depuis les paramètres locaux, après confirmation explicite.

## Technologies

- Python 3.12 ou supérieur.
- PySide6 pour l'interface graphique.
- PySerial déclaré pour les évolutions de communication (non utilisé pour
  l'instant).
- Bibliothèque standard : `pathlib`, `shutil`, `hashlib`, `logging`, `json`.
- PyInstaller pour l'exécutable Windows autonome.
- Inno Setup 6 pour l'installateur Windows.

Les dépendances sont déclarées dans `requirements.txt` et
`requirements-dev.txt`.

## Installation développeur

Sous Windows, avec Python 3.12 installé :

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m pip install -e .
python -m opendnc
```

En développement sans installation du paquet :

```powershell
$env:PYTHONPATH = "src"
python -m opendnc
```

Le chargement de la configuration peut être vérifié sans lancer l'interface :

```powershell
python tools/validate_profile.py
```

## Tests

Les tests n'ont pas besoin de machine réelle ni de NAS physique ; les erreurs
réseau sont simulées.

```powershell
python tools/run_tests.py
python tools/check_project.py
python -m compileall -q src tools tests packaging
```

Ils couvrent notamment la configuration, les compatibilités de version, les
surcharges locales, les migrations avec sauvegarde, le NAS indisponible, la
copie locale, SHA-256, les fichiers invalides, les noms accentués, les gros
fichiers, la conservation du programme actif, le visualiseur ISO et la
préservation des données lors d'une mise à jour simulée.

## Création d'une configuration machine

1. Copier ou utiliser ce dépôt comme modèle pour créer
   `OpenDNC-NomMachine`.
2. Adapter `config/machine.json` : identifiant, nom affiché, constructeur,
   modèle, commande numérique, version de profil.
3. Adapter `config/defaults.json` : chemin NAS, extensions, dossier de
   stockage local.
4. Adapter `config/features.json` sans activer de fonction non implémentée.
5. Remplacer éventuellement `assets/logo.svg` et `assets/app.ico`.
6. Mettre à jour `src/opendnc/version.py`, `pyproject.toml` et la documentation
   machine.
7. Valider avec `python tools/validate_profile.py` puis exécuter les tests.
8. Lancer le workflow manuel `build-windows.yml` pour compiler et publier
   l'installateur.

Ne jamais placer de secret, mot de passe ou information sensible dans un dépôt
machine. La procédure détaillée est dans `docs/MACHINE.md`.

## Compilation Windows

Prérequis : Windows x64, Python 3.12, dépendances de développement et Inno
Setup 6.

```powershell
python tools/build_installer.py `
  --build-number 12 `
  --core-commit (git rev-parse HEAD) `
  --profile-commit (git rev-parse HEAD)
```

Le script valide le profil, génère `build/build_info.json`, appelle PyInstaller
puis Inno Setup, et produit dans `build/installer/` :

- `OpenDNC-Setup-<MACHINE>-<version>.exe` ;
- le fichier `.sha256` associé ;
- `build_info.json`.

Sur un système non Windows, seul `--metadata-only` est disponible pour générer
`build_info.json`. Aucune version n'est récupérée automatiquement pendant la
compilation : seuls les fichiers du dépôt courant sont utilisés.

## Publication et mise à jour hors ligne

1. Dans GitHub Actions, lancer manuellement le workflow
   `build-windows.yml` (« Run workflow »). Renseigner le champ `version`
   (par exemple `1.2.0` ou `v1.2.0`) et, si besoin, le numéro de build. Si le
   champ `version` est vide, la version de `src/opendnc/version.py` est
   utilisée.
2. Le workflow applique la version demandée, déduit le tag `v<version>`,
   vérifie la version, lance les tests, compile et crée ou met à jour la
   release GitHub avec l'installateur `.exe`, son empreinte SHA-256 et
   `build_info.json`. Pour garder le dépôt cohérent, reporter la version
   publiée dans `src/opendnc/version.py` et `pyproject.toml`.
   Aucune publication automatique n'est déclenchée par un tag.
3. Télécharger l'installateur sur un poste connecté, le copier sur une clé USB
   ou un support local, puis l'exécuter sur le PC machine hors ligne.
4. L'installateur remplace les fichiers applicatifs et les valeurs par défaut
   tout en conservant les surcharges locales et les données utilisateur.
5. La désinstallation propose une suppression optionnelle des données
   utilisateur, désactivée par défaut.

Aucun mécanisme de mise à jour automatique n'est intégré. Le détail est dans
`docs/RELEASE.md`.

## Limitations connues

- Aucune transmission RS232 réelle ni aucun drip-feed.
- Aucun pilote de commande numérique spécifique fourni.
- Le modèle exact de la commande NUM de la première machine (SOMAB 250) reste
  à identifier avant toute étude de liaison série.
- L'installateur et l'exécutable doivent être compilés et validés sous
  Windows ; seuls les tests Python et la génération de métadonnées sont
  vérifiables sous Linux.
- La licence du projet n'est pas encore définie ; elle est affichée comme
  « Non spécifiée » dans la page À propos.

## Documentation

- `docs/ARCHITECTURE.md` : architecture, flux de données et découpage modules.
- `docs/MACHINE.md` : création et personnalisation d'un dépôt machine.
- `docs/COMMUNICATION.md` : cadre des futures communications RS232.
- `docs/DEVELOPER.md` : développement, configuration, migrations, tests, build.
- `docs/RELEASE.md` : publication, mise à jour hors ligne et exploitation.

## Licence

Licence non définie à ce stade. Le champ `license` de `config/machine.json`
permet de préciser la mention affichée dans la page À propos.
