# Communication RS232 et drip-feed

## État actuel

La transmission RS232 réelle n'est pas activée dans cette version. Les
fonctionnalités `serial_transfer` et `drip_feed` sont refusées si elles sont
déclarées à `true` dans `features.json`. L'interface graphique affiche l'état
« RS232 : désactivé » et aucun octet n'est envoyé vers une machine.

`pyserial` figure dans les dépendances pour préparer les évolutions, mais aucun
pilote série réel n'est embarqué.

## Principe de conception

Le paquet `opendnc.communication` définit :

- `SerialSettings` : port, débit, bits de données, parité, bits d'arrêt,
  contrôle de flux et protocole. Tous les champs valent `None` par défaut :
  aucune valeur n'est inventée.
- `DriverCapabilities` : envoi, réception, drip-feed.
- `LinkStatus` : état et détail lisible.
- `CommunicationDriver` : interface abstraite commune (`connect`,
  `disconnect`, `send_program`, `receive_program`, `start_drip_feed`,
  `stop_drip_feed`).
- `DisabledSerialDriver` : pilote par défaut qui expose des capacités nulles et
  lève `CommunicationUnavailableError` pour toute tentative de transfert.
- `create_driver` : fabrique contrôlée qui refuse les fonctionnalités non
  implémentées.

## Règles à respecter avant toute implémentation

1. Identifier précisément la commande numérique et son modèle (pour la SOMAB
   250, le modèle NUM reste à confirmer).
2. Récupérer la documentation constructeur ou des mesures réalisées sur la
   machine réelle.
3. Ne jamais déduire un débit, une parité, un contrôle de flux ou un protocole
   à partir d'un autre modèle.
4. Tester sur une machine encadrée, avec des programmes courts et une
   procédure de retour arrière.
5. Ne jamais envoyer de programme automatiquement au démarrage ou sans action
   explicite de l'opérateur.
6. Journaliser les événements sans exposer de données sensibles.

## Ajout futur d'un pilote dans un dépôt machine

1. Créer un module dans `src/opendnc/communication/` du dépôt machine dédié.
2. Implémenter `CommunicationDriver` en déclarant honnêtement les capacités
   réellement disponibles.
3. Définir les paramètres série dans une configuration dédiée, renseignée à
   partir de la documentation vérifiée.
4. Ajouter les tests unitaires avec un port simulé ; ne pas dépendre d'une
   machine réelle dans la suite de tests standard.
5. N'activer dans `features.json` que les fonctionnalités effectivement
   implémentées et testées.
6. Documenter les paramètres connus, les limitations et la procédure de
   maintenance dans le README machine.

Tant que ces étapes ne sont pas terminées, les fonctionnalités restent à
`false` et la page À propos indique les modules réellement intégrés.
