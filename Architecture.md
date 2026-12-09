ReadyForHiring — Architecture
Document status: Updated 11 November 2026 to reflect the product that has been implemented and locally tested. This document is both the technical reference and the deployment guide. Where a behavior has not yet been verified, it is labelled as unverified rather than assumed complete.

Cost rule: Use only the approved free tiers: Groq, Render, Vercel, and Neon Postgres. Free open-source libraries are allowed. Recheck provider limits before the final demo because free-tier policies can change.

1. Product overview
ReadyForHiring is an AI-powered career platform for students. It currently brings together:
1. Account registration, login, and editable student profile
2. Career Discovery with stream-aware career recommendations
3. AI Interviewer with interview questions, scoring, and feedback
4. Resume Analysis with skills, gaps, ATS feedback, and suggested actions
5. AI Career Assistant with follow-up chat and saved conversation history
6. Learning Academy with AI-generated courses, lessons, assessments, and completion certificates
7. Career Roadmaps with topic-level progress tracking
8. Dashboard with interview statistics, score history, and latest feedback
Star feature: the AI Interviewer. Protect and test this flow first:

Career Discovery → AI Interview → Feedback → Dashboard

The Money Planner and job matching were in the original idea, but their current implementation has not been verified in this QA cycle. Do not describe them as finished until they are present and tested.
2. Current implementation status
The following were exercised locally in Chrome during the 10–11 November 2026 QA session:
Area	Observed behavior	Verification level
Authentication	Registration, login, logout, and re-login used with separate accounts	Local manual test
Profile	Personal and education details displayed; saved changes persisted	Local manual test
Career Discovery	Five distinct recommendations generated for an IT/Python profile	Local manual test
AI Interviewer	Six-question text interview completed; latest report showed 78/100 and feedback	Local manual test
Dashboard	Completed interview and score appeared in recent activity	Local manual test
Resume Analysis	PDF analyzed; score, strengths, gaps, ATS feedback, and actions displayed	Local manual test
AI Career Assistant	Initial and follow-up answers generated; chat remained after refresh	Local manual test
Learning Academy	Course enrollment and lesson progress remained after logout/login	Local manual test
Certificate	Saved completion data used for certificate preview / print-to-PDF flow	Previously tested locally
Career Roadmap	Completed topics remained after close/reopen and full browser refresh	Local manual test
Responsive UI	Main pages reviewed at desktop width and Chrome iPhone 14 Pro emulation	Emulation only; physical devices not tested


These are manual local checks, not automated tests. They do not establish production readiness or prove security. The current production deployment has not been confirmed.

Git status qualification: this document records implementation and local verification evidence, not commit status. The repository's Git history was not inspected for this update, so no feature should be described as committed based on this document alone. Use PROGRESS.md for the commit-gated phase checklist.
3. Technology stack
Layer	Technology	Responsibility
Backend runtime	Python 3.12 managed with uv	Backend dependencies and execution
Backend framework	FastAPI	HTTP API, validation, OpenAPI docs
Validation	Pydantic	Validate request and AI response structures
ORM / database	SQLAlchemy 2.x + Neon Postgres	Persist users, interviews, courses, enrollments, and progress
Database migrations	Alembic	Apply schema changes safely
AI provider	Groq API	Career recommendations, interview generation/evaluation, resume analysis, chatbot, and course generation
Frontend	React + Vite	User interface and client-side state
Styling	Tailwind CSS and project CSS	Responsive dark workspace UI
PDF extraction	pypdf (per original stack)	Read text from supported PDF resumes
Backend hosting target	Render free web service	Host FastAPI API
Frontend hosting target	Vercel free tier	Host React/Vite app
Database hosting	Neon Postgres free tier	Persistent relational data
Lint / tests	Ruff / pytest	Static checks and automated tests


No paid external service should be added without an explicit project decision.
4. High-level architecture
BROWSER
React + Vite
  ├── Authentication and profile pages
  ├── Career Discovery
  ├── AI Interviewer and report
  ├── Resume Analysis
  ├── AI Career Assistant
  ├── Learning Academy and certificates
  ├── Career Roadmap
  └── Dashboard
          │
          │ HTTPS + JSON / PDF upload
          ▼
