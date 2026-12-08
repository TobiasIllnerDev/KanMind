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
The project uses Django, Django REST Framework, django-cors-headers, and SQLite.
No separate database server is required.

## Installation

Clone the repository and enter its root directory, where `manage.py` is located:

```bash
git clone https://github.com/TobiasIllnerDev/KanMind.git
cd KanMind
```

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

Install dependencies and apply all database migrations:

```bash
python -m pip install -r requirements.txt
python manage.py migrate
```

Migrations create a local `db.sqlite3` database. The database and virtual
environments are excluded from Git. A fresh installation contains no demo users,
boards, tasks, or comments. No environment file is required for local development.

## Run the API

```bash
python manage.py runserver
```

The API base URL is `http://127.0.0.1:8000/api/`.
Use the trailing slash shown in each endpoint below.

The API root itself does not provide an endpoint index. Use a documented endpoint
such as `/api/boards/`; protected endpoints return `401` without a valid token.

## Django admin

Create a separate administrator account:

```bash
python manage.py createsuperuser
```

Open `http://127.0.0.1:8000/admin/` and sign in with the email address and password
you selected. Users, boards, tasks, and comments can be managed through the admin.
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

Both responses include `token`, `fullname`, `email`, and `user_id`. Use the
returned token on protected API requests:

```http
Authorization: Token YOUR_TOKEN
Content-Type: application/json
```

Registration and login are public. All other API endpoints require token
authentication. Tokens are local credentials; use your own accounts and tokens
when running the Postman collection.

## API endpoints

All paths below are relative to `/api/`.

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `registration/` | Register a user |
| POST | `login/` | Sign in and receive a token |
| GET | `boards/` | List owned boards and boards the user belongs to |
| POST | `boards/` | Create a board and select its members |
| GET | `boards/{board_id}/` | Retrieve a board and its tasks |
| PATCH | `boards/{board_id}/` | Update a board's title or members |
| DELETE | `boards/{board_id}/` | Delete a board as its owner |
| GET | `email-check/?email=example@example.com` | Find a registered user by email |
| GET | `tasks/assigned-to-me/` | List tasks assigned to the current user |
| GET | `tasks/reviewing/` | List tasks the current user is assigned to review |
| POST | `tasks/` | Create a task on a board |
| PATCH | `tasks/{task_id}/` | Partially update a task |
| DELETE | `tasks/{task_id}/` | Delete a task |
| GET | `tasks/{task_id}/comments/` | List a task's comments |
| POST | `tasks/{task_id}/comments/` | Add a comment |
| DELETE | `tasks/{task_id}/comments/{comment_id}/` | Delete a comment as its author |

### Boards and membership

Create a board with `title` and a list of existing user IDs in `members`:

```json
{
  "title": "Example project",
  "members": [1, 2]
}
```

Replace the example IDs with actual user IDs. The authenticated user becomes the
owner automatically. Ownership does not automatically add the owner to `members`;
include the owner's user ID if they also need membership.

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

Only board members can list or create comments. The author comes from the token
and cannot be chosen by the client. Responses contain `id`, `created_at`, `author`
(the author's full name), and `content`.

Comment lists are unpaginated and sorted from oldest to newest, with IDs breaking
timestamp ties. Tasks without comments return `[]`. Timestamps use UTC.
Only the comment author may delete a comment, including after leaving the board.
The comment must belong to the task specified in the URL.

Successful DELETE requests return `204 No Content` with an empty response body.
Validation, authentication, permission, and lookup failures use `400`, `401`,
`403`, and `404` respectively, as applicable to the endpoint.

## Frontend connection

Start the separately supplied frontend using a local HTTP server. The backend
allows these origins through CORS:

- `http://127.0.0.1:5500`
- `http://localhost:5500`
- `http://127.0.0.1:5501`
- `http://localhost:5501`

Set the frontend API base URL to `http://127.0.0.1:8000/api/`. If using another
frontend origin, add it to `CORS_ALLOWED_ORIGINS` in `core/settings.py`.
Register your own user; a fresh database has no predefined guest account.

## Tests and checks

Run the automated Django tests:

```bash
python manage.py test
```

Tests use a separate test database and do not overwrite the development database.
They cover authentication, board access, task operations, comments, cascading
deletion, admin pages and forms, and local CORS requests.

Additional Django checks:

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python -m pip check
```

Optional linting and formatting checks use the configuration in `pyproject.toml`:

```bash
python -m pip install ruff==0.17.6
python -m ruff check .
python -m ruff format . --check
```

The Postman collection is located at
[`postman/KanMind.postman_collection.json`](postman/KanMind.postman_collection.json).
Import it into Postman, start the API, and update request tokens, user IDs, and
board/task IDs for your local database. Run setup requests before dependent
requests and successful deletion requests after checks that require the data.
Collection variables store IDs for several test scenarios. Tests expecting empty
lists require fixtures without assignments or comments, as appropriate.

The project's Django tests and its own Postman checks do not establish the pass
rate of the separate Developer Akademie assessment tests. Run those separately
when they are available.

## Project structure

```text
core/           Django settings, root URLs, and integration smoke tests
auth_app/       Email-based users, registration, login, and user admin
kanban_app/     Boards, membership, permissions, and board admin
tasks_app/      Tasks, comments, permissions, and their admin pages
postman/        API collection and request tests
manage.py       Django management entry point
requirements.txt
pyproject.toml  Ruff configuration
```

Each application keeps its serializers, views, and URL routes in an `api/`
directory. Database schema changes are tracked in the applications' `migrations/`
directories.

## Configuration scope

The included settings target local development: SQLite, `DEBUG=True`, a local
development secret key, and localhost frontend origins. Before deploying, supply
a private secret key, disable debug mode, configure allowed hosts and frontend
origins, and follow Django's deployment checks. The current settings do not read
values from a `.env` file.
