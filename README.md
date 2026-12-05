# UkayTaNa

UkayTaNa is a Django full-stack web app for discovering Cebu ukay-ukay sellers.
The interface is rendered with Django templates, and PostgreSQL stores account
and application data.

## Requirements

- Python 3.11 or newer
- PostgreSQL, or a Supabase PostgreSQL database

## Local setup (Windows PowerShell)

1. Create and activate a virtual environment:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

2. Install Python dependencies:

   ```powershell
   python -m pip install -r requirements.txt
   ```

3. Copy `.env.example` to `.env` and set a private `SECRET_KEY` and the
   PostgreSQL connection values. For a local PostgreSQL server, set
   `DB_SSLMODE=disable`; for Supabase, use the database host and credentials
   from its connection settings and keep SSL enabled.

   ```powershell
   Copy-Item .env.example .env
   ```

   Never commit `.env` or share its credentials. For persistent photo storage,
   configure all five `SUPABASE_*` values in `.env` using the S3 endpoint,
   region, bucket, and server-side access keys from your Supabase Storage
   settings. Create a private bucket; the app generates temporary signed URLs
   when displaying images. These S3 access keys have full storage access and
   must remain server-side.

   With `DEBUG=True`, leaving all `SUPABASE_*` storage values blank uses local
   storage for development only. Production (`DEBUG=False`) requires the full
   Supabase Storage configuration and an HTTPS endpoint.

4. Create the database tables and an administrator account:

   ```powershell
   python manage.py migrate
   python manage.py createsuperuser
   ```

5. Start the Django development server:

   ```powershell
   python manage.py runserver
   ```

   Open `http://127.0.0.1:8000/`. Registration is at
   `http://127.0.0.1:8000/accounts/signup/`.

Run the automated checks with `python manage.py check`. Django uses PostgreSQL
for the app and test database; the configured PostgreSQL user must be allowed
to create test databases.

## Production deployment on Render

The branded 404 and 500 pages are used when `DEBUG=False`. With `DEBUG=True`,
Django intentionally displays its technical debug page instead. The production
configuration below sets `DEBUG=False` and serves collected static files with
WhiteNoise.

The deployment changes follow this branch order: `fix/invalid` →
`deploy/production-settings` → `develop` → `main`. Render should deploy only
from `main`, after the changes have been reviewed and merged through that
sequence.

1. **Prepare the hosted services.** Create a Supabase PostgreSQL database and a
   private Storage bucket. Keep the database and S3-compatible Storage
   connection values available for Render environment variables. Rotate any
   Storage credentials that were previously committed or shared.
2. **Promote the code through the project branches.** Push the completed
   deployment work on `deploy/production-settings`, merge that branch into
   `develop`, then merge the updated `develop` branch into `main`. Confirm the
   `fix/invalid` change is included before promoting `develop`.
3. **Create the Render service.** In Render, choose **New > Web Service**, link
   this GitHub repository, and set the branch to `main`.
4. **Set the build command** to:

   ```text
   pip install -r requirements.txt && python manage.py collectstatic --no-input
   ```

5. **Set the start command** to:

   ```text
   python manage.py migrate --noinput && gunicorn ukaytana.wsgi:application --bind 0.0.0.0:$PORT --workers 1 --threads 2 --timeout 120
   ```

6. **Add environment variables in Render.** Never commit their values. Set:

   - `SECRET_KEY`: generate a new, private Django secret in Render.
   - `DEBUG`: `False`.
   - `ALLOWED_HOSTS`: the exact Render hostname, without `https://`.
   - `CSRF_TRUSTED_ORIGINS`: the exact HTTPS origin, for example
     `https://your-service.onrender.com`.
   - `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`, and
     `DB_SSLMODE=require`: values from Supabase PostgreSQL.
   - `SUPABASE_STORAGE_BUCKET`, `SUPABASE_S3_ENDPOINT_URL`,
     `SUPABASE_S3_REGION`, `SUPABASE_S3_ACCESS_KEY_ID`, and
     `SUPABASE_S3_SECRET_ACCESS_KEY`: values for the private bucket.

   The production settings reject missing host/CSRF configuration, database
   credentials, and Storage settings.
7. **Deploy and verify.** Wait for the build and startup to succeed. Confirm
   migrations completed in the deploy logs, then open the public HTTPS URL
   without signing in to Render. Check that CSS and images load, try an invalid
   URL and confirm the branded 404 (not Django's debug page), and test login
   and buyer/seller/admin flows.
8. **Create demo data.** Create the administrator with
   `python manage.py createsuperuser` using Render Shell if available, or run
   it from a trusted local environment configured for the hosted database.
   Register buyer and seller accounts through the deployed site, add sample
   listings and photos, and keep demo passwords out of source control.

Render's free web services may sleep when idle, so the first request after a
period of inactivity can take longer. A Render URL and HTTPS certificate are
provided by the platform; no Render login is needed for public visitors.
## Tests

Activate the virtual environment, configure a test-capable PostgreSQL database
in `.env`, then run:

```powershell
python manage.py test
```

Listing photo tests use temporary local storage and do not upload test files to
Supabase. The signed-URL test uses dummy credentials and makes no network
requests.

## Account features

- Buyer and seller registration with unique usernames and case-insensitive
  unique email addresses, validated email, and matching passwords.
- Django authentication with hashed passwords, login, POST logout, and
  login-protected profile pages.
- Role-specific dashboards with server-side access checks.
- Personal profile viewing and editing, including seller shop details and an
  optional profile photo.

## Core feature: Item Listing & Marketplace (PD2)

Sellers publish women's secondhand clothing listings and buyers browse them.
The feature works end to end: PostgreSQL/Supabase models, Django views, forms
and URL routes, and Django templates.

- **Seller (Create / Update / Delete):** create, edit and delete own listings
  (title, category, description, size, condition, price, up to 5 photos);
  publish, unpublish and mark as sold from **My listings**.
- **Buyer (Read):** browse published listings with keyword search, filters
  (category, size, condition, price range) and sorting (newest, oldest, price).
- **Rules:** price must be greater than ₱0; at most 5 photos (5 MB each, images
  only); a listing needs at least one photo to be published; sold listings can
  no longer be edited or republished; sellers can only change their own
  listings; buyers only see published listings from active sellers.
- **Models:** `Listing` (ForeignKey to `CustomUser` as seller) and
  `ListingPhoto` (ForeignKey to `Listing`).
- **Dashboards:** sellers see listing counts and their latest listings, buyers
  see the latest published listings, and administrators can review all listings
  and unpublish or delete them from the in-app listing management page.

Payments and meetups are arranged by users outside the system. When Supabase
Storage is configured, uploaded listing and profile photos are stored in the
configured bucket while the database stores their object paths. Local media
storage is available only for development with `DEBUG=True`.

### Setup steps

1. Copy `.env.example` to `.env` and fill in your own database values.
2. Create and activate a virtual environment, then install the packages:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   ```

3. Apply the migrations and create an admin account:

   ```powershell
   python manage.py migrate
   python manage.py createsuperuser
   ```

4. Start the server and open http://127.0.0.1:8000/:

   ```powershell
   python manage.py runserver
   ```