# PROGRESS.md — ReadyForHiring

> Keep this file in the repo root. Update it at the end of every work session.
> At the start of a new chat, paste the "Current status" section and the phase you are working on.

---

## Current status

- **Date last updated:** 2026-12-10
- **Current phase:** Optimization — reduce unnecessary Groq API calls
- **Deployment:** Previously committed version live on Vercel and Render; current caching changes are local only.
- **Last thing finished:** Career Discovery caching and Career Roadmap caching implemented and tested locally. Roadmap cache migration applied successfully to Neon.
- **Latest verification:** 93 backend tests passed; Ruff lint and formatting checks passed for changed files.
- **Next step:** Final Git review, then commit and deploy after approval.
- **Blocked by:** Commit and deployment approval pending.


---

## Phase checklist

Tick a box only when the step **works** and is **committed**.

### Phase 0 — Setup
- [ ] Install VS Code, Git, Node 20+, and `uv`
- [ ] Create GitHub repo `readyforhiring`
- [ ] Create folders `backend` and `frontend`
- [ ] Pin Python 3.12 with `uv` and create `backend/pyproject.toml`
- [ ] Add `.gitignore` (includes `.env`, `.venv`, `node_modules`)
- [ ] First commit pushed to GitHub

### Phase 1 — Backend skeleton + early deploy
- [ ] FastAPI app with `GET /health`
- [ ] Run locally and open `/docs`
- [ ] Add `ruff` and run `uv run ruff check --fix`
- [ ] Deploy backend to Render (free)
- [ ] `/health` works on the Render link

### Phase 2 — Groq connection
- [ ] Get free Groq API key and save it in `backend/.env`
- [ ] `config.py` reads environment variables
- [ ] `groq_client.py` makes one test chat call
- [ ] Retry on rate-limit error

### Phase 3 — Database
- [ ] Create Neon project and copy `DATABASE_URL`
- [ ] `db.py` and `models.py` created
- [ ] Tables created on startup
- [ ] One test row saved and read back

### Phase 4 — Career Discovery
- [ ] `careers.json` with starter careers and skills
- [ ] Career prompt returns valid JSON
- [ ] `POST /api/career/discover` works in `/docs`
- [ ] Result saved to database

### Phase 5 — Frontend skeleton + deploy
- [ ] React + Vite + Tailwind project created
- [ ] Home page and Career Discovery page
- [ ] `lib/api.js` calls the backend
- [ ] CORS works between frontend and backend
- [ ] Deploy frontend to Vercel

### Phase 6 — Text interview + feedback (STAR FEATURE)
- [ ] Interviewer prompt
- [ ] `POST /api/interview/start`
- [ ] `POST /api/interview/{id}/answer` (follow-up questions)
- [ ] Evaluator prompt returns valid JSON scores
- [ ] `POST /api/interview/{id}/finish`
- [ ] Interview page in the frontend (text only)

### Phase 7 — Voice + avatar
- [ ] Mic recording in the browser
- [ ] `POST /api/speech/transcribe` with Groq Whisper
- [ ] Browser speaks questions with `speechSynthesis`
- [ ] Filler word count and words per minute
- [ ] Simple 2D animated avatar

### Phase 8 — Dashboard
- [ ] `GET /api/dashboard/{user_id}`
- [ ] Score history chart
- [ ] Latest feedback card

### Phase 9 — Resume + skill gap
- [ ] PDF text extraction with `pypdf`
- [ ] Resume analysis prompt
- [ ] Skill gap list and simple learning plan
- [ ] Resume page in the frontend

### Phase 10 — Chatbot + Money Planner
- [ ] `POST /api/chat`
- [ ] Salary ranges in `careers.json` (mark as sample estimates)
- [ ] `POST /api/finance/plan` (savings math in plain code)
- [ ] Money page in the frontend

### Phase 11 — Polish and demo
- [ ] Apply and commit the dual-theme visual redesign (dark: Jet Black / Royal Amethyst / Electric Cyan; light: Pearl White / Soft Lavender / Royal Amethyst). Dashboard and Career Discovery screenshots reviewed; frontend production build passes.
- [ ] Friendly error messages and "waking up the server" message
- [ ] README with setup steps and screenshots
- [ ] Wake Render and Neon before the demo
- [ ] Demo script and 2-minute demo video
- [ ] Final check of all free-tier limits

---

## Decisions log

| Date | Decision | Why |
|---|---|---|
| (start) | FastAPI + React (Vite) | Simple for beginners, clear to explain |
| (start) | Groq for LLM and Whisper | Free tier, fast |
| (start) | Neon Postgres, not SQLite | Render free disk is wiped on restart |
| (start) | No login in version 1 | Keep scope small; random user id in browser |
| (start) | Browser `speechSynthesis` for voice out | Free, no server work |
| (start) | 2D avatar first, 3D only if time | Lower risk |
| 2026-12-09 | Separate dark and light UI palettes | Dark: Jet Black / Royal Amethyst / Electric Cyan; light: Pearl White / Soft Lavender / Royal Amethyst. Keep the login page unchanged. |

---

## Bugs and fixes

| Date | Problem | Fix | Lesson |
|---|---|---|---|
| 2026-12-09 | `npm run dev` initially failed because it was run from the repository root, where there was no `package.json`. | Changed to `frontend` and started Vite there. | Run frontend commands from the frontend directory. |
| 2026-12-09 | FastAPI did not start with `uvicorn main:app --reload` because `main.py` is inside `backend/app`. | Used `uvicorn app.main:app --reload` from the backend directory. | The Uvicorn import path must match the package structure. |
| 2026-12-09 | Browser initially showed the light theme; the saved `rfh-theme` preference overrode the dark default. | Set `localStorage` key `rfh-theme` to `dark` for testing. | The stored theme preference takes precedence over the default. |

---

## Session log


### Session — 2026-12-09
- Goal: Apply and test the ReadyForHiring dark and light visual themes.
- Done: Updated `frontend/src/App.css`; verified dashboard and Career Discovery screenshots in dark and light themes; `npm run build` passed (995 ms).
- Not done: Remaining pages have not been individually screenshot-verified in both themes; Git commit not yet confirmed.
- Next: Smoke-test remaining pages in both themes, run `uv run ruff check --fix` from `backend` before committing, then commit the frontend styling and progress update.

### Session — 2026-12-10
- Goal: Optimise interview question generation and verify the application.
- Done: New interview rounds now use a fixed five questions. Existing saved interviews with 3–8 questions remain supported.
- Tests: 26 interview service tests passed; 84 backend tests passed; frontend production build passed.
- Not done: Changes are not yet committed or deployed. Existing deployment remains live with the previously committed code.
- Next: Review the final code diff, run lint checks, then commit only the intended files after verification.

### Career caching optimization — 2026-12-10
- Goal: Reduce unnecessary Groq API calls by caching repeated career requests.
- Done:
  - Added per-user Career Discovery caching.
  - Added a dedicated Career Roadmap cache table.
  - Applied the roadmap cache migration to Neon.
  - Added five roadmap cache tests.
  - Verified 93 backend tests pass.
  - Ruff lint and formatting checks pass for both changed files.
- Not done:
  - Changes not committed or pushed.
  - Application changes not deployed.
- Next: Review Git diff and obtain approval before deployment.