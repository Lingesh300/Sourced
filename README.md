# Sourced

[Sourced](https://sourced-iota.vercel.app) helps students tailor a résumé to a job description using certificates, internship documents and GitHub projects. It flags unsupported skills for review before PDF or Word export.

**Stack** · React, Tailwind CSS, FastAPI, Supabase and Tesseract OCR

## Example workflow

1. A job posting asks for Java, Spring Boot and React. Save a Java certificate and a React project in My Evidence.
2. Confirm your role and paste the posting into Job Match. The certificate supports Java, but Spring Boot still needs evidence.
3. Review the flagged skill in Resume Studio, edit the draft, approve it and export your résumé.

**Manual check** — Save the same sample certificate twice under one account. After reloading, expect one record. You can view or download the original from the library.

The setup notes use Applicant, the original name of the Supabase project.

## Run on Windows

From the extracted project folder, open two PowerShell terminals.

Backend (Python 3.11 or newer):

```powershell
cd backend
npm.cmd --prefix ocr ci
py -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m uvicorn app.main:app --reload
```

Frontend (Node.js 22 or newer):

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

Open http://localhost:5173. Check http://localhost:8000/health for a JSON response containing status "ok". Use `npm.cmd run build` in frontend to make the production bundle.

Sourced is configured for its Mumbai Supabase project using the project URL and publishable key. After sign-in the browser passes the user's access token to GET /api/v1/me. FastAPI validates the token with Supabase before returning the account ID. GET /health/db checks the live database through the migration in db/migrations, already applied to Applicant.

If email confirmation is enabled, open the confirmation email and return to the app to sign in. Use http://localhost:5173 as an allowed redirect URL in Supabase Authentication URL Configuration for local development. Configure the deployed origin before release.

The API accepts http://localhost:5173 as its frontend origin. Set FRONTEND_ORIGIN in the backend environment to change it. Set VITE_API_URL in frontend/.env.local to change the API address. To use a different Supabase project set SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY on the backend and VITE_SUPABASE_URL and VITE_SUPABASE_PUBLISHABLE_KEY in the frontend environment. Apply the database migration to that project.


## Private certificate library

The certificates bucket and the migration in db/migrations/002_private_certificates.sql are already applied to Applicant. Each file is stored under an account-specific path using a SHA-256 content digest. The database view reads metadata from the stored object under the signed-in user’s row-level policies. The API uses the user’s access token for storage and listing. The frontend obtains a private link valid for 60 seconds for each view or download. Anyone holding that link can use it until it expires.

This milestone accepts PDF, JPG and PNG files up to 10 MiB each. File signatures are checked before storage. New uploads start reading in the background. Open My Evidence for the result. Previously uploaded files have a Read certificate button. Select a category for unclear wording and confirm ready items on the current page. Confirmation persists across sign-ins.

Digital PDFs use their text layer. Images and scanned pages use local English Tesseract OCR. Windows can use the bundled Node package installed by the command above. The backend Dockerfile installs native Tesseract instead. Reading supports unlocked PDFs up to eight pages and images up to 30 megapixels. When automatic reading fails, open the original and select the category manually. Files and extracted text stay out of external model APIs in this milestone.

Review states are stored in Supabase through db/migrations/003_certificate_review.sql. Active work runs in the FastAPI process. An interrupted task can be retried from the library after five minutes.

## Project evidence

Open My Evidence, select Add project and drop a PDF or Word .docx file or paste a public GitHub repository URL. Sourced proposes a title, tools, dates and role. Review the source excerpt, edit the fields if needed, choose the emphasis and confirm. Your original extraction is retained separately from your edits. Proposals and confirmed records are both accessible in the library.

Document reading runs locally on the backend. The current limits are 10 MiB per file and 40 pages per PDF. The GitHub reader uses the anonymous public API for repository metadata, README, languages and supported root dependency manifests (package.json, pyproject.toml and requirements.txt). Personal roles and project dates from repository imports require user input and verification. Rate-limited reads can be retried. File downloads use a 60-second signed URL. Migration 004_projects.sql is already applied to Applicant.

## Job Match

The Job Match and Resume Studio migrations (005 and 006) have been applied to the Applicant Supabase project. Paste a posting, inspect the required and preferred skills, then keep or replace confirmed evidence. Saved jobs retain selections across reloads. Matching uses original evidence and distinguishes certificate support from project evidence. The default keyword extractor recognizes a bounded skill vocabulary. Analysis runs locally without a model-service API key.

## Sourced verification emails

In the Supabase dashboard for Applicant, open Authentication → Email Templates → Confirm signup. Use the subject “Verify your Sourced email” and paste supabase/templates/confirmation.html as the body. Keep email confirmation enabled. Under Authentication email settings, enable custom SMTP, set the sender name to Sourced, enter your provider-verified From address, and enter your provider’s SMTP hostname, port and credentials there. Follow your provider’s domain verification instructions. Keep SMTP credentials out of the frontend and source control.

Signup prompts for the emailed code; the existing confirmation link is also supported during rollout. Verify delivery using a mailbox you control after sender configuration.

## Resume Studio

In Job Match, keep records and choose Write draft resume. Add your name and contact information, check the original source behind each line and edit or remove individual claims. A new or changed claim outside the permitted source wording requires explicit verification. Save and approve the current version before downloading a selectable-text PDF. The app checks the current evidence again at approval and export. Editing invalidates approval. Saved drafts are private to each account.

The default generator uses confirmed source details. No model-written free text is promoted to evidence. Longer resumes paginate automatically.

For public signup, the suggested sender is Sourced at verify@auth.your-domain, using Resend SMTP after verifying a domain you own. This is an example address. The sender configuration and inbox delivery test require your domain and provider account.

Resume Studio can export approved drafts as PDF or editable Word documents. Use Add a formatted entry for summary, education, skill categories, experience, projects and certificates. Project dates come from confirmed details. Windows PDF export uses installed Times New Roman. On other hosts install licensed Times New Roman fonts for exact typography; PDF otherwise uses Times. Word requests Times New Roman throughout.
