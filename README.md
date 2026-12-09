# KanMind Backend

KanMind is a Django REST Framework API for a collaborative Kanban application.
It provides email-based authentication, boards, task assignments, reviews, and
task comments. This repository contains the backend; the frontend is provided
separately.

## Requirements

- Python 3.14 (the version used to verify this project)
- Git
- pip and Python's `venv` module

Runtime dependencies are pinned in [requirements.txt](requirements.txt).

The project uses Django, Django REST Framework, django-cors-headers,
python-dotenv, and SQLite. No separate database server is required.

## Installation

Clone the repository:

```bash
git clone https://github.com/TobiasIllnerDev/KanMind.git
cd KanMind
```

If the backend is located in a separate `backend` directory, enter it:

```bash
cd backend
```

Run all following commands from the directory containing `manage.py`.

### Create a virtual environment

Create and activate a virtual environment.

**Windows PowerShell:**

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

If PowerShell prevents activation, you can run commands directly with
`.\.venv\Scripts\python.exe` instead of `python`.

**macOS / Linux:**

```bash
python3.14 -m venv .venv
source .venv/bin/activate
```

### Install dependencies

Install all required Python packages:

```bash
python -m pip install -r requirements.txt
```

### Environment configuration

The Django secret key is stored outside the source code and loaded
from the `DJANGO_SECRET_KEY` environment variable.

For local development, create a `.env.local` file from the provided
`.env.example` template.

**Windows PowerShell:**

```powershell
Copy-Item .env.example .env.local
```

**macOS / Linux:**

```bash
cp .env.example .env.local
```

Generate a unique Django secret key:

```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Open the `.env.local` file and assign the generated secret key:

```dotenv
DJANGO_SECRET_KEY='your-generated-secret-key'
```

Replace `your-generated-secret-key` with the actual generated value.

The `.env.local` file must be located in the same directory as `manage.py`.

Django loads the environment file using python-dotenv. An existing
system environment variable takes precedence over the value stored
in `.env.local`.

The `DJANGO_SECRET_KEY` variable is required. Django cannot start
without a valid secret key.

The `.env.local` file contains private configuration and is excluded
from Git. Never commit or publicly share your secret key.

The `.env.example` file is included in the repository as a configuration
template and must not contain actual secret values.

### Database setup

Apply all database migrations:

```bash
python manage.py migrate
```

Migrations create a local `db.sqlite3` database. The database, virtual
environments, and private environment files are excluded from Git.

A fresh installation contains no demo users, boards, tasks, or comments.

### Verify the installation

Run the Django system checks:

```bash
python manage.py check
```

A successful configuration should produce the following output:

```text
System check identified no issues (0 silenced).
```

## Run the API

Start the Django development server:

```bash
python manage.py runserver
```

The API base URL is `http://127.0.0.1:8000/api/`.

Use the trailing slash shown in each endpoint below.

The API root itself does not provide an endpoint index. Use a documented endpoint
such as `/api/boards/`; protected endpoints return `401` without a valid token.

The Django development server is intended for local development only
and must not be used as a production server.

## Django admin

Create a separate administrator account:

```bash
python manage.py createsuperuser
```

Open `http://127.0.0.1:8000/admin/` and sign in with the email address and password
you selected.

Users, boards, tasks, and comments can be managed through the admin.

API requests still require a token even when you are signed in to the admin.

## Authentication

Register using `POST /api/registration/` with a JSON body:

```json
{
  "fullname": "Example User",
  "email": "example@example.com",
  "password": "Example-password-7284!",
  "repeated_password": "Example-password-7284!"
}
```

For subsequent sign-ins, send `POST /api/login/`:

```json
{
  "email": "example@example.com",
  "password": "Example-password-7284!"
}
```

Both responses include `token`, `fullname`, `email`, and `user_id`.

Use the returned token on protected API requests:

```http
Authorization: Token YOUR_TOKEN
Content-Type: application/json
```

