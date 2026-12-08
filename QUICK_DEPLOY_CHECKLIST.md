# Quick Zero-Cost Deploy Checklist (Copy-Paste Ready)

Everything is pre-configured. Follow these 4 short steps:

---

## Step 1: Upload to GitHub (2 min)
1. Go to **https://github.com/new** and create a repository named `jecrc-bus-tracker`.
2. Extract `jecrc-bus-tracker-ready.zip` and upload all extracted files (or push with Git).

---

## Step 2: Create Free Persistent Database on Neon (1 min)
1. Go to **https://neon.tech** → Sign in with GitHub (No credit card).
2. Create project `jecrc-bus` → Copy the **Connection String**:
   `postgresql://...aws.neon.tech/neondb?sslmode=require`

---

## Step 3: Deploy Backend on Render (3 min)
1. Go to **https://render.com** → Sign in with GitHub (No credit card).
2. Click **New → Blueprint** → Select your `jecrc-bus-tracker` repo (Render reads `render.yaml` automatically!).
3. When prompted for Environment Variables, paste:
   - `DATABASE_URL`: *(paste your Neon Connection String)*
   - `CORS_ORIGINS`: `*` *(update to `https://<your-site>.pages.dev` after Step 4)*
   - `SECRET_KEY`: `I7wD0i9PffqrreILZYt-HWWiNLoONGbmAXfbaDzzROo`
   - `JWT_SECRET_KEY`: `wdUKP9-vFixfDTn8U4BuVEpOIfpRC-arn4Vx-2ouYuM`
4. Copy your live Render URL, e.g. `https://jecrc-bus-tracker-api.onrender.com`.

---

## Step 4: Deploy Frontend on Cloudflare Pages (2 min)
1. Go to **https://dash.cloudflare.com** → **Workers & Pages → Create → Pages → Connect to Git**.
2. Select `jecrc-bus-tracker` and set:
   - **Root directory:** `frontend`
   - **Build command:** `npm run build`
   - **Build output directory:** `dist`
3. Add Environment Variables:
   - `VITE_API_BASE_URL` = `https://jecrc-bus-tracker-api.onrender.com`
   - `VITE_SOCKET_URL` = `https://jecrc-bus-tracker-api.onrender.com`
4. Deploy! Then paste your `.pages.dev` URL into Render's `CORS_ORIGINS` env var.

---

## Local One-Click Shortcuts (Already on Your PC)
- **Start App & Open Browser:** Double-click `START_JECRC_APP.bat`
- **Run All Tests & Build:** Double-click `RUN_ALL_TESTS.bat`