FASTAPI BACKEND
  routers/  →  services/  →  prompts/
      │             │
      │             ├── Groq API (LLM / supported speech services)
      │             └── SQLAlchemy database operations
      ▼
NEON POSTGRES
  users, interviews, reports, chat, courses,
  enrollments, quiz state, roadmap progress, etc.
The browser must never call Groq directly. All Groq requests go through the backend so the API key remains private.
Backend responsibilities
- Authenticate users and authorize access to their own records.
- Validate request bodies and uploaded files.
- Call Groq using model names configured through environment variables.
- Validate structured AI responses with Pydantic before saving or returning them.
- Store durable user data in Neon Postgres.
- Calculate deterministic values such as quiz scores and completion status in backend code, not by trusting the LLM.
Frontend responsibilities
- Render pages and forms.
- Send requests to the FastAPI backend through one API helper module.
- Attach the authenticated user's bearer token where required.
- Display loading, success, and error states.
- Never contain the Groq API key or database connection string.
5. Repository structure
The structure below is the intended organization. Confirm actual filenames against the repository before moving or renaming files.
readyforhiring/
├── Architecture.md
├── PROGRESS.md
├── README.md
├── .gitignore
├── backend/
│   ├── pyproject.toml
│   ├── .env                  # NEVER commit
│   ├── .env.example          # placeholders only
│   ├── alembic.ini
│   ├── alembic/
│   │   └── versions/
│   └── app/
│       ├── main.py
│       ├── config.py
│       ├── db.py
│       ├── models.py
│       ├── schemas.py
│       ├── routers/
│       │   ├── auth.py
│       │   ├── career.py
│       │   ├── interview.py
│       │   ├── resume.py
│       │   ├── chat.py
│       │   ├── dashboard.py
│       │   └── courses.py
│       ├── services/
│       │   ├── groq_client.py
│       │   ├── career_service.py
│       │   ├── course_service.py
│       │   ├── resume_parser.py
│       │   └── speech_metrics.py
│       ├── prompts/
│       │   ├── career.py
│       │   ├── interviewer.py
│       │   ├── evaluator.py
│       │   ├── resume.py
│       │   └── course.py
│       └── data/
│           └── careers.json
└── frontend/
    ├── package.json
    ├── .env.local            # NEVER commit
    └── src/
        ├── App.jsx
        ├── components/
        │   └── CareerRoadmap.jsx
        └── lib/
            └── api.js
The actual repository may contain additional routers, components, and service files. This list is a map of the major responsibilities, not a claim that every path above has been re-inspected today.

Code organization rule: keep routers thin. Put business logic in services/, prompts in prompts/, request/response validation in schemas.py, and database tables in models.py.
6. Authentication and user-data isolation
The original plan said version 1 would have no login. That assumption is now obsolete: the implemented app has registration/login and authenticated user-specific pages.