Registration and login are public. All other API endpoints require token
authentication.

Tokens are local credentials; use your own accounts and tokens when running
the Postman collection.

Never commit authentication tokens or real user credentials to Git.

## API endpoints

All paths below are relative to `/api/`.

| Method | Path                                     | Purpose                                           |
| ------ | ---------------------------------------- | ------------------------------------------------- |
| POST   | `registration/`                          | Register a user                                   |
| POST   | `login/`                                 | Sign in and receive a token                       |
| GET    | `boards/`                                | List owned boards and boards the user belongs to  |
| POST   | `boards/`                                | Create a board and select its members             |
| GET    | `boards/{board_id}/`                     | Retrieve a board and its tasks                    |
| PATCH  | `boards/{board_id}/`                     | Update a board's title or members                 |
| DELETE | `boards/{board_id}/`                     | Delete a board as its owner                       |
| GET    | `email-check/?email=example@example.com` | Find a registered user by email                   |
| GET    | `tasks/assigned-to-me/`                  | List tasks assigned to the current user           |
| GET    | `tasks/reviewing/`                       | List tasks the current user is assigned to review |
| POST   | `tasks/`                                 | Create a task on a board                          |
| PATCH  | `tasks/{task_id}/`                       | Partially update a task                           |
| DELETE | `tasks/{task_id}/`                       | Delete a task                                     |
| GET    | `tasks/{task_id}/comments/`              | List a task's comments                            |
| POST   | `tasks/{task_id}/comments/`              | Add a comment                                     |
| DELETE | `tasks/{task_id}/comments/{comment_id}/` | Delete a comment as its author                    |

### Boards and membership

Create a board with `title` and a list of existing user IDs in `members`:

```json
{
  "title": "Example project",
  "members": [1, 2]
}
```

Replace the example IDs with actual user IDs.

The authenticated user becomes the owner automatically. Ownership does not
automatically add the owner to `members`; include the owner's user ID if they
also need membership.

Owners and members can retrieve and update boards. Only owners can delete them.

Updating `members` replaces the membership list. Omitting it preserves the list.

Deleting a board also deletes all its tasks and their comments.

### Tasks

A task creation request contains:

```json
{
  "board": 1,
  "title": "Review the API",
  "description": "Check the endpoint responses.",
  "status": "to-do",
  "priority": "medium",
  "assignee_id": 1,
  "reviewer_id": 2,
  "due_date": "2027-01-20"
}
```

- Valid statuses: `to-do`, `in-progress`, `review`, `done`.
- Valid priorities: `low`, `medium`, `high`.
- Dates use `YYYY-MM-DD`.
- Assignee and reviewer are optional, but selected users must be board members.
- Only board members can create or update tasks; ownership alone is insufficient.
- The task creator is recorded from the authenticated user.
- PATCH preserves omitted fields. The task's `board` cannot be changed.
- Set `assignee_id` or `reviewer_id` to `null` to remove that assignment.
- Task responses expand assignments into `id`, `email`, and `fullname` objects.
- Only the task creator or board owner can delete a task. Deletion also removes
  its comments.

Tasks created before the creator-tracking migration have no recorded creator.

Those existing tasks can be deleted by their board owner.

### Comments

Create a comment with a nonempty `content` field:

```json
{
  "content": "The endpoint is ready for review."
}
```

Only board members can list or create comments.

The author comes from the token and cannot be chosen by the client.

