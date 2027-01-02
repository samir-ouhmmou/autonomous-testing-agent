# Autonomous Testing Agent

Agent de test autonome pour applications web. Il explore une application, génère des cas de test structurés via un LLM, les exécute dans Chromium (Playwright) et produit des rapports HTML et JSON avec captures d'écran et journaux.

## Fonctionnalités

- Gestion de projets (nom et URL de l'application à tester)
- Génération de cas de test JSON validés par Pydantic à partir d'un objectif en langage naturel
- Exécution automatisée avec Playwright (Chromium)
- Captures d'écran automatiques à chaque échec et en fin de test
- Journaux console, erreurs JS et requêtes réseau
- Rapports HTML (échappés contre XSS) et JSON dans `reports/`
- **Testeur de code Java / JavaScript** (génération de cas JSON par LLM + exécution locale encadrée via Node.js / JDK)
- **Analyse de dépôt GitHub public** (plan QA, risques et chargement des fichiers `.java`/`.js` dans le testeur)
- **TestBot** : chatbot IA QA intégré dans le tableau de bord
- Tableau de bord web React + Vite (thème sombre moderne)

## Stack technique

| Partie | Technologie |
|---|---|
| Backend | Python 3.11+, FastAPI, Pydantic |
| Navigateur | Playwright (Chromium) |
| Base de données | SQLite |
| LLM | Multi-fournisseur (`LLMClient`) : Gemini, Groq (`gsk_...`), OpenAI (`sk-...`) avec auto-détection |
| Code Runner | Node.js (JavaScript) et JDK `javac`/`java` (Java) |
| Frontend | React, Vite |

## Structure

```text
autonomous-testing-agent/
├── backend/
│   ├── agents/
│   │   ├── planner_agent.py     # génération des cas de test JSON
│   │   ├── executor_agent.py    # exécution Playwright avec timeouts et captures
│   │   └── reporting_agent.py   # rapports HTML et JSON dans reports/
│   ├── api/
│   │   ├── projects.py          # routes projets
│   │   └── tests.py             # génération, exécution et résultats
│   ├── models/
│   │   ├── test_case.py         # projets, actions, étapes, cas de test
│   │   └── test_results.py      # statuts, résultats, captures, journaux
│   ├── services/
│   │   ├── database.py          # persistance SQLite
│   │   ├── llm_service.py       # interface LLMClient et client Gemini
│   │   ├── orchestrator.py      # orchestration planification/exécution/rapports
│   │   └── security.py          # validation ALLOWED_HOSTS, sanitisation, chemins sûrs
│   ├── tools/
│   │   ├── browser_tool.py      # navigation, actions, assertions, snapshot page
│   │   ├── log_tool.py          # journaux console et réseau
│   │   └── screenshot_tool.py   # captures PNG dans reports/screenshots/
│   ├── config.py                # chargement .env
│   └── main.py                  # point d'entrée FastAPI et CORS
├── frontend/dashboard/          # tableau de bord React + Vite
├── reports/                     # rapports et captures générés
├── tests/                       # tests pytest (LLM simulé) et page demo_app/
├── .env.example
├── pytest.ini
└── requirements.txt
```

## Installation

Prérequis : Python 3.11+, Node.js (version LTS) et une clé API LLM (Gemini par défaut).

```bash
# Backend (depuis la racine du projet)
python -m venv .venv
.\.venv\Scripts\activate.bat       # Windows : .venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium
cp .env.example .env             # Windows : copy .env.example .env
```

```bash
# Frontend
cd frontend/dashboard
npm install
```

## Configuration

Renseignez le fichier `.env` à partir de `.env.example` :

| Variable | Description |
|---|---|
| `LLM_PROVIDER` | `auto` (défaut), `gemini`, `groq` ou `openai` |
| `LLM_API_KEY` | Clé API du fournisseur LLM (dans `.env`, jamais dans `.env.example` ni dans le code) |
| `LLM_MODEL` | Nom du modèle (ex : `gemini-2.5-flash`, `openai/gpt-oss-20b`, `gpt-4o-mini`) |
| `DATABASE_URL` | Exemple : `sqlite:///./testing_agent.db` |
| `ALLOWED_HOSTS` | Domaines autorisés pour les tests, séparés par des virgules (ex : `localhost,127.0.0.1`) |
| `HEADLESS` | `true` pour un navigateur sans interface graphique |
| `STEP_TIMEOUT_MS` | Délai d'attente maximal par étape (défaut : `10000`) |
| `TEST_TIMEOUT_SECONDS` | Délai global maximal par test (défaut : `60`) |
| `MAX_STEPS_PER_TEST` | Nombre maximal d'étapes autorisées par test (défaut : `15`) |
| `CODE_TIMEOUT_SECONDS` | Délai maximal d'exécution d'un test Java/JS (défaut : `8`) |
| `REPORTS_DIR` | Dossier des rapports générés (défaut : `reports`) |
| `CORS_ORIGINS` | Origines CORS autorisées (défaut : `http://localhost:5173,http://127.0.0.1:5173`) |

## Lancement

```bash
# Terminal 1, depuis la racine
uvicorn backend.main:app --reload

# Terminal 2
cd frontend/dashboard
npm run dev
```

- API : http://localhost:8000
- Documentation de l'API : http://localhost:8000/docs
- Tableau de bord : http://localhost:5173

## API

| Méthode | Route | Rôle |
|---|---|---|
| GET | `/api/health` | Vérifier l'état de l'API |
| GET | `/api/llm/status` | Vérifier le fournisseur et le modèle LLM actifs (sans exposer la clé) |
| POST | `/api/projects` | Créer un projet |
| GET | `/api/projects` | Lister les projets |
| GET | `/api/projects/{project_id}` | Récupérer un projet |
| GET | `/api/tests` | Lister les cas de test (`?project_id=` optionnel) |
| GET | `/api/tests/{test_id}` | Récupérer un cas de test |
| POST | `/api/tests/generate` | Générer des cas de test web |
| POST | `/api/tests/{test_id}/run` | Exécuter un test web |
| GET | `/api/tests/{test_id}/results` | Consulter les résultats d'un test |
| GET | `/api/reports/{file_path}` | Télécharger un rapport HTML/JSON ou une capture |
| GET | `/api/code/status` | Vérifier la disponibilité de Node.js et du JDK Java |
| POST | `/api/code/generate` | Générer des cas de test structurés pour du code Java/JS |
| POST | `/api/code/run` | Exécuter des tests unitaires sur du code Java/JS |
| POST | `/api/github/analyze` | Analyser un dépôt GitHub public |
| POST | `/api/github/file` | Charger un fichier `.java`/`.js` d'un dépôt GitHub public |
| POST | `/api/chat` | Discuter avec TestBot |

## Tests

```bash
pytest
```

Les tests utilisent un LLM simulé (`tests/conftest.py`) et une page de démonstration locale (`tests/demo_app/index.html`) exécutée dans Chromium réel.

## Sécurité

- **Aucune exécution de code LLM** : le modèle renvoie uniquement du JSON structuré validé par Pydantic (`TestAction` fermé : `goto`, `click`, `fill`, `press`, `select`, `wait`, `assert_text`, `assert_visible`, `assert_url`, `assert_title`).
- **Restriction de domaines (`ALLOWED_HOSTS`)** : uniquement `http`/`https`, identifiants dans l'URL interdits, contrôle avant navigation, interception réseau via `page.route` et blocage des redirections HTTP `3xx` vers des domaines non autorisés.
- **Défense contre l'injection de prompt** : le contenu de la page testée est nettoyé, tronqué et isolé dans `<untrusted_page_data>` en tant que donnée passive.
- **Limites d'exécution** : délais d'attente par étape et global, limite du nombre d'étapes par test et troncature des journaux.
- **Rapports sûrs** : échappement HTML systématique dans les rapports générés, prévisualisation dans un `iframe` sandboxé et contrôle anti *path traversal* sur `/api/reports/{file_path}`.
- **Gestion des secrets** : aucune clé API dans le code source ; configuration exclusivement via `.env`.
