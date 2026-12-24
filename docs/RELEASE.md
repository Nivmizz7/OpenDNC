# Publication, mise à jour et exploitation

## Publication d'une version

1. Vérifier que le dépôt est propre et que le profil machine est cohérent
   avec `src/opendnc/version.py` et `pyproject.toml`.
2. Vérifier localement :

```powershell
python tools/validate_profile.py
python tools/run_tests.py
python tools/check_project.py
```

3. Dans GitHub Actions, ouvrir le workflow « Release Windows (manuelle) »
   (`build-windows.yml`), cliquer sur « Run workflow », renseigner le champ
   `version` (par exemple `1.2.0` ou `v1.2.0`) et éventuellement un numéro de
   build. Si `version` est vide, `src/opendnc/version.py` est utilisée. Le
   déclenchement reste exclusivement manuel (`workflow_dispatch`) ; pousser un
   tag ne déclenche aucune publication automatique.
4. Le workflow applique la version demandée à sa copie de travail, déduit le
   tag `v<version>`, vérifie sa cohérence, exécute les tests, installe Inno
   Setup, compile l'application, génère l'installateur puis crée la release
   GitHub (ou remplace les fichiers joints si la release existe déjà)
   contenant :
   - `OpenDNC-Setup-<MACHINE>-<version>.exe` ;
   - le fichier `.sha256` correspondant ;
   - `build_info.json`.

La compilation n'utilise que le dépôt courant. Aucune version de logiciel ou
de configuration n'est récupérée silencieusement depuis un autre dépôt. Pour
conserver un dépôt cohérent, reporter la version publiée dans
`src/opendnc/version.py` et `pyproject.toml` (ou utiliser
`python tools/set_version.py --version 1.2.0`).

## Mise à jour hors ligne d'un poste machine

1. Depuis un poste connecté, télécharger l'installateur et son fichier
   `.sha256` depuis la release GitHub.
2. Vérifier l'empreinte du fichier téléchargé (par exemple
   `Get-FileHash .\OpenDNC-Setup-SOMAB250-1.2.0.exe -Algorithm SHA256`).
3. Copier l'installateur sur une clé USB ou un support local.
4. Sur le PC machine, fermer OpenDNC.
5. Exécuter l'installateur. Il installe les nouveaux fichiers applicatifs et
   les nouvelles valeurs par défaut.
6. Relancer OpenDNC et vérifier dans la page À propos la version du logiciel,
   la version du profil, le numéro de build et la date de compilation.

Aucun poste de production n'a besoin d'Internet pour fonctionner ou se mettre à
jour.

## Données préservées

L'installateur ne touche pas au dossier de données utilisateur :

```text
Documents/OpenDNC/
├── Programs/
├── History/
├── Logs/
├── Config/
├── Temp/
└── Backups/
```

Les surcharges locales (`Config/overrides.json`), les programmes locaux,
l'historique, les journaux et les sauvegardes sont conservés. Les nouvelles
valeurs par défaut s'appliquent uniquement aux paramètres non surchargés
localement. Un paramètre surchargé peut être réinitialisé depuis la fenêtre
« Paramètres » après confirmation explicite.

## Désinstallation

La désinstallation retire les fichiers applicatifs installés dans le dossier
programme Windows. Elle demande ensuite :

« Supprimer également les données utilisateur d'OpenDNC ? »

Le bouton par défaut est « Non ». Sans confirmation explicite, les données
utilisateur sont conservées. Si l'option est acceptée, le dossier de données
utilisateur est supprimé récursivement.

## Dépannage

- **NAS indisponible** : l'application reste utilisable, affiche l'état en
  rouge et permet de réessayer avec « Actualiser ». Le programme actif
  précédent n'est pas modifié.
- **Configuration invalide** : l'application refuse de démarrer et affiche le
  détail de l'erreur. Corriger le fichier concerné ou réinstaller la version
  attendue.
- **Surcharges locales corrompues ou trop récentes** : le démarrage est refusé
  avec un message explicite ; une sauvegarde peut être restaurée depuis
  `Backups/` ou le dossier `Config/`.
- **Journal** : consulter l'onglet « Journal » ou
  `Documents/OpenDNC/Logs/opendnc.log`.
