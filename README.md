# Portfolio Valmy Mabika — Back-end

API FastAPI pour le portfolio : comptes utilisateurs, blog, formations payantes,
panier, paiements (Stripe, cash, mobile money) et emails transactionnels.

- **Base de données & Auth** : Supabase (PostgreSQL + Supabase Auth + RLS)
- **Back-end** : Python / FastAPI
- **Emailing** : Brevo (API transactionnelle)
- **Paiements** : Stripe Checkout (carte), cash validé par admin, Flutterwave (mobile money)

## Démarrer en local

Trois étapes, dans l'ordre. L'étape 1 ne se fait qu'une fois.

### Étape 1 — Remplir le fichier `.env` (une seule fois)

Le fichier `portfolio_back/.env` contient les clés du projet. Il n'est pas dans git.
S'il n'existe pas encore, créez-le :

```bash
cd portfolio_back
cp -n .env.example .env     # -n : ne remplace jamais un .env déjà rempli
```

Ouvrez `.env` et remplissez ces **trois lignes obligatoires**, sans espace ni guillemets :

| Ligne dans `.env` | Où trouver la valeur, dans [votre projet Supabase](https://supabase.com/dashboard) |
|---|---|
| `SUPABASE_URL` | bouton **Connect** en haut de la page → *Project URL* (`https://xxxx.supabase.co`) |
| `SUPABASE_ANON_KEY` | **Settings** → **API Keys** → clé *publishable* (`sb_publishable_…`) |
| `SUPABASE_SERVICE_ROLE_KEY` | **Settings** → **API Keys** → clé *secret* (`sb_secret_…`, à ne jamais partager) |

Les anciennes clés `anon` et `service_role`, sur la même page, marchent encore, mais Supabase
annonce leur abandon début 2027.

Le back en ligne a ses propres valeurs pour ces trois lignes : vous pouvez aussi les reprendre dans
Vercel → projet du back → **Settings** → **Environment Variables**.

Tout le reste du fichier (Stripe, Brevo, Flutterwave) peut rester vide : seuls les
paiements en ligne et les emails ne marcheront pas (voir « Activer les emails »).

### Étape 2 — Lancer l'API

```bash
cd portfolio_back
./start.sh
```

Le script installe les dépendances si besoin (une à deux minutes la première fois), signale
les clés manquantes, puis démarre l'API. **Laissez ce terminal ouvert.** Pour arrêter : `Ctrl+C`.
Le code et le `.env` sont surveillés : l'API redémarre seule quand vous les enregistrez.

### Étape 3 — Vérifier, puis lancer le site

1. http://localhost:8000/api/health doit afficher `{"status":"ok"}` : l'API tourne.
2. http://localhost:8000/api/blog doit afficher des articles : les clés Supabase sont bonnes.
3. Dans un **second terminal**, lancez le site :

   ```bash
   cd portfolio-frontend
   npm install      # la première fois seulement
   npm run dev
   ```

4. Ouvrez http://localhost:5173. La documentation de l'API est sur http://localhost:8000/api/docs.

> ⚠ Avec les clés de votre projet en ligne, le site local travaille sur les **vraies données**.

### En cas de problème

| Ce que vous voyez | Cause | Solution |
|---|---|---|
| `Erreur interne du serveur` sur `/api/blog` | clés Supabase vides ou fausses | reprendre l'étape 1 |
| `.venv/bin/uvicorn` ou `pip` : *No such file or directory* | le dossier du projet a été déplacé ou renommé | utiliser `./start.sh`, qui n'en dépend pas |
| `Le port 8000 est déjà utilisé` | l'API tourne déjà dans un autre terminal | l'utiliser, ou `fuser -k 8000/tcp` puis `./start.sh` |
| `./start.sh` : *Permission denied* | droit d'exécution perdu | `chmod +x start.sh` |
| Le site affiche une erreur CORS | le site n'est pas sur le port 5173 | ajouter son adresse à `CORS_ORIGINS` dans `.env` |

Sans clés sous la main, on peut lancer le site seul, relié à l'API en ligne :
`npm run dev:online` dans `portfolio-frontend`.

<details>
<summary>Démarrer à la main, sans le script</summary>

```bash
cd portfolio_back
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn app.main:app --reload --reload-include .env
```

</details>

Tests (aucune clé nécessaire) : `.venv/bin/python -m pytest tests/ -q`

## Préparer la base de données

**À faire seulement pour un nouveau projet Supabase.** Si le site en ligne affiche déjà
formations et articles, passez cette partie (sauf `seed_blog_data.sql`, s'il manque les
nouveaux articles).

Dans Supabase → **SQL Editor**, collez puis exécutez le contenu de chaque fichier, dans l'ordre :

1. `supabase/schema.sql` — tables, triggers, politiques RLS.
2. `supabase/seed_blog.sql` — les 6 premiers articles du blog.
3. `supabase/seed_blog_data.sql` — 8 articles data, automatisation, statistiques, tests et web
   (généré par `supabase/blog_articles/build_seed.py`, relançable sans doublon).
4. `supabase/seed_courses.sql` — les 12 formations (prix EUR à ajuster).

Puis suivez « Activer les emails » ci-dessous.

### Devenir administrateur

Créez votre compte sur la page `/auth` du site, puis exécutez dans le SQL Editor :

```sql
update public.profiles set role = 'admin'
where id = (select id from auth.users where email = 'valmymabika@gmail.com');
```

Déconnectez-vous puis reconnectez-vous : les onglets Blog, Catalogue et Ventes apparaissent.

## Activer les emails

Deux services envoient des emails, tous deux par un même compte [Brevo](https://app.brevo.com) :

| Qui envoie | Quels emails |
|---|---|
| Supabase | confirmation d'inscription, mot de passe oublié, confirmation d'une nouvelle adresse |
| Ce back | bienvenue, nouvelle connexion, mot de passe modifié, adresse modifiée, commandes |

Sans ces réglages, **Supabase n'écrit qu'aux membres de votre équipe** (2 emails par heure) et le
back n'envoie rien.

**1. Dans Brevo**
- *Senders* : ajoutez et validez l'adresse d'expédition.
- *SMTP & API* : créez une clé **API** (`xkeysib-…`, pour le back) et une clé **SMTP** (pour Supabase).

**2. Dans Supabase → Authentication**
- *Emails → SMTP Settings* : activez le SMTP personnalisé. Host `smtp-relay.brevo.com`, port `587`,
  identifiant SMTP affiché par Brevo, clé **SMTP** en mot de passe, expéditeur validé à l'étape 1.
- *URL Configuration* : Site URL = adresse du site ; Redirect URLs = `<site>/**` et
  `http://localhost:5173/**`.
- *Sign In / Providers → Email* : activez **Confirm email**, en dernier, une fois le SMTP testé avec
  « Mot de passe oublié ». Sans cette option, n'importe qui peut s'inscrire avec l'adresse d'un autre.

**3. Dans Vercel → projet du back → Environment Variables** (et dans `.env` en local)
- `BREVO_API_KEY`, `EMAIL_SENDER_NAME`, `EMAIL_SENDER_ADDRESS` ;
- `FRONTEND_URL` = adresse publique du site, sans `/` final : elle sert aux liens des emails.

Redéployez, puis suivez la partie « Comptes » de la checklist en bas de page.

## Structure

```
portfolio_back/
├── api/index.py            # point d'entrée Vercel (expose app.main:app)
├── app/
│   ├── main.py             # FastAPI, CORS, erreurs centralisées
│   ├── core/               # config (.env), JWT Supabase, rate limiting
│   ├── db/                 # clients Supabase (anon + service_role)
│   ├── dependencies.py     # get_current_user, require_admin
│   ├── routers/            # auth, blog, courses, cart, enrollments, payments, admin
│   ├── schemas/            # modèles Pydantic
│   └── services/           # email (Brevo), stripe, flutterwave
├── start.sh                # démarrage local
├── supabase/               # schema.sql + seeds
└── tests/                  # pytest, sans dépendance réseau
```

## API — résumé des endpoints

Swagger généré automatiquement sur `/api/docs`. Niveaux d'accès :
**Public** / **Connecté** (JWT Supabase en `Authorization: Bearer`) / **Admin** (rôle `admin`).

### Auth — `/api/auth` (rate-limité)

| Méthode | Path | Description | Accès |
|---|---|---|---|
| POST | `/register` | Inscription ; lien de confirmation si l'option est active, sinon email de bienvenue | Public |
| POST | `/resend-confirmation` | Renvoie le lien de confirmation | Public |
| POST | `/login` | Connexion → tokens de session + user (avec rôle) ; email si l'appareil est inconnu | Public |
| POST | `/refresh` | Renouvelle la session avec le refresh token | Public |
| POST | `/logout` | Ferme la session de cet appareil | Connecté |
| POST | `/forgot-password` | Envoie l'email de réinitialisation (Supabase) | Public |
| POST | `/reset-password` | Fixe le nouveau mot de passe (lien email de moins d'une heure), ferme toutes les sessions | Public |
| POST | `/change-password` | Change le mot de passe (vérifie l'actuel), ferme les autres sessions → nouvelle session | Connecté |
| POST | `/change-email` | Change l'adresse (vérifie le mot de passe), après confirmation par lien | Connecté |
| GET | `/me` | Utilisateur courant + profil | Connecté |
| PUT | `/me/profile` | Met à jour le profil | Connecté |

### Blog — `/api/blog`

| Méthode | Path | Description | Accès |
|---|---|---|---|
| GET | `/` | Articles publiés (pagination, filtre catégorie) | Public |
| GET | `/{slug}` | Article complet | Public |

### Formations — `/api/courses`

| Méthode | Path | Description | Accès |
|---|---|---|---|
| GET | `/` | Catalogue publié (filtres theme/level) | Public |
| GET | `/{slug}` | Détail + sommaire des leçons | Public |
| GET | `/{slug}/lessons` | Contenu complet des leçons | Inscrit (enrollment actif) ou Admin |
| GET | `/{slug}/lessons/{id}` | Une leçon (les aperçus gratuits passent sans enrollment) | Connecté |

### Panier — `/api/cart` (Connecté)

`GET /` · `POST /items {course_slug}` · `DELETE /items/{course_slug}` · `DELETE /`
Chaque réponse renvoie le panier enrichi (formations + sous-total).

### Mes données — `/api/me` (Connecté)

`GET /enrollments` (formations débloquées) · `GET /orders` · `GET /orders/{id}`

### Paiements — `/api/payments`

| Méthode | Path | Description | Accès |
|---|---|---|---|
| POST | `/checkout` | Crée la commande depuis le panier serveur. `card` → URL Stripe Checkout ; `cash` → `pending_validation` + email ; `mobile_money` → lien de paiement Flutterwave | Connecté |
| POST | `/webhooks/stripe` | Signature vérifiée. Paiement OK → commande `paid` + enrollments + email ; remboursement → accès révoqués | Stripe |
| POST | `/webhooks/flutterwave` | Hash `verif-hash` vérifié + re-vérification de la transaction côté API Flutterwave | Flutterwave |

### Admin — `/api/admin` (Admin uniquement)

- **Blog** : `GET /blog` (brouillons inclus), `POST /blog`, `PUT /blog/{id}`, `DELETE /blog/{id}`
- **Formations** : `GET/POST /courses`, `PUT/DELETE /courses/{id}`
- **Leçons** : `GET/POST /courses/{id}/lessons`, `PUT/DELETE /lessons/{id}`
- **Commandes** : `GET /orders?status=...`, `POST /orders/{id}/validate-cash`
  (passe en `paid`, crée les enrollments, envoie l'email), `POST /orders/{id}/cancel`

## Déploiement

### Back-end sur Vercel

1. Pousser `portfolio_back/` dans un repo GitHub dédié (ou en sous-dossier avec
   *Root Directory* configuré dans Vercel).
2. Vercel → New Project → importer le repo. Le `vercel.json` route tout vers
   l'app ASGI (`api/index.py`).
3. Renseigner **toutes** les variables de `.env.example` dans
   Settings → Environment Variables (jamais de clé en dur dans le code).
   - `ENVIRONMENT=production`
   - `FRONTEND_URL=https://<votre-front>.vercel.app`
   - `CORS_ORIGINS=https://<votre-front>.vercel.app`
4. **Webhook Stripe de prod** : Dashboard Stripe → Developers → Webhooks →
   Add endpoint → `https://<votre-back>.vercel.app/api/payments/webhooks/stripe`
   (événements `checkout.session.*` et `charge.refunded`) → copier le
   `whsec_...` dans `STRIPE_WEBHOOK_SECRET`.
5. **Webhook Flutterwave** : Dashboard → Settings → Webhooks → URL
   `https://<votre-back>.vercel.app/api/payments/webhooks/flutterwave` +
   définir le *secret hash* (le même que `FLUTTERWAVE_WEBHOOK_HASH`).

Limites connues de Vercel serverless : rate limiting en mémoire par instance
(best-effort) et cold starts. Si cela devient gênant, Render (service web
Python) est l'alternative prévue — le code n'a rien de spécifique à Vercel à
part `api/index.py` et `vercel.json`.

### Front-end (Vercel existant)

Ajouter la variable d'environnement `VITE_API_URL=https://<votre-back>.vercel.app`
puis redéployer.

## Checklist de tests manuels avant mise en production

**Comptes**
- [ ] Inscription avec une adresse hors équipe Supabase → lien reçu → adresse confirmée → connexion
- [ ] Connexion / déconnexion / session conservée après refresh de la page
- [ ] Mot de passe oublié → email reçu → lien → nouveau mot de passe → reconnexion
- [ ] Changement de mot de passe (mauvais mot de passe actuel refusé) → email d'alerte reçu
- [ ] Changement d'adresse → lien reçu à la nouvelle, alerte à l'ancienne
- [ ] Connexion depuis un autre navigateur → email « Nouvelle connexion »
- [ ] Modification du profil persistée
- [ ] Un compte non-admin ne voit pas les onglets admin et reçoit 403 sur `/api/admin/*`

**Blog**
- [ ] `/blog` liste les articles publiés (pas les brouillons)
- [ ] Création d'un brouillon en admin → invisible au public → publication → visible
- [ ] Modification et suppression d'un article

**Formations**
- [ ] Catalogue affiché avec prix en €, filtres et recherche fonctionnels
- [ ] Leçons inaccessibles sans achat (message « contenu réservé »)
- [ ] Création/édition de formation et de leçons en admin ; aperçu gratuit visible sans achat

**Paiements**
- [ ] Carte (Stripe test `4242...`) : commande `paid`, enrollment créé, email reçu, formation accessible
- [ ] Paiement Stripe abandonné (bouton retour) : commande reste `pending`, bannière « annulé »
- [ ] Cash : commande `pending_validation` + email → validation admin → `paid` + email + accès
- [ ] Annulation d'une commande en attente par l'admin
- [ ] Mobile money sandbox (Flutterwave) : lien de paiement ouvert, retour, webhook → `paid`
- [ ] Remboursement Stripe (dashboard) → commande `refunded`, accès révoqué
- [ ] Webhook avec mauvaise signature → 400 (tester avec `curl`)

**Sécurité**
- [ ] `SUPABASE_SERVICE_ROLE_KEY` absente du front et du repo (`.env` gitignoré)
- [ ] Rate limiting : >10 tentatives de login/minute → 429
- [ ] Une erreur serveur renvoie un JSON générique, jamais de stack trace
