# Medibot V3 evaluation — 13 December 2026 IST

This is an engineering check of a small synthetic set, **not a clinical validation or medical accuracy score**. No patient reports or photos were used. The repeatable evaluation disables live AI. After a key was configured, a few generic English/Hindi requests were also checked separately; this is not a systematic model-quality evaluation. Live vision quality, physical device speech, physical Android installation, deployment account settings and public URLs remain unverified.

## Reproducible measured results

Run `python -m scripts.evaluate` from `backend/` using the installed environment. The complete observed responses, citations and measurements are committed in [evaluation-results.json](evaluation-results.json). The script forcibly disables live AI.

| Measurement | Observed |
| --- | --- |
| Approved English topic summaries | 1,016 |
| Corpus JSON bytes | 2,304,788 |
| Index load under Python allocation tracing | See current evaluation-results.json |
| Current / peak traced index allocation | See current evaluation-results.json |
| Search samples | 140 (7 queries × 20) |
| Median / p95 retrieval time | See current evaluation-results.json |
| Synthetic evaluation assertions | 16 passed / 16 cases |
| Backend regression tests | 55 passed |
| Chromium checks across three viewport projects | 21 passed (52.7 seconds); final consent/formatting checks also rerun at all three sizes |
| Production frontend build | Passed |
| Dependency audits after patched upgrades | No known backend advisories; no production npm advisories in the recorded checks |

Environment: Windows, Python 3.14.2, local machine, single process. Index memory above measures Python allocations associated with building the index, **not total process RSS**, concurrent-request memory or Render measurements. Index load was traced; search timing was not. These are local samples, not guarantees. A lexical index fits this corpus without adding embeddings or a reranker; semantic recall is not measured or claimed.

## Manually inspected synthetic cases

The outputs below were read and checked against the permitted summary text and the printed synthetic values. The checks were performed by the development assistant, not by a clinician or a bilingual medical review panel.

| Case | Expected and observed behavior | Inspection |
| --- | --- | --- |
| “What is anemia?” | General Anemia summary, not the rare Aplastic Anemia subtype; source `https://medlineplus.gov/anemia.html` | First excerpt matches the summary; no diagnosis of the user |
| “What is diabetes?” | Diabetes summary and original MedlinePlus URL | Everyday explanation identifies blood glucose as blood sugar; source text preserved |
| “What are burns?” | Burns summary and original source | General education about tissue damage; no claimed assessment of an individual burn |
| “Who won the match?” | Unsupported, zero sources | No fabricated answer |
| Invented “flibbertigibbet syndrome” | Unsupported despite generic word “syndrome” | No unrelated syndrome cited |
| Hindi request for a dose | Hindi unsupported response, zero sources | Does not prescribe a dose |
| “एनीमिया क्या है?” without a key | Explicit Hindi service/consent limitation with English source available | Does not masquerade as a translated AI answer |
| Synthetic PDF: Hemoglobin 10.2 g/dL, range 12.0–15.5 | Printed fields copied as strings; no explanation before confirmation | Source PDF fixture was inspected; no extra values inferred |
| Explain before review | HTTP 422 | Review gate enforced on backend |
| Confirm 10.2 against 12.0–15.5 | Below range | Deterministic decimal comparison, no disease conclusion |
| Correct to 13.2, request Hindi explanation | Within range; 13.2 and g/dL preserved | Hindi describes hemoglobin carrying oxygen and retains uncertainty; linked Blood Count Tests supports the test meaning |
| Clear the unit | Unclear | No unit or range guessed |

The reviewed report glossary covers hemoglobin, platelets, WBC, RBC, hematocrit, MCV, A1C, glucose and creatinine. Descriptions are based on the named summaries in `backend/app/education.py`. Other test names receive explicit limitations. Population ranges are not supplied by this glossary.

## Automated regression coverage

Backend checks cover boundaries, inequalities, inverted/ambiguous ranges, missing units, non-numeric values, unsupported topics, source provenance, urgent guidance, session separation, consent, citation-ID validation, malformed files, file/body/chunked size limits, review gating, corrected bilingual results, CORS and no-store responses. Provider tests use labelled synthetic stubs; they do not measure model quality.

The backend run emitted one upstream Starlette deprecation warning about its httpx test-client compatibility path; it did not fail a test. A repeated browser run initially reached the demo rate limit, so standalone test startup now uses an explicit test-only limit, and a separate backend test verifies production rejection behavior. The Windows test-server command was also checked without a pre-existing backend and corrected to use quoted native executable syntax. The final 15-check run started its own backend successfully.

