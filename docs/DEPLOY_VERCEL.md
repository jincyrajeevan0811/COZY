# Deploy COZY on Vercel (free)

COZY runs on Vercel as a serverless Django app. Vercel has **no permanent disk**, so you need
two more free services:

| Need | Free service used in this guide |
|---|---|
| Hosting (Django) | **Vercel** – Hobby plan |
| Database (PostgreSQL) | **Supabase** – free project |
| Product & banner images | **Supabase Storage** – same project (S3-compatible) |

> **Important:** Vercel's free Hobby plan is for **personal, non-commercial use only**.
> It is fine for a demo, a portfolio or testing. Before you take real orders, move to
> Vercel Pro, or host the Docker version on a server.

---

## Using MySQL instead of PostgreSQL (TiDB Cloud Starter, free)

COZY works with MySQL on Vercel through the PyMySQL driver (no build tools needed).
TiDB Cloud Starter is a free MySQL-compatible database:

1. Sign up at https://tidbcloud.com → create a **Starter** cluster (free) in the region closest to you.
2. Open the cluster → **SQL Editor** → run `CREATE DATABASE cozy;`
3. Click **Connect** → **Generate Password** (save it). Note the **Host**, **Port** (4000) and **User**.
4. Your connection URL is:
   ```
   DATABASE_URL=mysql://<user>:<password>@<host>:4000/cozy?ssl-mode=REQUIRED
   ```
   Example: `mysql://3xAbc.root:MyPass123@gateway01.ap-southeast-1.prod.aws.tidbcloud.com:4000/cozy?ssl-mode=REQUIRED`
5. Continue with step 2 below (migrate from your computer), then add `DATABASE_URL` in Vercel.
   For image uploads you still need object storage (step 1, points 3–4: a Supabase Storage bucket works on its own).
6. In Vercel → Settings → Functions → Function Region, pick the region matching your TiDB host
   (`ap-southeast-1` → Singapore `sin1`, `ap-northeast-1` → Tokyo `hnd1`, `us-east-1` → Washington `iad1`).

## 1. Create the Supabase project (database + image storage)

1. Sign up at https://supabase.com → **New project**. Choose a region close to your customers
   (e.g. *Mumbai / ap-south-1*) and save the database password.
2. **Database URL:** click **Connect** (top bar) → copy the **Transaction pooler** URI (port `6543`).
   Replace `[YOUR-PASSWORD]` with your password and add `?sslmode=require` at the end:
   ```
   postgresql://postgres.<ref>:<password>@aws-0-ap-south-1.pooler.supabase.com:6543/postgres?sslmode=require
   ```
   If your password has special characters such as `@ # / :`, URL-encode them (`@` → `%40`, `#` → `%23`).
3. **Image bucket:** go to **Storage** → **New bucket** → name it `cozy-media` → tick **Public bucket** → Create.
4. **Storage keys:** go to **Project Settings → Storage** → **S3 Connection**. Note the **Endpoint** and **Region**,
   then click **New access key** and copy the *Access key ID* and *Secret access key*.

You now have these values:

```
DATABASE_URL=postgresql://postgres.<ref>:<password>@...pooler.supabase.com:6543/postgres?sslmode=require
S3_BUCKET=cozy-media
S3_ENDPOINT_URL=https://<ref>.supabase.co/storage/v1/s3
S3_REGION=ap-south-1
S3_ACCESS_KEY_ID=...
S3_SECRET_ACCESS_KEY=...
S3_PUBLIC_DOMAIN=<ref>.supabase.co/storage/v1/object/public/cozy-media
```

## Automatic database setup on Vercel

Every Vercel build runs `scripts/vercel_build.py` (configured in `pyproject.toml`). When `DATABASE_URL` is set it:

1. applies migrations,
2. loads the demo catalogue if the shop has no products (with photos only when `S3_*` storage is configured),
3. creates an admin account if you set `DJANGO_SUPERUSER_EMAIL` and `DJANGO_SUPERUSER_PASSWORD`.

**Diagnostics:** open `https://<your-site>/healthz/?key=<CRON_SECRET>` to see the database connection,
pending migrations, product/admin counts and the exact error if the home page fails.

## 2. Create the tables and load data from your computer (optional)

Vercel doesn't run `migrate`, so you run it once from your own computer against Supabase.

