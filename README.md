# 🎬 Insta Reel Analyser

Paste Instagram reel links → choose the parameters → click Run → see the results in a table and download an Excel file
(Results, Evidence, Transcripts).

- **Frontend** (`/frontend`): React + Vite + Tailwind website → hosted free on **Netlify**.
- **Backend** (`/backend`): Python FastAPI service that downloads each reel, reads its frames, audio and comments,
  checks the creator's profile, and asks Claude for the parameters → hosted free on a **Hugging Face Space** (Docker).
- Only cost: the **Claude API**, roughly $0.05–0.15 per reel.

Why two hosts? Netlify functions are too small and short-lived for video processing and speech-to-text, so the heavy
work runs on the Hugging Face Space and Netlify serves the website.

---

## One-time setup (about 30 minutes, no coding)

You need free accounts on **GitHub**, **Hugging Face** and **Netlify**, plus a **Claude Console** account with API credit.

### 1. Put the code on GitHub
1. On github.com click **New repository** → name it `insta-reel-analyser` → **Private** → Create.
2. Upload this whole folder (drag and drop the files on the repository page, or use GitHub Desktop).
   The `.gitignore` keeps secrets, media and `node_modules` out.

### 2. Create the Hugging Face Space (the backend)
1. On huggingface.co click your avatar → **New Space**.
   Name: `insta-reel-analyser` · SDK: **Docker** (blank template) · Hardware: **CPU basic (free)** · Visibility: **Public**
   (the app password protects it; a private Space can't be called from the website).
2. Create a write token: avatar → **Settings → Access Tokens → Create new token** → type **Write** → copy it.
3. Back on GitHub, in your repository: **Settings → Secrets and variables → Actions**
   - **Secrets** tab → New secret `HF_TOKEN` = the token.
   - **Variables** tab → New variable `HF_SPACE` = `your-hf-username/insta-reel-analyser`.
4. GitHub → **Actions** tab → **Sync backend to Hugging Face Space** → **Run workflow**.
   From now on every change to `/backend` is pushed to the Space automatically. The first build on Hugging Face takes ~10 minutes.
5. In the Space: **Settings → Variables and secrets → New secret** for each:

| Secret | Value |
|---|---|
| `APP_PASSWORD` | A strong password you'll type to log in |
| `ANTHROPIC_API_KEY` | Your key from the Claude Console (API keys page), starts with `sk-ant-` |
| `CLAUDE_MODEL` | `claude-sonnet-5-5` (or `claude-opus-5-5` for higher quality at ~2× price) |
| `INSTAGRAM_COOKIES` | See step 3 |
| `ALLOWED_ORIGIN` | Your Netlify URL from step 4 (set it after step 4), e.g. `https://insta-reel-analyser.netlify.app` |

Optional variables: `WHISPER_MODEL` = `small` (default, faster) or `medium` (better Hinglish, slower);
`PRICE_INPUT_PER_MTOK` / `PRICE_OUTPUT_PER_MTOK` (defaults 2 / 10, used only for the cost shown).

### 3. Instagram cookies (needed for reliable downloads, full comments and the Believability profile check)
1. Use a **spare** Instagram account – not your personal or brand account. Logging in with cookies from a script is
   against Instagram's terms and the account could be restricted.
2. In Chrome, install a "Get cookies.txt LOCALLY" type extension, log in to instagram.com with the spare account,
   and export the cookies for instagram.com in **Netscape / cookies.txt** format.
3. Open the file, copy everything, paste it as the `INSTAGRAM_COOKIES` secret. Restart the Space (Settings → Restart).
4. Cookies expire every few weeks. The app will say "Instagram cookies expired" – repeat these steps.

### 4. Deploy the website on Netlify
1. On app.netlify.com: **Add new site → Import an existing project → GitHub** → pick the repository.
   Netlify reads `netlify.toml` (base `frontend`, build `npm run build`, publish `dist`) – leave the defaults.
2. **Site configuration → Environment variables → Add** `VITE_API_URL` = your Space's URL,
   e.g. `https://your-hf-username-insta-reel-analyser.hf.space` (shown under the Space's ⋮ menu → "Embed this Space").
3. **Deploys → Trigger deploy**. Copy the site URL and put it in the Space secret `ALLOWED_ORIGIN` (step 2.5), then restart the Space.

### 5. Test with 2 links
Open your Netlify URL → log in → **Settings** tab: every health row should be ✔ (API key, cookies, ffmpeg) →
**Links**: paste 2 reel links → **Run & Results** → **Run**. Expect 2–6 minutes per reel on the free Space.

---

## Daily use
1. Open the website and log in.
2. **Links**: paste links (one per line) or upload an Excel with a "Reel Link" column → **Add**.
3. **Parameters**: tick what you want (your choice is remembered).
4. **Run & Results** → **Run**. Watch progress; the run keeps going on the backend if you close the tab.
5. **Download Excel**. Use **Clear done** / **Clear results** when finished.

If Instagram blocks downloads the run pauses with "Instagram is limiting downloads" – wait ~10 minutes, click **Resume**.
**Retry failed** re-runs reels that failed (private/deleted reels will fail again).

## Parameters (defaults, editable in the app)
| Parameter | Output | Decided by |
|---|---|---|
| Product | Known product name / Not identifiable | Claude |
| Messaging theme | ≤ 12 words | Claude |
| Length | <30 / 30-45 / 45-60 / >60 | code (duration) |
| Angle of the reel | Single cut / Multi cut | code (scene detection) |
| Hook type in the first 3 seconds | 7 fixed options | Claude |
| Product first appears at | <10 / 10-20 / 20-30 / >30 | Claude finds the second, code buckets it |
| Visual Proof shown | Yes / No | Claude |
| ADV mentioned | every advantage, each with its own evidence row | Claude |
| CTA | Yes / No | Claude |
| Broad Theme | Acne / Under-eye / Pigmentation / Sun protection / Anti-ageing / General skincare / Other | Claude |
| Product Application | Yes / No (actually washing face / applying on skin) | Claude |
| Believability | Many collabs (≥5) / Some collabs (2–4) / Only this (0–1) in the last 30 posts | code (profile check) |
| Authenticity | Yes / No (creator visibly has acne) | Claude |
| Comments | Genuine / Mixed / Mostly paid-spam (needs ≥ 8 comments) | Claude |

No evidence means the cell stays blank and the reason is written in the Evidence tab – the app never guesses.
Hinglish, heavy noise or several speakers set Confidence to Low.

## Privacy
- Every video, audio file and frame is deleted right after its reel (the UI confirms "Temp folder empty").
- API key, password and cookies live only in Hugging Face secrets; they are never sent to the browser or logged.
- Results are stored in your browser (localStorage) so they survive a Space restart. Clearing browser data deletes them –
  download the Excel to keep a copy.

## Limits to know
- **Speed:** the free Space is a small CPU; expect 2–6 minutes per reel. The free Space sleeps after a period without
  use – the first request then takes about a minute ("Backend is waking up").
- **Instagram limits:** even with cookies, Instagram throttles rapid downloads. Prefer batches of ~10 and wait if paused.
- **Claude limits:** at most 100 images per request, so reels longer than ~90 s are sampled to 90 frames + the hook frames.
- **Believability** relies on Instagram's paid-partnership label, #ad/#collab/#sponsored tags and the brand-word list in
  Settings; brands not on the list are only counted when the post is labelled as paid and mentions skincare/beauty words.

## Local development
```bash
# backend (needs Docker)
cp backend/.env.example backend/.env      # fill in values
docker compose up --build                 # → http://localhost:7860/api/health

# frontend
cd frontend
cp .env.example .env.local                # VITE_API_URL=http://localhost:7860
npm install
npm run dev                               # → http://localhost:5173
```

## Tests
```bash
cd backend
pip install -r requirements.txt
pytest -q                                                     # unit tests
BASE_URL=http://localhost:7860 APP_PASSWORD=... \
  python scripts/e2e_test.py <reel link> <reel link>          # end-to-end on 2 real reels
```
`MOCK_CLAUDE=1` (backend env) skips the Claude call for testing without a key; the UI then shows a red MOCK banner.
Never set it on the live Space.

## Project layout
```
backend/   FastAPI app (app/), Dockerfile, tests/, scripts/e2e_test.py, README.md (Space settings)
frontend/  React app (src/pages: Login, Links, Parameters, Run, Settings)
netlify.toml, docker-compose.yml, .github/workflows/sync-backend-to-hf.yml
```
