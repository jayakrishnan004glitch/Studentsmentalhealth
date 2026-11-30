# Web app (Next.js)

Public landing page + counsellor and admin portal (live alerts, alert detail, users, KTU study links).

## Run

```bash
cd web-app
cp .env.example .env.local   # Supabase URL + publishable key + API_BASE_URL
npm install
npm run dev                  # http://localhost:3000 (backend must run on :8000)
```

See the root README for routes and how to create the first admin.
