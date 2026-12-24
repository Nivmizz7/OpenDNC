# Architecture OpenDNC

## Principe directeur

OpenDNC est une base logicielle unique conçue pour être dupliquée dans un dépôt
indépendant par machine. Le dépôt de base ne contient aucune configuration
d'atelier réelle : il fournit le moteur commun, l'interface, les tests, les
outils de build et un profil générique.

```text
Base OpenDNC
    |
    +-- copie --> OpenDNC-SOMAB250
    +-- copie --> OpenDNC-Machine02
```

Chaque copie embarque son code, sa configuration, sa version, sa chaîne de
compilation et son installateur. Cette séparation permet à des machines de
générations différentes (années 1990 à 2020) d'évoluer indépendamment sans
maintenir de compatibilité croisée artificielle.

## Responsabilités des couches

- `src/opendnc/config/` : chargement et validation de `machine.json`,
  `defaults.json`, `features.json` ; calcul des chemins ; surcharges locales,
  migrations et sauvegardes.
- `src/opendnc/core/` : exploration NAS, copie sécurisée, SHA-256, état local,
  historique, lecture des programmes ISO, informations de build.
- `src/opendnc/communication/` : interface abstraite des pilotes de
  communication et pilote désactivé de la première version.
- `src/opendnc/ui/` : interface PySide6, fenêtre principale, visualiseur ISO,
  paramètres locaux, page À propos, thème.
- `tools/` : validation, métadonnées, compilation, contrôles de cohérence.
- `packaging/` : spécification PyInstaller et script Inno Setup.

Le noyau (`config`, `core`, `communication`) n'importe pas PySide6. Les
opérations longues ou réseau sont lancées hors du fil graphique par
`ui/workers.py` ; les retours sont marshalés dans le fil principal via des
récepteurs `QObject`.

## Configuration d'une machine

`config/machine.json` identifie la machine et sa commande numérique. Il porte
`machine_id`, `display_name`, `manufacturer`, `model`, `controller`,
`profile_version`, `minimum_core_version`, `schema_version`, ainsi que des
champs optionnels `license`, `branding.logo` et `modules`.

`config/defaults.json` porte les valeurs livrées : chemin NAS, extensions
autorisées, dossier de stockage relatif au profil utilisateur, taille de
police par défaut.

`config/features.json` déclare explicitement chaque fonctionnalité connue. Une
fonctionnalité inconnue, absente ou non implémentée est refusée. Les
dépendances entre fonctionnalités sont contrôlées (par exemple le visualiseur
exige le stockage local).

Différences de comportement entre machines : elles se font par copie du dépôt
et adaptation de la configuration, des ressources et éventuellement du code
spécifique dans le dépôt machine. Les secrets ne doivent jamais être versionnés.

## Priorité des paramètres

1. Valeurs internes du code et valeurs livrées dans `config/`.
2. Surcharges locales dans `Documents/OpenDNC/Config/overrides.json`.
3. Données utilisateur dans `Documents/OpenDNC/`.

Les clés surchargeables localement sont contrôlées par liste blanche :
`nas.program_path`, `programs.extensions`, `ui.font_size`. Toute autre clé est
refusée explicitement. Le dossier de stockage n'est pas surchargeable
localement afin d'éviter un déplacement non maîtrisé des données.

Format du fichier de surcharges :

```json
{
  "schema_version": 1,
  "values": {
    "nas.program_path": "\\\\NAS-ATELIER\\PROGRAMMES\\SOMAB",
    "ui.font_size": 11
  }
}
```

Une migration de format sauvegarde d'abord le fichier d'origine dans
`Backups/`. Un fichier de schéma plus récent que le logiciel provoque un refus
explicite.

## Chargement sécurisé d'un programme

1. Validation du chemin relatif et de l'extension autorisée.
2. Vérification de la source NAS et de sa taille non nulle.
3. Copie en flux vers un fichier temporaire dans `Temp/`.
4. Calcul SHA-256 des octets lus depuis la source.
5. Relecture du fichier temporaire et calcul SHA-256 de la copie.
6. Comparaison des empreintes, contrôle de taille et contrôle de stabilité de
   la source (taille et date de modification).
7. Remplacement atomique vers `Programs/<chemin relatif>`.
8. Enregistrement de l'état du programme actif dans `Config/state.json`.
9. Ajout d'un événement dans `History/history.jsonl` et journalisation.

En cas d'échec, le temporaire est supprimé, le fichier local valide existant
et le programme actif précédent sont conservés, et un événement `load_failed`
est enregistré.

## Visualisation ISO

`core/text_program.py` ouvre les fichiers uniquement en lecture, détecte
l'encodage (UTF-8, UTF-8 avec BOM, UTF-16, UTF-32, secours cp1252), compte les
lignes et lit des pages de lignes. La recherche est insensible à la casse par
défaut et peut boucler en fin de fichier. L'interface affiche les numéros de
ligne d'origine et ne propose aucune édition.

## Communication

`communication/base.py` définit `CommunicationDriver`, les capacités, l'état de
liaison et `SerialSettings` sans valeur par défaut inventée. Tant que
`serial_transfer` et `drip_feed` sont indisponibles, `features.json` doit les
déclarer à `false` et `create_driver` retourne un pilote désactivé qui refuse
toute transmission.

## Compilation et distribution

`tools/build_metadata.py` assemble les informations exactes de build à partir
du dépôt courant. `tools/build_installer.py` génère `build/build_info.json`,
lance PyInstaller en mode dossier, puis Inno Setup avec des définitions
dérivées du manifeste. L'identifiant d'installation est un UUID stable dérivé
du `machine_id` : les mises à jour d'une même machine se remplacent
correctement, tandis que deux machines restent distinctes.

Les fichiers applicatifs sont installés dans le dossier programme Windows. Les
données utilisateur restent sous `Documents/OpenDNC` (ou le dossier défini par
`storage.directory`). La désinstallation supprime les fichiers applicatifs et
demande, avec « Non » par défaut, s'il faut aussi supprimer les données
utilisateur.
