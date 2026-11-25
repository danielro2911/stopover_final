# StopOver – Interest-Based Road Trip Planner for Groups

Django 5 · PostgreSQL · Bootstrap 5 · HTMX · Python 3.12

StopOver is a web application for collaborative multi-day road trip planning.

Groups of 2–6 people can join a trip without creating an account, define their personal interests, vote on suggested points of interest (POIs), and evaluate a generated travel plan using an integrated time-budget calculation. The application helps groups find stops that match shared interests while ensuring the planned route remains feasible within the available travel time.

---

## Features

- Create and manage multi-day road trips
- Join trips via invitation link or join code without creating an account
- Select personal interests from predefined categories
- Receive interest-based stop recommendations along the route
- Vote collaboratively on proposed stops
- Automatic time-budget calculation including:
  - Travel time
  - Stop duration
  - Required breaks
  - Safety buffer
- Public read-only sharing of finalized trip plans
- Responsive user interface built with Bootstrap and HTMX
- PostgreSQL-backed data storage
- Optional real-world routing using OpenRouteService

---

## Technology Stack

- Django 5
- PostgreSQL
- Python 3.12
- Bootstrap 5
- HTMX
- Docker Compose
- Pytest
- Playwright

---

## Getting Started

Clone the repository:

```powershell
git clone <repository-url>
cd stopover
```

### Create and Activate a Virtual Environment

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### Install Dependencies

```powershell
pip install -r requirements-dev.txt
```

### Create the Environment File

```powershell
copy .env.example .env
```

---

## Database Setup (PostgreSQL)

Start the PostgreSQL container:

```powershell
docker compose up -d db
```

Verify that the container is running:

```powershell
docker ps
```

Apply database migrations:

```powershell
python manage.py migrate
```

Import the sample points of interest:

```powershell
python manage.py load_pois
```

Create an administrator account:

```powershell
python manage.py createsuperuser
```

---

## Running the Application

Start the Django development server:

```powershell
python manage.py runserver
```

Open the application:

```text
http://127.0.0.1:8000
```

Open the administration interface:

```text
http://127.0.0.1:8000/admin
```

---

## Running Tests

Execute all automated tests:

```powershell
pytest
```

Run end-to-end tests:

```powershell
pip install -r requirements-e2e.txt
playwright install chromium
pytest -m e2e
```

---

## Project Structure

```text
config/             Django settings and URL configuration
pois/               POI and category management
trips/              Trip planning, voting and budgeting
trips/services/     Routing, suggestions and business logic
templates/          HTML templates
static/             Static assets
data/               Seed data and points of interest
tests/              Unit, integration and end-to-end tests
docs/               Technical and project documentation
```

---

## Managing POIs

The sample points of interest are stored in:

```text
data/pois.csv
```

After modifying the file, reload the data:

```powershell
python manage.py load_pois
```

Validate the file without importing:

```powershell
python manage.py load_pois --dry-run
```

Deactivate POIs that no longer exist in the CSV file:

```powershell
python manage.py load_pois --deactivate-missing
```

---

## Routing

By default, travel times are estimated based on distance and transport mode.

For real route calculations, create a free API key at:

https://openrouteservice.org/

Add the key to the `.env` file:

```env
ORS_API_KEY=your_api_key_here
```

If OpenRouteService is unavailable, StopOver automatically falls back to estimated travel times.

---

## Production Notes

Before deploying the application, configure the following environment variables:

```env
DJANGO_DEBUG=0
DJANGO_SECRET_KEY=your_secure_secret_key
DJANGO_ALLOWED_HOSTS=your-domain.com
```

Collect static files:

```powershell
python manage.py collectstatic
```

Remove expired trips regularly:

```powershell
python manage.py purge_expired_trips
```

For production environments with multiple application instances, replacing Django's default `LocMemCache` with Redis is recommended.

---

## Documentation

Additional project documentation can be found in the `docs/` directory, including:

- Requirements specification
- Software architecture
- Technical documentation
- Project management artifacts
- Code documentation
- Test documentation

---

## Author

Daniel Rohde

Developed as part of a university software engineering course.

---

## License

This project is intended for academic and educational purposes.
