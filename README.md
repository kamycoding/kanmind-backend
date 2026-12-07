# KanMind Backend

A REST API for a Kanban-style task management application, built with Django and Django REST Framework. It provides email-based registration and login, token authentication, boards with members, tasks with assignees and reviewers, and task comments.

Developed as a backend course project at Developer Akademie. The matching frontend is in the [official KanMind frontend repository](https://github.com/Developer-Akademie-Backendkurs/project.KanMind).

## Prerequisites

- Python 3.14 (the version used in development)
- Git
- [Bruno](https://www.usebruno.com/) (optional, for the API collection)

## Quickstart

1. Clone the repository and enter it:

   ```bash
   git clone https://github.com/kamycoding/kanmind-backend.git
   cd kanmind-backend
   ```

2. Create and activate a virtual environment:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

   On Windows, activate with `.venv\Scripts\activate`.

3. Install the dependencies:

   ```bash
   pip install -r requirements.txt
   ```

4. Create the environment file:

   ```bash
   cp .env.example .env
   ```

5. Generate a secret key and paste it into `.env` as `DJANGO_SECRET_KEY`:

   ```bash
   python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
   ```

6. Apply the migrations (they are version-controlled):

   ```bash
   python manage.py migrate
   ```

7. Start the development server:

   ```bash
   python manage.py runserver
   ```

The API is now served at `http://127.0.0.1:8000/api/`.

## Configuration

Settings are read from `.env` in the repository root. Without `DJANGO_SECRET_KEY` the server does not start.

| Variable | Required | Description |
|---|---|---|
| `DJANGO_SECRET_KEY` | yes | Django secret key. Keep it private. |
| `DJANGO_DEBUG` | no | `True` enables debug mode. Anything else, or unset, means `False`. |
| `DJANGO_CORS_ALLOWED_ORIGINS` | no | Comma-separated browser origins allowed to call the API. Unset means `http://127.0.0.1:5500,http://localhost:5500` (VS Code Live Server). |

The database is SQLite (`db.sqlite3` in the repository root). `.env` and `db.sqlite3` are not version-controlled.

## Authentication

The API uses DRF `TokenAuthentication`. Registration (`POST /api/registration/`) and login (`POST /api/login/`) return a `token`. Send it with every other request:

```http
Authorization: Token <your-token>
```

Requests without a valid token receive `401`.

## Frontend

The [official KanMind frontend](https://github.com/Developer-Akademie-Backendkurs/project.KanMind) is plain HTML and JavaScript. It calls the API at `http://127.0.0.1:8000/api/` (`API_BASE_URL` in `shared/js/config.js`) and sends the token as `Authorization: Token <token>`.

1. Start the backend as in the Quickstart (`python manage.py runserver`, which serves `127.0.0.1:8000`).
2. Open the frontend folder in VS Code and run `index.html` with **Open with Live Server**. Live Server serves it at `http://127.0.0.1:5500` by default.

The browser only accepts API responses for origins listed in `DJANGO_CORS_ALLOWED_ORIGINS`. If Live Server uses another host or port, add that origin, for example `DJANGO_CORS_ALLOWED_ORIGINS=http://127.0.0.1:5500,http://127.0.0.1:5501`, and restart the backend. Any origin not listed is rejected; there is no allow-all setting.

Board membership rules:

- Only board members can create, edit and comment on tasks. The board owner is not added automatically, so add your own email as a member when you create a board.
- Removing a member keeps their task assignments, but hides those tasks from their "assigned to me" and "reviewing" lists until they rejoin the board.
- A task whose assignee or reviewer is no longer a member cannot be updated until that assignment is cleared or replaced with a current member.

The frontend's guest login uses `kevin@kovacsi.de` with password `asdasdasd`. That account does not exist by default; to use guest login, create it:

```bash
python manage.py shell -c "from auth_app.models import User; User.objects.create_user('kevin@kovacsi.de', 'asdasdasd', fullname='Kevin Kovacsi')"
```

## API Testing with Bruno

The collection is in [bruno/](bruno/). With the server running:

1. Open the `bruno` folder in Bruno as a collection.
2. Select the `Development` environment (`base_url` is `http://127.0.0.1:8000`).
3. Run the folders in this order: `Authentication`, `Boards`, `Tasks`, `Cleanup`.

Requests depend on each other: `Register user` creates a new account on every run and stores `email`, `token` and `user_id`; `Create board` stores `board_id`; `Create task` stores `task_id`; `Create comment` stores `comment_id`. A request that is run before the one it depends on fails with a message naming the missing request. `Cleanup` deletes the comment, then the task, then the board created during the run, so run it last.

## Automated Tests

```bash
python manage.py test
```

The tests use a temporary database and need the `.env` file from the Quickstart. They cover the response contracts, authentication, permissions and validation of all 16 endpoints, plus CORS and the admin. To run a single app, name it, for example `python manage.py test boards_app`.

## Django Admin

Create a superuser (the prompts ask for email, full name and password):

```bash
python manage.py createsuperuser
```

Then sign in at `http://127.0.0.1:8000/admin/` with the email and password. Users, boards, tasks and comments are registered in the admin.

## Development Status

All 16 API endpoints are implemented:

- Registration, login and email lookup
- Boards: list, create, retrieve, update, delete
- Tasks: create, list assigned to me, list reviewing, update, delete
- Comments: list, create, delete

Not included: production deployment settings (`ALLOWED_HOSTS` is empty, so the server runs only with `DJANGO_DEBUG=True`).

Verification (commit `cc699a7`, Python 3.14, Linux):

- **Fresh clone:** cloned from GitHub and set up exactly as in the Quickstart, with a new virtual environment, secret key and database. All Django tests passed, and the API and Django Admin responded. Windows and macOS have not been tested.
- **Frontend:** the official frontend was driven in Chrome with two users (board owner and member): registration, login, boards, tasks in all four columns, both dashboard lists, "Move to", priority updates, comments, removing and re-adding a member, and deleting comments, tasks and the board.
- **Bruno:** all 16 requests and their test scripts passed with the Bruno CLI against a fresh database.
- **Official Developer Akademie Postman tests:** not run.
