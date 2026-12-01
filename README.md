# TransConnect

## Bilan d’avancement du jalon 2

Les quatre ressources de l’API REST exigent une authentification. L’API applique les droits par rôle et par entreprise. Elle associe les expéditions, véhicules et offres à l’entreprise du compte connecté et filtre la lecture des offres selon le rôle. Les entreprises sont exposées en lecture seule.

L’API accepte Basic, Session, Token DRF et JWT. Les tests couvrent les réponses d’authentification et d’autorisation, les opérations CRUD autorisées et l’expiration et le renouvellement des JWT.

## Démarrage local

Avec Python 3.12, lancez ces commandes depuis la racine du projet. Créez un fichier `.env` à partir de `.env.example` si nécessaire et renseignez une clé `SECRET_KEY` aléatoire propre à cet environnement.

```powershell
py -3.12 -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe manage.py migrate
.\venv\Scripts\python.exe manage.py runserver
```

L’API navigable s’ouvre à `http://127.0.0.1:8000/api/` si le serveur utilise son port par défaut. Le formulaire de connexion à la session est disponible sur `/api-auth/login/?next=/api/`.

### Profils de test

| Compte | Rôle | Entreprise de test |
| --- | --- | --- |
| `chargeur_a` | Chargeur | Chargeur A |
| `chargeur_b` | Chargeur | Chargeur B |
| `transporteur_a` | Transporteur | Transporteur A |
| `transporteur_b` | Transporteur | Transporteur B |
| `admin_a` | Administrateur | Aucune entreprise requise |

Les tests recréent ces profils dans une base de test. Sur la base locale de l’atelier, les cinq comptes sont prêts. Pour une démonstration manuelle, définissez le mot de passe du profil souhaité dans le terminal.

```powershell
.\venv\Scripts\python.exe manage.py changepassword chargeur_a
```

## Workshop Sécurité — Partie A

### Analyse de l’état initial

Le scénario de départ du sujet identifie trois failles dans une API exposée sans contrôle d’accès.

1. Une création anonyme peut publier des expéditions au nom de la plateforme.
2. Une suppression anonyme peut supprimer une expédition d’une autre entreprise.
3. Une création qui accepte librement `entreprise` peut rattacher l’expédition à un tiers.

Au début de cet atelier, la version du projet comportait déjà le rattachement de l’entreprise côté serveur et des restrictions d’écriture sur les expéditions. L’observation locale était une lecture anonyme autorisée. Les tests vérifient désormais que les appels anonymes sont bloqués et que la valeur d’entreprise fournie par le client est ignorée.

### Matrice des tests HTTP

Les valeurs observées proviennent de la suite automatisée, avec des données créées dans la base de test.

| # | Compte | Requête | Attendu | Observé |
| --- | --- | --- | --- | --- |
| 1 | Anonyme | Lire la liste des expéditions | `401` | `401` |
| 2 | Jeton DRF invalide | Lire la liste des expéditions | `401` | `401` |
| 3 | `chargeur_a` | Lire la liste des expéditions | `200` | `200` |
| 4 | `transporteur_a` | Créer une expédition | `403` | `403` |
| 5 | `chargeur_a` | Créer une expédition en déclarant l’entreprise B | `201`, entreprise A | `201`, entreprise A |
| 6 | `chargeur_a` | Modifier une expédition de l’autre chargeur | `403` | `403` |
| 7 | `chargeur_a` | Modifier sa propre expédition | `200` | `200` |
| 8 | `chargeur_a` | Supprimer sa propre expédition | `204` | `204` |
| 9 | `admin_a` | Supprimer une expédition de `chargeur_b` | `204` | `204` |
| 10 | `transporteur_a` | Supprimer une expédition | `403` | `403` |

### Réponses aux questions

1. **Mécanisme des codes `401` et `403`.** Le cas 1 renvoie `401` parce qu’aucune identité n’est établie. Le cas 4 renvoie `403` parce que le compte est identifié et que son rôle ne permet pas la création.
2. **Ordre des authentificateurs.** Le test place temporairement `SessionAuthentication` en tête et observe `403` pour l’appel anonyme. Cette classe ne fournit pas l’en-tête `WWW-Authenticate` utilisé par DRF pour cette réponse. La configuration finale commence par JWT, puis Token DRF, Session et Basic. JWT fournit le défi `Bearer` et l’appel anonyme retrouve le statut `401`.
3. **Modification du statut.** Un `PATCH` générique peut modifier les données d’expédition, comme la ville d’arrivée. `statut` reste en lecture seule pour conserver la cohérence du suivi. Une future action métier pourra autoriser des transitions explicites selon le rôle et le statut courant.