Current observed client behavior:
- The frontend stores and sends a bearer access token for authenticated API calls.
- The backend exposes authenticated profile and dashboard behavior.
- Course enrollments and roadmap progress are associated with a user account.
Required security rules before deployment:
1. Every user-owned read/write endpoint must derive the user identity from the validated access token, not trust a user_id supplied in the request body or URL.
2. A user must never be able to read or modify another user's interviews, resume reports, chat history, courses, enrollments, certificates, or roadmap progress.
3. Passwords must be stored using a modern password-hashing function; never store plaintext passwords.
4. Access tokens must have an expiry and be signed with a strong secret stored only in backend environment variables.
5. Production must use HTTPS.
6. Test two accounts against every important user-owned resource before calling account isolation complete.
The manual tests showed separate-account course data behavior, but they are not a full authorization audit. Token expiry, password hashing, and cross-account access attempts still need explicit verification.
7. Main product flows
7.1 Career Discovery
1. User enters interests and skills.
2. Backend loads the career catalogue.
3. Backend uses profile stream and related-stream tags to select a compact subset of careers.
4. Groq receives a bounded prompt and returns structured recommendations.
5. Pydantic validates the response and each career ID is checked against the supplied catalogue.
6. Results are returned and saved to the authenticated user's account.
Important implementation constraints:
- Do not send the entire large catalogue to Groq if it risks token limits.
- Keep career prompt data compact and stream-aware.
- Request five distinct recommendations when at least five suitable catalogue options exist.
- Validate all career IDs against the selected catalogue subset.
- Handle malformed JSON and HTTP 429 rate-limit responses without exposing provider secrets.
- Match scores are AI estimates, not statistically calibrated probabilities.
7.2 AI Interviewer
1. User chooses a role and starts an interview.
2. Backend creates the interview record and returns the first question.
3. User answers by typing or, where supported, voice.
4. Backend saves each answer and returns the next question.
5. The interview runs for approximately six questions.
6. Backend generates a final evaluation and saves the score/report.
7. Dashboard displays completed interview history and latest feedback.
Typed-answer flow was tested end-to-end. Voice recording/transcription and speaking metrics must be tested separately; the tested report explicitly indicated that no voice answers were recorded.
7.3 Resume Analysis
1. User enters a target role and uploads a PDF.
2. Backend validates file type and size and extracts text.
3. Groq analyzes the extracted resume text.
4. Pydantic validates the response.
5. Frontend displays score, summary, strengths, improvements, skills found, missing skills, ATS feedback, and recommended actions.
The UI currently indicates PDF-only support, a 5 MB maximum, and that scanned image-only PDFs are unsupported. Confirm that the backend enforces the same constraints; frontend validation alone is not sufficient.

The displayed score is an AI assessment, not a guaranteed ATS score or hiring prediction.
7.4 AI Career Assistant
1. User sends a career-related message.
2. Backend builds the prompt with relevant conversation context.
3. Groq generates the response.
4. User and assistant messages are saved under the authenticated account.
5. Frontend reloads saved chat history when the page is reopened.
Manual checks confirmed a follow-up answer and persistence after refresh. Cross-account history isolation and long-conversation limits still need testing.
7.5 Learning Academy
1. User enters a topic and requests a course.
2. Backend asks Groq for a structured course with modules and lessons.
3. Course/enrollment records are saved for the authenticated user.
4. Lesson completion updates the user's progress.
5. Final quiz becomes available after required lessons are complete.
6. Backend calculates score and pass/fail state; the client must not decide the official result.
7. A completion certificate is rendered using saved course/enrollment/quiz data and can be printed to PDF.
A generated Python course with 2 of 8 lessons completed remained in My Enrollments after logout/login. Quiz and certificate flows were previously tested locally. The certificate is a ReadyForHiring completion certificate, not an accredited qualification.
7.6 Career Roadmap
1. User opens a roadmap for a recommended career.
2. Frontend displays stages and topics.
3. Completed topic IDs are loaded from the authenticated backend.
4. Changes are saved to the user's roadmap-progress record.
5. Progress remains after closing/reopening the roadmap and refreshing the browser.
A two-topic completion state was manually verified after a full browser refresh. Verify account isolation before deployment.
7.7 Dashboard
The dashboard currently displays interview sessions, completed interviews, average score, interview score history, and latest feedback. An earlier completed Backend Developer interview with 80/100 was visible after completion and after re-login. A later six-question text interview generated a 78/100 report; dashboard refresh for that latest report has not yet been re-tested.
8. API surface
The FastAPI /docs page is the source of truth for the currently registered routes. The following paths are known from implementation and local test logs; confirm exact request/response schemas in OpenAPI before writing integrations.
Method	Path	Purpose
GET	/health	Health check; production availability still unverified
POST	/api/auth/register	Create an account
POST	/api/auth/login	Authenticate and issue bearer token
GET	/api/auth/me	Read current user's profile
PUT	/api/auth/me	Update current user's profile
POST	/api/career/discover	Generate career recommendations
GET	/api/career/roadmap/{career_id}/progress	Read current user's roadmap progress
PUT	/api/career/roadmap/{career_id}/progress	Save current user's roadmap progress
POST	/api/interview/start	Start an interview
POST	/api/interview/{id}/answer	Submit an answer and get the next question
POST	/api/interview/{id}/finish	Generate and save interview feedback
POST	/api/resume/analyze	Analyze a PDF resume
POST	/api/chat	Send a career-assistant message
GET	/api/dashboard/me	Read current user's dashboard data
POST	/api/courses/generate	Generate a course
GET	/api/courses/	List current user's courses/enrollments
GET	/api/courses/{course_id}	Read a course
POST	/api/courses/{course_id}/lessons/{lesson_number}/complete	Mark a lesson complete
POST	/api/courses/{course_id}/quiz	Retrieve final quiz when eligible
POST	/api/courses/{course_id}/quiz/submit	Submit quiz and calculate result


