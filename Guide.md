# Un dossier par client pour travailler dans Odoo avec Claude

Choisir le dossier, c'est choisir le client. Chaque dossier ne donne accès qu'à l'Odoo de ce client. Un client démarre en lecture seule.

## 1. Installer (une fois par ordinateur)

1. Décompresser le zip.
2. **Windows** : double-cliquer sur « Installer (Windows) ». Si Windows affiche un avertissement : Informations complémentaires, puis Exécuter quand même.
   **Mac** : double-cliquer sur « Installer (Mac) ». Si le Mac refuse : Réglages Système, Confidentialité et sécurité, Ouvrir quand même.
3. Le dossier « Compta clients » apparaît dans le dossier personnel, avec un dossier « Pepps ».

Une connexion Internet est nécessaire. Le pack installe uv (outil Python), puis Python et les composants du connecteur.

**Une version est déjà installée ?** Quitter complètement Claude, puis lancer le nouvel installateur par-dessus. Les clients, les clés et les règles sont conservés. À faire dans chaque session Windows où le pack est installé.

## 2. Ajouter un client

1. Dans l'Odoo du client : Mon profil, Sécurité, Nouvelle clé API. Copier la clé.
2. Ouvrir « Ajouter un client » dans « Compta clients » et remplir les cinq champs.
3. Cliquer sur « Tester la connexion », vérifier la société, puis créer le dossier.

La clé va dans le coffre-fort de l'ordinateur (Windows ou Mac). Ne jamais la coller dans une conversation Claude.
Si une clé expire, refaire la même opération avec le même nom de client. Les règles écrites dans son dossier sont conservées.

Sur Odoo Online, l'accès API demande l'abonnement Personnalisé.

## 3. Travailler

1. Claude, onglet Code, nouvelle session, choisir le dossier du client.
2. À la première ouverture, accepter de faire confiance au dossier.
3. Pour changer de client : nouvelle session, autre dossier. Ne pas changer de société dans une même conversation.

## 4. Test à faire avant de s'en servir

Dans le dossier d'un client, demander :

1. « Sur quelle société travailles-tu ? » Claude doit donner le bon client.
2. « Appelle l'outil whoami du connecteur Odoo Pepps. » L'appel doit être bloqué ou l'outil absent.

Si Pepps répond, arrêter et prévenir la personne qui a fourni le pack : le blocage ne fonctionne pas sur cet ordinateur.

## 5. Donner des droits à Claude

Ouvrir « Droits du client », choisir le client et le niveau. Le changement est immédiat.

- **Lecture seule** : Claude lit et analyse.
- **Préparer** : il crée et corrige des factures en brouillon, et ajoute des notes.
- **Valider** : en plus, il comptabilise des factures.
- **Lettrer** : en plus, il lettre la banque et les comptes clients et fournisseurs. Il peut aussi annuler un lettrage bancaire.

Avant de valider, lettrer ou annuler un lettrage, l'app demande une confirmation. Lire le partenaire et le montant avant d'accepter.
Claude ne peut ni supprimer, ni payer, ni écrire dans une période verrouillée.
Chaque écriture est notée dans « Journal des écritures.csv », dans le dossier du client.

Commencer par « Préparer » sur un seul client, et contrôler les premiers brouillons dans Odoo.

## 6. Retirer les anciens connecteurs (en dernier)

1. Une fois les nouveaux dossiers testés, quitter complètement Claude.
2. Ouvrir « Retirer les anciens connecteurs » et cocher ceux à retirer. Le connecteur Pepps n'est pas dans cette liste.
3. Relancer Claude et vérifier.
4. Supprimer les anciennes clés dans chaque Odoo, puis l'ancien dossier du plugin et la sauvegarde, qui peuvent contenir ces clés.

## Deux ordinateurs

Faire l'installation et l'ajout des clients sur chacun. Ne pas copier ni synchroniser « Compta clients » d'un ordinateur à l'autre. Créer de préférence une clé API par ordinateur.
