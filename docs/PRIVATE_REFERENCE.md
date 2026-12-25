# Private local reference and formatted answers

The user-selected file is **The Gale Encyclopedia of Medicine, Second Edition, Volume 1 (A–B), Gale Group, 2002**. Its title/copyright pages were inspected. This is older background material; it does not replace current medical guidance and does not cover the entire alphabet. Do not assume it contains a full diabetes entry or every health topic.

The local importer prepared **2,837 passages across 282 detected entry titles from a 637-page PDF**. It detects entry headings and sections using embedded font/size information, repairs ordinary end-of-line hyphenation, skips front matter and bibliography sections, and records PDF page numbers. Extracted text still contains some legacy encoding characters. Check the source page if a term is unclear; no guessed unit/value should be used clinically.

## What is local and what is public

- `backend/private-data/gale-v1.pdf`: the private local PDF copy.
- `backend/private-data/gale-v1.json`: its private searchable text index.
- Both are ignored by Git. They are not part of the MedlinePlus snapshot, CI fixtures or generated public evaluations.
- Private mode requires both `ENABLE_PRIVATE_REFERENCE=true` and `DEPLOYMENT_MODE=private-local`. It is disabled on Render even if those settings are accidentally supplied there. The Render blueprint explicitly sets public mode and disables it.
- Public deployments keep working with MedlinePlus. No public redistribution permission for this particular book copy has been established. Publisher terms and any licence for your copy need review before publication; see [Gale's terms](https://www.cengagegroup.com/legal/terms-gale/).

There is no admin medical-document upload screen. This is a one-time CLI integration for the specifically requested file and inspected edition/layout.

## Local setup / rebuild

From the project root in PowerShell:

```powershell
.\.venv\Scripts\python -m pip install -r backend\requirements-private.txt
Set-Location backend
..\.venv\Scripts\python -m scripts.index_reference "C:\Users\ASUS\Downloads\Gale Encyclopedia of Medicine Vol. 1 (A-B).pdf"
```

Set these in **backend/.env**, keeping your existing API key:

```dotenv
ENABLE_PRIVATE_REFERENCE=true
DEPLOYMENT_MODE=private-local
PRIVATE_REFERENCE_INDEX=private-data/gale-v1.json
```

Restart the backend from `backend/`:

```powershell
..\.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

Check `/health` → `private_reference.enabled` to confirm the private index is connected. The toolbar badge was removed at the user’s request. Do not bind or deploy this private mode as a public service. To disable it, set `ENABLE_PRIVATE_REFERENCE=false` and restart; the public knowledge snapshot is unaffected.

## Consent and use

The index is searchable locally without sending the book to an AI provider. The updated UI shows an inline disclosure before the first AI submission; submitting with AI authorizes processing. Its wording covers questions, recent history, selected photos, reviewed report values and relevant MedlinePlus/private-book excerpts. After submission it sends both `consent` and `book_consent` on chat/report/photo requests automatically. These flags are still enforced independently by the backend for other clients. Privacy & AI settings → Forget AI permission clears the preference and shows the inline disclosure again. While book permission is off, assistant-history forwarding is omitted in private mode to avoid forwarding earlier book-based answers.

Only short, query-relevant passages are eligible for a consented request; the full PDF is not uploaded. The live external-book test was blocked by automatic approval review because external transfer had not been specifically approved. No successful live book+Groq generation is claimed. Local retrieval, source citations and consent behavior were tested; provider routing uses synthetic reference fixtures in automated tests.

Detailed AI mode is now the default. Ask a covered topic, such as “What is asthma?”, to inspect cited local reference passages. Local retrieval selected the Definition section on PDF pages 393 and 394 for that query. A generic “anemia” query is not allowed to substitute an unrequested rare subtype such as aplastic anemia. A source chip identifies a retrieved/cited source, with the book's year, entry and PDF page, and opens that exact page through a private-only endpoint.

## Rendering and validation

Answers now render Markdown headings, ordinary paragraphs, bold text, bullet lists and numbered steps as semantic React elements. Raw HTML is never injected. The renderer also recognizes older plain section labels followed by lists. Listen reads the displayed element's text, so Markdown syntax is not spoken.

Formatting/source-dialog fixtures were checked at desktop (1440px), tablet (820px) and mobile (390px) widths. The screenshot fixture is synthetic, not a successful medical or book analysis. Existing health/report/PWA behavior remains covered by the regression suite. The PDF and private index are not used as public test fixtures.