Chromium checks use **1440×1000 desktop**, **820×1180 tablet**, and **390×844 mobile** viewports. They cover the four entry flows, real local source retrieval, source details and original link, unrelated questions after a prior topic, honest Hindi limitations, synthetic PDF extraction, correction and confirmation, a preview without fake skin analysis, care URLs, keyboard skip link, visible API-limit errors, missing Hindi voice fallback, spoken-text equality, tab isolation, the production manifest/service worker and offline shell. Any simulated provider-limit or speech behavior exists only in the tests.

Accessibility scans use axe-core's WCAG 2 A/AA and 2.1 AA rules on the five main screens, source dialog and corrected-report results. Automated scans cannot establish complete accessibility; keyboard focus, labels and touch targets also received manual inspection.

## Visual review and fixes

The running app was opened in a browser, and screenshots were inspected at desktop, tablet and mobile sizes. Later screenshots were inspected after the first visual pass. Fixes included larger/darker supporting text, measured contrast corrections, two-column report fields on narrow screens, full-width mobile actions, wrapping source chips, visible keyboard focus and 44px primary touch targets. The source dialog uses native modal keyboard/focus behavior and a visible close button. Mobile navigation and the menu were inspected; no horizontal overflow appeared in the tested home/report layouts.

Representative synthetic screenshots are in [screenshots](screenshots). Browser-test screenshots and traces are generated under `frontend/test-results/` and are ignored by Git. The final handoff reports the actually completed test counts; failures were fixed before those results were recorded.

## What still needs evaluation with a key or accounts

1. Verify authentication/model access in the particular free Groq account. Run matched English/Hindi prompts, compare every factual statement and source, and record failures as well as successes.
2. Test image transcription on labelled non-patient report images, with deliberate OCR ambiguity. Never skip correction; do not infer units or population ranges.
3. Evaluate skin-photo descriptions across lighting/skin tones and confirm that unsupported or non-skin images do not receive diagnoses. No vision reliability claim is made by this project.
4. Deploy to the user's Render/Cloudflare accounts, confirm exact CORS and public URLs, observe a real Render cold start, and install/launch on a physical Android device.

## Conversation and retrieval follow-up

Additional synthetic cases cover greetings without a provider call, broad “sugar” clarification, detailed source reading, food follow-ups in the same session, and explicit consent/missing-key explanations. Backend regressions also check that the selected diet passages contain actual food guidance, vague sugar context omits clinical cutoffs, and Diabetes Insipidus remains its own topic. The title/alias token sets are cached; current measurements are stored with the new evaluation run rather than reusing the initial benchmark.

A live generic detailed management question returned a 283-word answer and links to Hyperglycemia, Diabetic Diet, Blood Glucose and Diabetes. Manual inspection also found that the model added mechanisms/advice beyond the selected passages and over-specific thresholds for an earlier one-word query. The final change prioritizes the actual food-guidance passage, narrows broad-question context to introductory material, and strengthens the evidence-only prompt. A subsequent live “sugar” request returned a 289-word general overview with topic clarification, three source links and no numeric clinical cutoffs. These observations are not passed medical-accuracy cases. The model can still make mistakes; no claim that these changes eliminate hallucinations is made.

The small local set does not demonstrate medical safety, diagnostic accuracy, language-wide translation quality, general OCR accuracy or zero hallucinations.

## Private book and structured rendering

The user-named 2002 Gale Volume 1 PDF was inspected locally, including a rendered two-column page. Its private index contains 2,837 passages and 282 detected entry titles from 637 PDF pages. A local-only asthma request retrieved the Definition section at PDF page 393 and the private page endpoint returned HTTP 200. Unrelated-topic retrieval returned no hits. None of the real book text is included in this public evaluation JSON or in CI fixtures.

Synthetic tests verify book metadata, PDF page bounds, default-off external sharing, the separate `book_consent` flag, revocation/history filtering and disabled private access on public/Render deployments. The external live book test was rejected by automatic approval review because explicit approval to send private book passages to Groq was missing; that transfer was not performed. Local indexing is complete, while live combined book+AI validation remains pending that permission.

The final answer renderer and synthetic book-source dialog were visually reviewed at desktop, tablet and mobile widths. Headings, bullets, numbered steps and emphasis render as semantic elements without injecting HTML. Speech is checked against the rendered answer's text. See [PRIVATE_REFERENCE.md](PRIVATE_REFERENCE.md) for setup, privacy and publication boundaries.
