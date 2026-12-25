# Current deployment

- Website: https://medibot-v3-priyanshu.pages.dev/
- Backend health: https://medibot-v3-api.onrender.com/health
- Source: https://github.com/priyanshuchand7037-wq/medibot_v3
- Render service: https://dashboard.render.com/web/srv-dcn7dekipgvc73bjicmg

The website and backend have been deployed and their public endpoints verified. The public health response reports 1,016 MedlinePlus topics and configured AI services. A generic live chat request and a synthetic report extraction/comparison were checked successfully. The private local book is disabled in the public deployment.

## Accounts connected; email delivery check pending

The permanent MongoDB Atlas free cluster and restricted application database user have been created. Local connectivity and required indexes were verified. The owner supplied Render outbound ranges `74.220.49.0/24` and `74.220.57.0/24`; both were added to Atlas Network Access. After redeployment, public health reports `database_connected: true` and `accounts: true`, and the public session endpoint reports `available: true`.

The supplied Firebase web key is configured on the backend, and the Firebase project configuration check now returns HTTP 200. Browser checks verified that both the public site and restarted local site show email/password sign-in and the Create an account action. Ensure `medibot-v3-priyanshu.pages.dev` is an authorized domain, and set verification/reset email action URLs to `https://medibot-v3-priyanshu.pages.dev/auth/action`. Follow [the account setup guide](ACCOUNTS_DEPLOYMENT.md).

Actual verification/reset email delivery and live signed-in history have not yet been verified. Test those with your own account; no real user account or verification email was created by the automated smoke checks. Guest chat also remains available.

## Verification completed

- 102 backend tests passed, using isolated synthetic identity/database fixtures.
- 36 browser tests passed across desktop, tablet and mobile viewports.
- 3 API proxy tests passed; the production frontend build passed.
- GitHub's initial **Build and test** workflow completed successfully for commit `bf165ed4c8fd6339b9ba418d3d84d97045e3262a`.
- Public health, anonymous access restrictions, validation redaction, generic AI chat and synthetic report endpoints were checked.

These are functional checks, not a medical accuracy claim or an independent security audit. Secrets and local private material are excluded from the repository. Pages was published through Wrangler direct upload; future frontend changes require a new build and Pages upload. Render is connected to the repository for backend deployments.