Voice/transcription endpoints may also exist. Confirm them in /docs; do not assume the original planned path is still exact.
9. Database and migrations
Neon Postgres is the persistent database. SQLAlchemy models define application entities and Alembic manages schema changes.

Known implemented data areas include:
- User accounts and education profiles
- Career discovery results
- Interview records and feedback
- Chat messages
- Course records and user enrollments
- Lesson completion and quiz-attempt/result data
- Career roadmap progress
Known migration revisions applied during development include:
- b21227e1ecce — Learning Academy tables
- 1af07d2961f4 — quiz attempt tracking
- 5c82e5f74188 — career roadmap progress
These revision IDs are historical context from development. Before deployment, inspect alembic current, alembic heads, and the migration chain in the actual repository. Never run an autogenerated migration without reviewing it. In particular, remove unrelated destructive operations from generated migrations before applying them.

Do not store durable user data in local files or SQLite on Render. Render's free filesystem is temporary.
10. AI prompts, structured output, and rate limits
Rules:
- Keep prompts in backend/app/prompts/.
- Keep model names in environment variables.
- Keep the Groq key only in backend environment variables.
- Validate AI-generated JSON with Pydantic before use.
- Reject career IDs not present in the catalogue subset supplied to the model.
- Limit prompt size and output tokens.
- Retry rate-limit failures only in a bounded way; do not create repeated retry loops.
- Show a friendly error when the provider is unavailable.
Career Discovery has already encountered:
- HTTP 400 due to malformed JSON generation
- HTTP 429 due to Groq tokens-per-minute limits
- Prompt-size errors from sending too much catalogue data
The implemented mitigation is compact, stream-aware career pre-filtering and clearer instructions to return five recommendations when five suitable options exist. Continue to monitor Groq's current model capabilities and rate limits. Do not assume a particular model supports a response format without checking the current provider documentation.
11. Environment variables and secret handling
Backend .env.example
Use placeholders only. Actual variable names must match config.py in the repository. Expected categories include:
GROQ_API_KEY=
GROQ_MODEL_CHAT=
GROQ_MODEL_FAST=
GROQ_MODEL_STT=
DATABASE_URL=
FRONTEND_URL=http://localhost:5173
# Add the actual auth/JWT signing secret variable used by config.py.
Frontend .env.local
VITE_API_URL=http://localhost:8000
Security rules:
1. Never place GROQ_API_KEY, DATABASE_URL, or auth signing secrets in frontend variables.
2. Never commit .env, .env.local, or production secrets.
3. Keep safe example files with empty placeholders only.
4. Check Git history as well as the current working tree for accidental secret commits.
5. Rotate any key that has ever been exposed.
6. Do not print tokens, passwords, API keys, or full database URLs in logs or screenshots.
12. Deployment plan (approved free tiers)
Component	Target	Required configuration
Frontend	Vercel free tier	Root directory frontend; set VITE_API_URL to the deployed backend URL
Backend	Render free web service	Root directory backend; set Groq, Neon, auth, and frontend-origin environment variables
Database	Neon Postgres free tier	Production DATABASE_URL; run reviewed Alembic migrations


