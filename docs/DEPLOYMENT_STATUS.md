# Current deployment

- Website: https://medibot-v3-priyanshu.pages.dev/
- Backend health: https://medibot-v3-api.onrender.com/health
- Source: https://github.com/priyanshuchand7037-wq/medibot_v3
- Render service: https://dashboard.render.com/web/srv-dcn7dekipgvc73bjicmg

The website and backend have been deployed and their public endpoints verified. The public health response reports 1,016 MedlinePlus topics and configured AI services. A generic live chat request and a synthetic report extraction/comparison were checked successfully. The private local book is disabled in the public deployment.

## Account activation still pending

The permanent MongoDB Atlas free cluster and restricted application database user have been created. Local connectivity and required indexes were verified. The hosted backend cannot yet connect: add the exact outbound CIDR ranges from the Render service's **Connect → Outbound** panel to the Atlas project's Network Access list, then restart or redeploy the backend. Do not confuse a successful health HTTP status with database readiness: check `database_connected` and `accounts`.

The supplied Firebase web key is configured on the backend, but the latest configuration check returned `CONFIGURATION_NOT_FOUND`. Initialize Authentication and enable Email/Password in that Firebase project. Add `medibot-v3-priyanshu.pages.dev` as an authorized domain, and set verification/reset email action URLs to `https://medibot-v3-priyanshu.pages.dev/auth/action`. Follow [the account setup guide](ACCOUNTS_DEPLOYMENT.md).

Actual verification/reset email delivery and live signed-in history have not yet been verified. Test those with your own account after completing both provider settings. Guest chat remains available while accounts are unavailable.

## Verification completed

- 102 backend tests passed, using isolated synthetic identity/database fixtures.
- 36 browser tests passed across desktop, tablet and mobile viewports.
- 3 API proxy tests passed; the production frontend build passed.
- GitHub's initial **Build and test** workflow completed successfully for commit `bf165ed4c8fd6339b9ba418d3d84d97045e3262a`.
- Public health, anonymous access restrictions, validation redaction, generic AI chat and synthetic report endpoints were checked.

These are functional checks, not a medical accuracy claim or an independent security audit. Secrets and local private material are excluded from the repository. Pages was published through Wrangler direct upload; future frontend changes require a new build and Pages upload. Render is connected to the repository for backend deployments.
