# Guide développeur

## Environnement

- Python 3.12 ou supérieur.
- Windows conseillé pour l'interface et obligatoire pour PyInstaller/Inno Setup.
- Installation :

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt -r requirements-dev.txt
```

Lancement en développement :

```powershell
$env:PYTHONPATH = "src"
python -m opendnc
```

## Carte du code

- `opendnc/app.py` : création de `QApplication`, chargement de la
  configuration, journalisation, lancement de `MainWindow`.
- `opendnc/config/models.py` : dataclasses, constantes de fonctionnalités,
  versions, `BuildInfo`.
- `opendnc/config/profile.py` : lecture JSON, validation du manifeste, des
  valeurs par défaut, des fonctionnalités et compatibilité de version.
- `opendnc/config/paths.py` : racine des ressources, dossier utilisateur,
  arborescence `Documents/OpenDNC`.
- `opendnc/config/overrides.py` : liste blanche des surcharges, validation,
  migration avec sauvegarde, écriture atomique.
- `opendnc/config/service.py` : façade configuration + chemins + surcharges.
- `opendnc/core/programs.py` : exploration NAS et copie sécurisée.
- `opendnc/core/hashing.py` : SHA-256 et copie en flux.
- `opendnc/core/history.py`, `core/state.py` : historique et programme actif.
- `opendnc/core/text_program.py` : lecture en lecture seule et recherche.
- `opendnc/core/build_info.py` : lecture de `build_info.json`.
- `opendnc/communication/` : interface de pilotes et pilote désactivé.
- `opendnc/ui/` : thème, fenêtre principale, workers, visualiseur ISO,
  paramètres, page À propos.

## Validation de configuration

Le chargement échoue avec un message explicite (`ConfigError`) si :

- un fichier est absent, illisible ou contient un JSON invalide ;
- un champ obligatoire manque ou une clé inconnue apparaît ;
- `machine_id`, les versions ou les extensions sont invalides ;
- `minimum_core_version` dépasse la version du logiciel ;
- `schema_version` est plus récent que le maximum pris en charge ;
- une fonctionnalité réservée est activée ou une dépendance manque ;
- `storage.directory` est absolu ou contient `..`.

Formats :

- `profile_version`, `minimum_core_version` et
  `src/opendnc/version.py` : `MAJEUR.MINEUR.CORRECTIF`.
- `machine.json` : schéma `1`.
- `overrides.json` : `{"schema_version": 1, "values": {...}}`.

## Migrations

Deux points d'extension existent :

- `MANIFEST_MIGRATIONS` dans `config/profile.py` : transformation du document
  manifeste entre versions de schéma.
- `OVERRIDES_MIGRATIONS` dans `config/overrides.py` : transformation des
  surcharges locales. Une migration de fichier existant crée une sauvegarde
  horodatée dans `Backups/` avant réécriture.

Une migration ne doit jamais supprimer une valeur utilisateur sans la
transformer explicitement. Si aucune migration n'existe, le chargement est
refusé.

## Ajouter une fonctionnalité

1. Ajouter le nom dans `KNOWN_FEATURES` et `IMPLEMENTED_FEATURES` uniquement
   lorsque le code existe réellement.
2. Ajouter la clé `false` par défaut dans `config/features.json`.
3. Mettre à jour la validation et les tests.
4. Adapter l'interface pour masquer ou désactiver la fonction si elle est
   inactive.
5. Ne jamais activer par défaut une fonction non testée.

## Tests

```powershell
python tools/run_tests.py
python tools/check_project.py
python tools/validate_profile.py
python -m compileall -q src tools tests packaging
```

Les tests utilisent la bibliothèque standard `unittest` et des dossiers
temporaires. Aucun test ne contacte un NAS réel ni une machine-outil.

## Compilation

Métadonnées seules (possible sur Linux) :

```powershell
python tools/build_installer.py --metadata-only
```

Compilation complète Windows :

```powershell
python tools/build_installer.py --build-number 12
```

Étapes : validation du profil, génération de `build/build_info.json`,
PyInstaller (`packaging/OpenDNC.spec`), Inno Setup
(`packaging/installer.iss`), empreinte SHA-256 de l'installateur.

Variables et définitions importantes :

- nom de l'exécutable : `OpenDNC-<MACHINE>.exe` ;
- nom de l'installateur : `OpenDNC-Setup-<MACHINE>-<version>.exe` ;
- identifiant d'installation Inno : UUID stable dérivé de `machine_id` ;
- `build_info.json` intégré au bundle et copié dans les artefacts.

## Workflows GitHub Actions

- `tests.yml` : validation, contrôles de cohérence, compilation Python et tests
  sur Linux et Windows.
- `build-windows.yml` : déclenché manuellement (`workflow_dispatch`), accepte
  le champ `version` (sinon `src/opendnc/version.py`), met à jour la copie de
  travail via `tools/set_version.py`, vérifie la version, teste, compile
  l'installateur Windows puis crée ou met à jour la release GitHub
  `v<version>` avec l'installateur `.exe`, son `.sha256` et
  `build_info.json`. Aucun tag poussé automatiquement ne déclenche de
  publication.

Aucun secret n'est nécessaire pour un dépôt public. Pour un dépôt privé,
utiliser uniquement le jeton fourni par GitHub Actions avec des permissions
minimales (`contents: write` pour publier une release).

## Règles de versionnement

- Une copie machine est un dépôt indépendant : sa version est portée par
  `src/opendnc/version.py` et `pyproject.toml`.
- `profile_version` dans `machine.json` est distincte de la version du
  logiciel : elle identifie la révision du profil machine.
- Les releases manuelles sont publiées avec le tag `vMAJEUR.MINEUR.CORRECTIF`
  correspondant au champ `version` du workflow ou, s'il est vide, à
  `src/opendnc/version.py`. Pour conserver le dépôt cohérent, mettre à jour
  `src/opendnc/version.py` et `pyproject.toml` avec
  `python tools/set_version.py --version MAJEUR.MINEUR.CORRECTIF`.
- Chaque build enregistre les versions et commits exacts dans
  `build_info.json`.

## Sécurité

- Ne jamais ouvrir un programme en écriture dans le visualiseur.
- Ne jamais remplacer un fichier valide par une copie non vérifiée.
- Ne jamais transmettre de données par RS232 sans implémentation testée.
- Ne jamais supprimer les données utilisateur lors d'une mise à jour.
- Ne jamais exécuter de code arbitraire fourni par une configuration.
- Ne jamais committer de secrets dans le dépôt.
