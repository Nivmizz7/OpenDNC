# Création et personnalisation d'une machine

## Modèle de dépôt

OpenDNC est la base commune. Pour une nouvelle machine, créer un dépôt
indépendant à partir d'une copie de la base, par exemple :

```text
OpenDNC-SOMAB250
OpenDNC-Machine02
```

Le nouveau dépôt contient tout le code et sa propre configuration. Il possède
sa version, ses tags, ses workflows et son installateur. Une machine peut
rester sur une génération donnée du logiciel sans imposer de mise à jour aux
autres.

## Procédure

1. Copier le dépôt OpenDNC dans un nouveau dépôt nommé `OpenDNC-NomMachine`.
2. Modifier `config/machine.json`.
3. Modifier `config/defaults.json`.
4. Vérifier `config/features.json`.
5. Remplacer éventuellement `assets/logo.svg` et `assets/app.ico`.
6. Adapter `src/opendnc/version.py` et la version dans `pyproject.toml`.
7. Compléter la documentation du dépôt machine (`README.md`, `docs/MACHINE.md`).
8. Valider et tester :

```powershell
python tools/validate_profile.py
python tools/run_tests.py
python tools/check_project.py
```

9. Lancer le workflow manuel `build-windows.yml` pour compiler et publier
   l'installateur.

## Manifeste `config/machine.json`

Champs obligatoires :

- `schema_version` : version du schéma de configuration (actuellement `1`).
- `machine_id` : identifiant technique en minuscules, chiffres et tirets, sans
  espace (par exemple `somab250`).
- `display_name` : nom affiché dans l'interface.
- `manufacturer`, `model` : constructeur et modèle de la machine.
- `controller.manufacturer`, `controller.model` : commande numérique. Utiliser
  `UNKNOWN` si le modèle exact n'est pas identifié ; ne jamais inventer.
- `profile_version` : version du profil machine au format `MAJEUR.MINEUR.CORRECTIF`.
- `minimum_core_version` : version minimale du logiciel attendue, au même
  format.

Champs optionnels :

- `license` : licence affichée dans la page À propos.
- `branding.logo` : chemin relatif au dossier `assets/` pour le logo.
- `modules` : noms des modules intégrés.

## Valeurs par défaut `config/defaults.json`

- `nas.program_path` : chemin du NAS ou dossier local de programme. Il n'est
  jamais imposé par le code.
- `programs.extensions` : liste non vide d'extensions commençant par un point.
  La casse est normalisée en majuscules.
- `storage.directory` : chemin relatif au profil utilisateur. Les chemins
  absolus, `..` et les segments vides sont refusés. Par défaut :
  `Documents/OpenDNC`.
- `ui.font_size` : taille de police entre 8 et 24.

## Fonctionnalités `config/features.json`

Toutes les clés connues doivent être déclarées avec un booléen :

- `program_browser`, `local_program_storage`, `iso_viewer`, `nas_support` :
  implémentées.
- `serial_transfer`, `drip_feed` : réservées et obligatoirement à `false` dans
  cette version. Toute activation provoque un refus au démarrage.

Dépendances : `program_browser` exige `nas_support` ; `iso_viewer` exige
`local_program_storage`.

## Cas de la SOMAB 250

Première machine cible : SOMAB 250, commande numérique NUM, modèle exact à
identifier, liaison RS232 prévue, réseau Ethernet, stockage NAS, FAO TopSolid.

Pour cette machine :

- `controller.model` doit rester `UNKNOWN` tant que le modèle exact n'est pas
  confirmé par la documentation ou la plaque de la commande.
- `serial_transfer` et `drip_feed` restent à `false`.
- aucun paramètre RS232 (port, débit, parité, arrêt, flux, protocole) ne doit
  être renseigné par supposition.
- la FAO TopSolid n'impose pas de traitement spécifique dans cette version :
  les extensions utiles sont configurées dans `defaults.json`.

## Ressources graphiques

Le logo affiché est `assets/<branding.logo>` (par défaut `assets/logo.svg`).
Le chemin doit rester à l'intérieur du dossier `assets/`. L'icône Windows est
`assets/app.ico` et sert à PyInstaller ainsi qu'à Inno Setup.

## Règles de maintenance

- Ne jamais committer de secrets, mots de passe, clés ou chemins réseau
  confidentiels dans un dépôt public.
- Toute nouvelle configuration doit être validée avant publication.
- Tester les mises à jour sur un poste de recette en vérifiant que les
  programmes locaux, journaux, historiques et surcharges locales sont
  conservés.
- Documenter dans le README machine les limitations et les paramètres connus.