## Sécurité

### Matrice finale des droits de l’API

| Ressource | Lecture | Création | Modification et suppression |
| --- | --- | --- | --- |
| Expédition | Tout compte authentifié. La liste affiche les expéditions publiées. | Chargeur rattaché à son entreprise | Chargeur propriétaire ou administrateur |
| Véhicule | Tout compte authentifié | Transporteur rattaché à son entreprise | Transporteur propriétaire ou administrateur. La suppression d’un véhicule lié à une offre acceptée est bloquée. |
| Offre | Transporteur pour ses offres, chargeur pour celles reçues sur ses expéditions, administrateur pour toutes | Transporteur, avec son entreprise et son véhicule | Transporteur propriétaire ou administrateur |
| Entreprise | Tout compte authentifié | Lecture seule | Lecture seule |

Le rôle Administrateur correspond à `Utilisateur.Role.ADMIN` (`admin`). Le test d’autorisation couvre un administrateur sans entreprise et un chargeur `is_staff`, dont le rôle reste chargeur.

`GET /api/expeditions/{id}/offres/` est réservé au chargeur propriétaire de l’expédition et aux administrateurs. Le filtrage de `/api/offres/` s’applique également au détail. Les prix et délais des offres sont des données commerciales. Leur divulgation à un transporteur concurrent peut fausser la concurrence.

Le périmètre de cette matrice est l’API REST. Les pages HTML publiques qui affichent des offres, notamment `/offres/`, demandent un contrôle d’accès avant toute diffusion des données réelles.

### Authentification et durée des jetons

| Mécanisme | Point d’entrée | Utilisation |
| --- | --- | --- |
| Basic | Chaque requête protégée | En-tête `Authorization: Basic …`. Utiliser HTTPS hors développement local. |
| Session | `/api-auth/login/` | Connexion à l’API navigable avec un cookie de session et protection CSRF des écritures. |
| Token DRF | `POST /api/auth/token/` | En-tête `Authorization: Token …`. |
| JWT | `POST /api/auth/jwt/` et `POST /api/auth/jwt/refresh/` | En-tête `Authorization: Bearer …` avec le jeton d’accès. |

| Critère | Token DRF | JWT avec SimpleJWT |
| --- | --- | --- |
| Vérification | Recherche du jeton opaque en base | Vérification de la signature et de l’expiration. `JWTAuthentication` retrouve ensuite l’utilisateur. |
| Durée de vie | Sans expiration automatique | Accès de 15 minutes et renouvellement possible pendant 1 jour |
| Révocation | Suppression du jeton en base | L’accès expire à sa date limite. Une liste noire peut révoquer un jeton de renouvellement. |
| Usage adapté | Intégration simple avec révocation directe | Application mobile ou ERP qui renouvelle ses accès |

Le contenu d’un JWT signé est lisible par son détenteur. Le jeton d’accès contient des informations techniques comme `user_id`, `token_type` et `exp`. Une donnée confidentielle doit rester côté serveur. La suite de tests contrôle l’identité via `user_id`, le refus d’un jeton expiré ou altéré, puis le retour à `200` après renouvellement. [Configuration de SimpleJWT](https://django-rest-framework-simplejwt.readthedocs.io/en/stable/settings.html)

### Vérification automatisée

```powershell
.\venv\Scripts\python.exe manage.py check
.\venv\Scripts\python.exe manage.py test config ExpeditionsApp
.\venv\Scripts\python.exe manage.py test
```

**Résultat local.** Les 52 tests passent, dont 17 scénarios ciblés. Ils couvrent l’authentification, la matrice des expéditions, les permissions Véhicule et Offre, le filtrage des offres et la lecture seule d’Entreprise. Le fichier `.env` et la base locale sont ignorés par Git. Les nouveaux tests d’authentification génèrent leur mot de passe au moment de l’exécution.
