# nut.

nut. finds recipes you can cook from what's already in your kitchen. Type or pick the ingredients you have. nut. reads typos and other names for the same food, then shows the closest recipes, with what each one is missing and the full steps. My Kitchen keeps what you have, and you can save recipes to come back to.

**Live demo:** https://muya123.pythonanywhere.com/

## Demo video

[![nut. demo video: My Kitchen page with the team on the call](docs/demo/thumbnail.jpg)](https://drive.google.com/file/d/1hQBcO_sJqqk4KNoLa_z4T-7gXvI2wLwQ/view)

An 11-minute walkthrough of MVP 3 by the whole team: how the app changed across the three MVPs, creating an account, finding and saving recipes, My Kitchen and To Buy, the tech stack, and how it's deployed. Click the picture to watch it on [Google Drive](https://drive.google.com/file/d/1hQBcO_sJqqk4KNoLa_z4T-7gXvI2wLwQ/view). A copy is in the repo at [`docs/demo/nut-demo-mvp3.mp4`](docs/demo/nut-demo-mvp3.mp4).

Built by team MARNK (Mark Kamuya, Alex Korablev, Ransith Weerasinghe, NF, Karolina Kędzia) for CS162 at Minerva University, Fall 2026. It's a Flask app with Jinja pages and a SQLite database.

## Get the code

```bash
git clone https://github.com/nfemmanuel/nut.git
cd nut
```

Already cloned under the old name (`marnk-162-nutrition`)? Point it at the renamed repo:

```bash
git remote set-url origin https://github.com/nfemmanuel/nut.git
```

## Run it locally

You need Python 3. From the repo root:

**Windows (PowerShell)**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r app_flask\requirements.txt
cd app_flask
flask --app nutrition init-db
flask --app nutrition seed-recipes
flask --app nutrition seed-ingredients
flask --app nutrition run
```

**macOS or Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r app_flask/requirements.txt
cd app_flask
flask --app nutrition init-db
flask --app nutrition seed-recipes
flask --app nutrition seed-ingredients
flask --app nutrition run
```

Then open http://127.0.0.1:5000. `init-db` creates the database in `app_flask/instance/` (git ignores it) and adds missing tables or recipe metadata columns, so it's safe to run again. `seed-recipes` downloads the 40 starter recipes from TheMealDB (internet needed, no API key), updates existing recipes' photos and source links, and adds new recipes; `seed-ingredients` loads their calories and macros from `nutrition/data/`. Both are safe to run again.

## Run the tests

From the repo root, with the virtual environment active:

```
python -m unittest discover -s app_flask/tests -t . -v
```

Test files go in `app_flask/tests/` and must be named `test_*.py`, or they won't be found.

## Run it with Docker

You need Docker running (on Windows and macOS, open Docker Desktop first). From the repo root:

```
docker compose up --build
```

Then open http://localhost:8000. The container listens on 5000, and Compose maps it to 8000 on your machine, because macOS uses port 5000 for AirPlay. On every start the container creates any missing tables, downloads the 40 starter recipes from TheMealDB (skipping ones it already has) and loads their calories and macros. The database lives in a Docker volume, so your data stays between restarts. Without internet the recipe download is skipped and the app starts with the recipes it already stored. Press Ctrl+C to stop it.

## Deploy

The testing deployment is hosted on PythonAnywhere's free tier. Until the home
page is merged, open the registration page directly:

https://muya123.pythonanywhere.com/register

The live deployment has been verified with all 40 starter recipes and their
ingredient data loaded.

After deploying recipe photos and source links, run `seed-recipes` once to
populate this metadata for recipes already in the database. `init-db` adds the
new nullable columns without deleting existing recipe data.

In the PythonAnywhere WSGI file, set `os.environ["NUTRITION_ENV"] = "production"`
before creating the Flask app. Keep `SECRET_KEY` in the host configuration
outside the repository. Production startup requires a non-development key and
the session cookie uses HTTPS. The local Docker and Python commands above use
the development settings.

To redeploy the latest `main`, open a PythonAnywhere Bash console and run. The folder on PythonAnywhere keeps its original name, `marnk-162-nutrition`. After the repo rename, run `git remote set-url origin https://github.com/nfemmanuel/nut.git` there once (the old URL redirects, so a pull works either way):

```bash
cd /home/muya123/marnk-162-nutrition
git pull --ff-only origin main
source .venv/bin/activate
python -m pip install -r app_flask/requirements.txt
python -m unittest discover -s app_flask/tests -t . -v
cd app_flask
flask --app nutrition init-db
flask --app nutrition seed-recipes
flask --app nutrition seed-ingredients
```

Then reload `muya123.pythonanywhere.com` from the PythonAnywhere **Web** page.
`init-db` also adds columns that newer code needs to tables that already
exist (listed in `NEW_COLUMNS` in `db.py`), so an older database keeps its
data. For example, NUT-73 adds `quantity` and `unit` to `inventory_items`;
items saved before it simply have no amount.
The deployment costs $0 on the free tier. Its SQLite database persists across
application reloads and code redeployments, and the free web app must be
renewed monthly from the PythonAnywhere dashboard.

## Repo layout

| Path | What's there |
| --- | --- |
| `app_flask/nutrition/` | The app: `create_app()` in `__init__.py`, the database in `db.py`, tables in `models.py`, `templates/` and `static/` |
| `app_flask/tests/` | `unittest` tests |
| `docs/` | Research and decisions, mirrored from our Confluence space |
| `spikes/` | Throwaway experiments, not app code (for example the nutrition API comparison) |

## How we work

Branching, tickets, PRs and reviews are in [CONTRIBUTING.md](CONTRIBUTING.md), and the stack choices are in [ADR-000](docs/adr/000-stack-and-workflow.md). Tickets live on the [Jira board](https://marnk-162.atlassian.net/jira/software/projects/NUT/boards).
