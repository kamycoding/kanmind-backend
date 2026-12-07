# KanMind Backend

A REST API for a Kanban-style task management application, built with Django and Django REST Framework. It provides email-based registration and login, token authentication, boards with members, and tasks with assignees and reviewers.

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

The database is SQLite (`db.sqlite3` in the repository root). `.env` and `db.sqlite3` are not version-controlled.

## Authentication

The API uses DRF `TokenAuthentication`. Registration (`POST /api/registration/`) and login (`POST /api/login/`) return a `token`. Send it with every other request:

```http
Authorization: Token <your-token>
```

Requests without a valid token receive `401`.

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

The tests use a temporary database and need the `.env` file from the Quickstart.

## Django Admin

Create a superuser (the prompts ask for email, full name and password):

```bash
python manage.py createsuperuser
```

Then sign in at `http://127.0.0.1:8000/admin/` with the email and password. Users, boards, tasks and comments are registered in the admin.

## Development Status

Work in progress. Implemented:

- Registration, login and email lookup
- Boards: list, create, retrieve, update, delete
- Tasks: create, list assigned to me, list reviewing, update, delete
- Comments: list, create, delete

Not implemented yet:

- CORS configuration (`django-cors-headers` is installed but not yet enabled), so browser-based frontend integration is untested
- Production deployment settings (`ALLOWED_HOSTS` is empty)

The setup above was run on a clean local clone of the repository (Python 3.14, Linux): dependencies installed, migrations applied, all 81 tests passed, and the server started. It has not been tested on Windows or macOS, or cloned from GitHub.