1. Put the values from step 1 in your local `.env` file (keep `DJANGO_DEBUG=True` locally).
2. Run:
   ```bash
   git pull
   pip install -r requirements.txt
   python manage.py makemigrations accounts categories products inventory cart wishlist coupons shipping \
     orders payments reviews notifications support website_settings dashboard
   python manage.py migrate          # creates the tables in Supabase and loads demo data with photos
   python manage.py createsuperuser  # your admin login for the live site
   ```
   If demo data was not loaded automatically, run `python manage.py seed_cozy`.
3. Commit the generated migration files so everyone uses the same schema:
   ```bash
   git add apps/*/migrations/*.py
   git commit -m "Add database migrations"
   git push
   ```
4. To go back to local development with SQLite, comment out `DATABASE_URL` and the `S3_*` lines in `.env`.

## 3. Deploy on Vercel

1. Sign up at https://vercel.com with GitHub → **Add New… → Project** → import **COZY**.
   Vercel detects Django from `manage.py` automatically; you don't need to change any build settings.
2. Before clicking Deploy, open **Environment Variables** and add:

   | Name | Value |
   |---|---|
   | `DJANGO_SETTINGS_MODULE` | `config.settings.prod` |
   | `DJANGO_SECRET_KEY` | a long random string (generate one: `python -c "import secrets; print(secrets.token_urlsafe(50))"`) |
   | `DATABASE_URL` | from step 1 |
   | `S3_BUCKET`, `S3_ENDPOINT_URL`, `S3_REGION`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`, `S3_PUBLIC_DOMAIN` | from step 1 |
   | `SITE_URL` | `https://<your-project>.vercel.app` (update this after the first deploy if the name differs) |
   | `CRON_SECRET` | another long random string |
   | `DJANGO_ADMIN_URL` | e.g. `secure-django-admin/` |
   | `DASHBOARD_URL` | e.g. `cozy-admin/` |
   | `EMAIL_BACKEND` | `django.core.mail.backends.smtp.EmailBackend` (optional, for real emails) |
   | `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL` | your SMTP provider (optional) |
   | `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET` | **test** keys first (optional) |

3. Click **Deploy**. When it finishes, open `https://<your-project>.vercel.app`, and sign in at
   `/accounts/login/` with the admin you created.

Every `git push` to `main` redeploys automatically.

## 4. After the first deploy

- **Razorpay webhook:** `https://<your-project>.vercel.app/payments/webhook/razorpay/`
- **Scheduled job:** `vercel.json` runs `/orders/cron/release-unpaid/` once a day (the Hobby-plan maximum).
  The site also releases stock from unpaid online orders during normal traffic (at most every 10 minutes),
  so you don't need anything else.
- **Custom domain:** Vercel → Project → Settings → Domains. Then add it to `SITE_URL`, and to
  `DJANGO_ALLOWED_HOSTS` and `DJANGO_CSRF_TRUSTED_ORIGINS` (with `https://`), and redeploy.

## Limits to know on the free plans

- **Images up to 4 MB** per upload (Vercel's request limit is 4.5 MB).
- **First visit after idle time is slower** (cold start of a few seconds).
- Supabase free projects **pause after about a week without activity**. Open the dashboard and click *Restore*.
- Bulk uploads and reports run within Vercel's function time limit, so keep bulk CSV files modest (a few hundred rows).
- **Login rate limiting and caching are per server instance.** For stricter limits, add a free Redis
  (e.g. Upstash) and set `REDIS_URL`.

## Troubleshooting

| Problem | Fix |
|---|---|
| `DisallowedHost` / 400 Bad Request | Add your domain to `DJANGO_ALLOWED_HOSTS` and redeploy |
| `CSRF verification failed` on forms | Set `DJANGO_CSRF_TRUSTED_ORIGINS=https://your-domain` and redeploy |
| `relation "..." does not exist` | You haven't run `python manage.py migrate` against `DATABASE_URL` (step 2) |
| Images upload but don't show | Make sure the bucket is **Public** and `S3_PUBLIC_DOMAIN` ends with the bucket name |
| `ImproperlyConfigured: DJANGO_SECRET_KEY` during build | Add the environment variable in Vercel and redeploy |
| Build fails installing packages | Check that `requirements.txt` doesn't list `mysqlclient` (MySQL is only for Docker: `requirements-mysql.txt`) |
| Pages look unstyled | Redeploy. Vercel runs `collectstatic` during the build and serves `/static/` from its CDN |