Deployment sequence:
1. Inspect Git status and confirm all required work is committed.
2. Verify .gitignore and scan for secrets.
3. Run backend lint and tests.
4. Run frontend production build.
5. Confirm Alembic migration head and apply migrations to the production database.
6. Deploy backend to Render and verify /health and /docs.
7. Configure production CORS for the Vercel domain.
8. Deploy frontend to Vercel with the production VITE_API_URL.
9. Test registration, login, Career Discovery, interview, resume, chat, course, roadmap, and dashboard on the live site.
10. Test on a physical phone and Windows 11 browser.
Render free services may sleep when idle. The first request can be slow. Wake the backend before a demo and show an appropriate loading message in the frontend. Recheck current free-tier restrictions before launch.
13. Testing strategy
Local checks already performed
Manual Chrome checks for the feature flows in Section 2. These do not replace automated tests.
Required before production
- Backend: uv run pytest
- Backend lint: uv run ruff check
- Backend import / compile check for changed modules
- Frontend: npm run build
- Database: migration current/head check
- Auth: invalid token, expired token, and cross-account access tests
- Upload: wrong file type, oversized file, malformed PDF, scanned PDF
- AI: malformed JSON, empty response, timeout, 429, and provider outage
- Persistence: logout/login and account isolation for every user-owned record
- Responsive UI: physical phone and desktop/Windows browser
14. Known limitations and open questions
- Production deployment is not confirmed.
- Automated test coverage has not been reviewed in this QA cycle.
- Security details such as password hashing, token expiry, secret rotation, and cross-account authorization still require code-level verification.
- Voice recording and transcription need a separate end-to-end test; the completed interview tested here used typed answers.
- Mobile review used Chrome device emulation, not a physical iPhone.
- Windows 11 behavior has not been verified.
- The Money Planner and job-matching scope from the original concept is not confirmed in the current application; decide whether to remove these from the final pitch or implement them only if time allows.
- AI match scores and resume scores are model-generated estimates and must not be presented as guaranteed outcomes.
- The certificate is a platform completion certificate, not an accredited qualification.
15. Design principles to preserve
1. Working core flows are more important than adding optional features.
2. Keep all AI provider secrets on the backend.
3. Keep routers thin and business logic in services.
4. Validate all external and AI-generated data.
5. Calculate official quiz scores and pass/fail status in backend code.
6. Scope every user-owned database query to the authenticated user.
7. Keep prompts small to respect free-tier limits.
8. Keep the text interview fallback available even if voice features fail.
9. Test every schema migration before applying it to production.
10. Update PROGRESS.md after each milestone and only mark committed work complete after confirming Git status.

## 14. Updated Product Requirements — December 2026

### 14.1 AI Interviewer
- Use a realistic, friendly human-like interviewer avatar.
- Display the head and upper body with natural framing. Avoid excessive face cropping.
- The interviewer should speak questions and appear to respond naturally.
- Keep the existing free technology requirement.
- Video and text interviews must share the same interview logic.

### 14.2 Open Career and Course Exploration
- Support Science, Commerce, Arts/Humanities and other relevant academic streams.
- A user's selected stream is profile information, not a search restriction.
- Users can explore careers and courses outside their selected stream.

### 14.3 Beginner-Friendly Interviews
- Start with simple, understandable questions.
- Gradually increase question difficulty.
- Support beginner, intermediate and advanced practice.
- Use friendly, constructive language.
- Apply the same question difficulty rules to video and chat interviews.

### 14.4 Simplified Website Experience
- Simplify navigation and page layouts.
- Use clear labels and instructions.
- Reduce unnecessary steps and confusing options.
- Preserve existing working features.

### 14.5 Search-Based Learning Roadmaps
- Provide a search bar for any course or skill.
- Generate a structured learning roadmap for the selected topic.
- Display the roadmap as a tree-style progression.
- Start at zero knowledge and progress through beginner, intermediate, advanced and expert levels.
- Show the topics, skills and prerequisites at each level.
- Allow users to explore courses regardless of their selected academic stream.

### Implementation Rules
- Preserve the existing FastAPI, React, Groq and Neon architecture unless a justified change is required.
- Use free tools and services only.
- Implement one feature at a time.
- Test each feature before moving forward.
- Do not break existing authentication, interview history or dashboard functionality.
- Prioritize a reliable working application over visual effects.