Responses contain `id`, `created_at`, `author` (the author's full name),
and `content`.

Comment lists are unpaginated and sorted from oldest to newest, with IDs breaking
timestamp ties.

Tasks without comments return `[]`. Timestamps use UTC.

Only the comment author may delete a comment, including after leaving the board.

The comment must belong to the task specified in the URL.

Successful DELETE requests return `204 No Content` with an empty response body.

Validation, authentication, permission, and lookup failures use `400`, `401`,
`403`, and `404` respectively, as applicable to the endpoint.

## Frontend connection

Start the separately supplied frontend using a local HTTP server.

The backend allows these origins through CORS:

- `http://127.0.0.1:5500`
- `http://localhost:5500`
- `http://127.0.0.1:5501`
- `http://localhost:5501`

Set the frontend API base URL to:

```text
http://127.0.0.1:8000/api/
```

If using another frontend origin, add it to `CORS_ALLOWED_ORIGINS`
in `core/settings.py`.

Register your own user; a fresh database has no predefined guest account.

## Tests and checks

Make sure the virtual environment is activated, all dependencies are
installed, and the `DJANGO_SECRET_KEY` environment variable is configured
before running any Django tests or management commands.

### Automated tests

Run the automated Django tests:

```bash
python manage.py test
```

Tests use a separate test database and do not overwrite the development database.

They cover authentication, board access, task operations, comments, cascading
deletion, admin pages and forms, and local CORS requests.

### Django and dependency checks

Run the following commands to verify the project configuration,
database migrations, and installed dependencies:

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python -m pip check
```

### Linting and formatting

Linting and formatting checks use Ruff and the configuration
in `pyproject.toml`.

Ruff is included in `requirements.txt`.

Run the linting checks:

```bash
python -m ruff check .
```

Check code formatting:

```bash
python -m ruff format . --check
```

### Postman

The Postman collection is located at
[`postman/KanMind.postman_collection.json`](postman/KanMind.postman_collection.json).

Import it into Postman, start the API, and update request tokens, user IDs, and
board/task IDs for your local database.

Run setup requests before dependent requests and successful deletion requests
after checks that require the data.

Collection variables store IDs for several test scenarios.

Tests expecting empty lists require fixtures without assignments or comments,
as appropriate.

The project's Django tests and its own Postman checks do not establish the pass
rate of the separate Developer Akademie assessment tests.

Run those separately when they are available.

## Project structure

```text
core/                   Django settings, root URLs, and integration tests
auth_app/               Email-based users, registration, login, and user admin
kanban_app/             Boards, membership, permissions, and board admin
tasks_app/              Tasks, comments, permissions, and their admin pages
postman/                API collection and request tests
.env.example            Environment configuration template
.env.local              Private local environment configuration (ignored)
.gitignore              Git exclusion rules
manage.py               Django management entry point
requirements.txt        Pinned Python dependencies
pyproject.toml          Ruff configuration
README.md               Project documentation
```

Each application keeps its serializers, views, and URL routes in an `api/`
directory.

Database schema changes are tracked in the applications' `migrations/`
directories.

The `.env.local` file is created during local setup and is not included
in the repository.

## Configuration scope

The included settings target local development:

- SQLite as the database backend.
- `DEBUG=True`.
- Localhost frontend origins.
- Token-based API authentication.
- An externally configured Django secret key.

The Django secret key is loaded from the `DJANGO_SECRET_KEY`
environment variable using python-dotenv.

For local development, the variable can be provided through a
`.env.local` file located next to `manage.py`.

For production, configure the secret key directly through the hosting
environment or a secure secrets management system.

## Security

Before deploying the application to a production environment:

- Generate and configure a unique production secret key.
- Set `DEBUG=False`.
- Configure `ALLOWED_HOSTS`.
- Restrict CORS origins to trusted frontend domains.
- Configure CSRF trusted origins where necessary.
- Use HTTPS.
- Use a production-ready WSGI or ASGI server.
- Review database configuration and access permissions.
- Keep dependencies up to date.
- Never commit secret keys, authentication tokens, or private credentials.

Run Django's deployment checks using the production configuration:

```bash
python manage.py check --deploy
```

The included development settings are not intended for direct production use.

For further information, refer to the official
[Django deployment checklist](https://docs.djangoproject.com/en/6.1/howto/deployment/checklist/).
