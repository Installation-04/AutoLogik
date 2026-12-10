# AutoLogik

Plateforme d'automatisation de workflows : on enchaîne des étapes (requêtes HTTP, conditions, transformations, notifications, courriels…), on les déclenche à la main, par **webhook** ou par **cron**, et on suit chaque exécution en direct.

- **Backend** : FastAPI + SQLAlchemy (SQLite par défaut), moteur d'exécution maison, planificateur intégré
- **Frontend** : React + Vite + Tailwind
- **Un seul processus en production** : l'API sert aussi l'interface compilée

## Démarrage rapide

```bash
./start.sh            # dev : UI http://localhost:5173, API http://localhost:8000/docs
./start.sh --prod     # build de l'UI servie par l'API sur http://localhost:8000
docker compose up     # idem, en conteneur (données dans le volume /data)
```

Au premier lancement, l'interface demande de créer le compte administrateur.

## Fonctionnalités

| Domaine | Détails |
|---|---|
| Déclencheurs | Manuel, **webhook** (URL secrète par workflow, régénérable, `?wait=true` pour la réponse finale), **cron** 5 champs avec fuseau horaire |
| Étapes | `http_request`, `condition`, `transform`, `log`, `notification` (webhook Slack/Teams/Discord), `wait`, `email` (SMTP) |
| Fiabilité | Reprises par étape (`retries`), `continue_on_error`, étapes désactivables, exécution asynchrone, annulation, relance, récupération après redémarrage, purge automatique (30 jours par défaut) |
| Données | Gabarits `{{input.x}}`, `{{steps.id.body.champ}}`, `{{vars.NOM}}` (types conservés) ; conditions : `{{steps.a.status_code}} == 200 and contains({{input.nom}}, 'x')` |
| Secrets | Variables secrètes (jamais renvoyées par l'API), **masquées** dans les journaux d'exécution |
| Sécurité | Auth par jeton signé, mots de passe scrypt, limitation des essais de connexion, protection **SSRF**, taille des réponses/webhooks bornée, évaluateur d'expressions sans `eval` |
| Interface | Tableau de bord (graphique 7 jours, pires workflows), constructeur, gabarits de départ, import/export JSON, suivi en direct des exécutions |

## Configuration (variables d'environnement)

| Variable | Défaut | Rôle |
|---|---|---|
| `AUTOLOGIK_DATABASE_URL` | `sqlite:///./autologik.db` | Base de données |
| `AUTOLOGIK_SECRET_KEY` | générée dans `.autologik_secret` | Signature des jetons |
| `AUTOLOGIK_AUTH` | `true` | `false` désactive l'authentification (dev local seulement) |
| `AUTOLOGIK_ALLOW_PRIVATE_URLS` | `false` | Autorise les étapes HTTP vers localhost / réseaux privés |
| `AUTOLOGIK_RETENTION_DAYS` | `30` | Purge des exécutions terminées (`0` = jamais) |
| `AUTOLOGIK_MAX_WORKERS` | `8` | Exécutions simultanées |
| `AUTOLOGIK_CORS_ORIGINS` | localhost dev | Origines autorisées, séparées par des virgules |
| `AUTOLOGIK_SMTP_HOST/PORT/USER/PASSWORD/FROM` | — | Requis pour l'étape `email` |

## Exemple : appeler un webhook

```bash
curl -X POST "http://localhost:8000/api/hooks/<workflow_id>/<token>?wait=true" \
     -H 'Content-Type: application/json' -d '{"event": "order.created"}'
```

## Tests

```bash
pip install -r requirements-dev.txt && python -m pytest -q
cd frontend && npm ci && npm run build
```

## Limites connues

- Planificateur et file d'exécution **dans le processus** : garder un seul worker uvicorn (le `Dockerfile` le fait).
- Les valeurs des secrets sont stockées en clair dans la base (masquées partout ailleurs) : protéger le fichier/volume de la base.
- La protection SSRF valide le DNS avant la requête ; elle ne couvre pas un rebinding DNS très ciblé.
- Les migrations sont limitées à des ajouts de colonnes simples (pas d'Alembic pour l'instant).
