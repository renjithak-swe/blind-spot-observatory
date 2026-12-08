# Auth0 setup for BSO (owner guide)

Status: **owner action required**. BSO's OIDC backend-for-frontend (M01-S4) is implemented and tested against a synthetic issuer (`apps/api/tests/test_m01_oidc.py`). It has **not** been run against a real Auth0 tenant. Real-tenant verification is recorded separately in PROJECT_STATE once you have done the steps below.

Decision: Auth0 free tier is the **initial** provider (owner decision D-F-1, under ADR A19). It is not a permanent dependency. BSO keeps its own actors, memberships, ownership, reviewer assignments and policy. Auth0 only proves who the person is; BSO decides what they may do.

Never paste secrets into chat, issues or committed files. The client secret goes only into your secret store and a gitignored env file.

## 1. How BSO uses Auth0

| Item | Value |
|---|---|
| Flow | Authorization Code + PKCE (S256), `state` and `nonce`, server-side code exchange |
| Client type | Confidential (Regular Web Application); the secret stays in the API container |
| Scope requested | `openid` only: no email, profile, or Google/GitHub API access |
| Login page | Auth0 Universal Login |
| Browser credential | `__Host-bso_session` cookie (HttpOnly, Secure, SameSite=Lax), server-side session row; no token in browser storage |
| Identity key | `(iss, sub)` → BSO actor. Email is never read; Google and GitHub accounts are never linked automatically |
| Roles | Never from Auth0. Steward and reviewer rights come from BSO's own grants and assignments |
| Logout | BSO revokes its session, then sends the browser to Auth0's `end_session_endpoint` if the tenant publishes it |

BSO routes (all same-origin under the app's public URL):

| Route | Purpose |
|---|---|
| `GET /api/v1/auth/login?return_to=/path` | starts sign-in (302 to Auth0) |
| `GET /api/v1/auth/callback` | **Auth0 callback URL** |
| `GET /api/v1/auth/session` | current session and CSRF token |
| `POST /api/v1/auth/logout` | sign-out (needs the CSRF header) |

## 2. Create the tenant

1. Sign up at auth0.com and create **one** tenant for development. Use a separate tenant later for any participant pilot, so test users and settings never mix with real ones.
2. **Region.** You choose it at tenant creation, and it cannot be changed later. It decides where Auth0 stores user profiles and logs. Pick the region your ethics and data-protection review expects. EU is the usual choice for GDPR-style review. Record the choice in DECISION_LOG.
3. Tenant name: neutral, e.g. `bso-dev`. It appears in the issuer URL and on the login page.

## 3. Create the application

Applications → Applications → **Create Application** → name `BSO Web (dev)` → **Regular Web Applications**.

Settings tab:

| Field | Development value |
|---|---|
| Allowed Callback URLs | `http://localhost:5173/api/v1/auth/callback` |
| Allowed Logout URLs | `http://localhost:5173/` |
| Allowed Web Origins | leave empty (no browser SDK) |
| Allowed Origins (CORS) | leave empty |
| Application Login URI | leave empty |

The dev URLs use `localhost:5173`, the Vite dev server. Vite proxies `/api` to the API on `:8000`, so the browser and the callback share one origin. Use `localhost`, not `127.0.0.1`. `PUBLIC_BASE_URL` must match the origin exactly, because the API compares the Origin header of state-changing requests with it.

Advanced Settings:
- **OAuth** tab: JSON Web Token signature algorithm **RS256**; **OIDC Conformant** on.
- **Grant Types** tab: only **Authorization Code**. Turn off Implicit, Refresh Token, Client Credentials and Password.

Credentials tab: Authentication Method **Client Secret (Post)**. BSO sends the secret in the token request body.

Copy the **Domain**, **Client ID** and **Client Secret** straight into your secret store or the gitignored env file (section 6). Do not paste them anywhere else.

## 4. Connections: Google and GitHub only

Authentication → Social:
- **Google** (`google-oauth2`). For anything beyond local testing, create your own Google OAuth client in Google Cloud Console and enter its ID and secret here. Auth0's shared development keys are for testing only.
  - Google's redirect URI is `https://<your-tenant-domain>/login/callback`.
  - Leave every extra Google permission unticked. BSO needs no Google API access.
- **GitHub**. Create a GitHub OAuth App (GitHub → Settings → Developer settings → OAuth Apps).
  - Its callback is `https://<your-tenant-domain>/login/callback`.
  - In Auth0, tick **no** repository, organization or other extra permissions. BSO never needs repository access.

For each connection, open its **Applications** tab and enable it **only** for `BSO Web (dev)`.

Authentication → Database → **Username-Password-Authentication**:
- Turn it **off** for `BSO Web (dev)`, so only Google and GitHub are offered.
- If you ever enable passwords, the Free plan has no breached-password detection (see section 8).

Do **not** add account-linking extensions, Actions or Rules that merge users by email. BSO treats each `(issuer, subject)` as a separate account on purpose.

## 5. Logout and API audience

- Tenant Settings → Advanced → turn on **RP-Initiated Logout End Session Endpoint Discovery**.
  - BSO then signs the browser out of Auth0 too, returning to `PUBLIC_BASE_URL/`.
  - If this is off, BSO still ends its own session, but Auth0's session stays and the next sign-in may skip the login page.
- **API audience: not required.** The BFF authenticates the browser with its own session and never calls an API with an Auth0 access token. Create an Auth0 API, and set `OIDC_API_AUDIENCE` to its identifier, only if a non-browser client must call BSO with Bearer access tokens later.
  - The API then accepts RS256 access tokens whose `aud` is that identifier.
  - It never accepts ID tokens. Startup refuses an audience equal to the client ID.

## 6. Environment variables

| Variable | Example (dev) | Notes |
|---|---|---|
| `OIDC_ISSUER` | `https://bso-dev.eu.auth0.com/` | `https://` + Domain + **trailing `/`**. Must equal the `iss` claim exactly |
| `OIDC_CLIENT_ID` | from the app's Settings | |
| `OIDC_CLIENT_SECRET` | from the app's Credentials | **secret** |
| `PUBLIC_BASE_URL` | `http://localhost:5173` | browser origin, no trailing slash; https in production |
| `SESSION_COOKIE_SECURE` | `true` (default) | production refuses `false` |
| `OIDC_API_AUDIENCE` | empty | only for Bearer API clients (section 5) |

Where to put them:
- **Docker dev stack:** create `infra/.env`. It is gitignored (`git check-ignore -v infra/.env` should print the rule). `infra/docker-compose.yml` passes the variables to the API. Then run `docker compose -f infra/docker-compose.yml up -d --quiet-pull`.
- **API run directly:** `apps/api/.env` (gitignored), or export the variables in your shell.
- **Production:** fill `prod.env` from `infra/prod.env.example` out of a secret store. `docker-compose.prod.yml` refuses to start without the OIDC variables and an https `PUBLIC_BASE_URL`.

All OIDC variables empty means OIDC is off: the login route answers 404 and dev sign-in (dev/test only) remains.

Safe secret handling:
- Keep the secret out of shell history: put it in the env file with an editor, not with `export` typed at the prompt.
- Rotate it in Auth0 (Credentials → Rotate) if it was ever exposed, then update the env file and restart the API.
- Never give the secret to the web app. Vite env variables are public.

## 7. Development vs production

| | Development | Production / pilot |
|---|---|---|
| Tenant | `bso-dev` | separate tenant |
| Callback | `http://localhost:5173/api/v1/auth/callback` | `https://<app-domain>/api/v1/auth/callback` |
| Logout URL | `http://localhost:5173/` | `https://<app-domain>/` |
| Google/GitHub keys | your own OAuth apps (Auth0 dev keys only for a quick try) | your own OAuth apps, verified consent screen |
| Dev sign-in | on (`DEV_AUTH_ENABLED`, development/test only) | refused by configuration |
| Cookie | `__Host-bso_session`, Secure. Chrome and Firefox accept Secure cookies on `http://localhost`; Safari may not, so use Chrome or Firefox for local sign-in | same, over https |

**Production blocker:** no compose service serves the web app and the API from one origin yet. The web image's nginx (`apps/web/nginx.conf`) serves only the SPA and does not proxy `/api`, and the compose files have no web service. Same-origin sessions need one origin for both, so a reverse proxy, or an nginx `location /api/` block, must be added before any deployment. No deployment is authorised now.

## 8. Before participant release: Free-plan review

The Auth0 pricing page was read on 2026-12-08; it shows no date of its own. Re-check it before release.

| Topic | Free plan (as read) | Consequence for BSO |
|---|---|---|
| Users | up to 25,000 monthly active | ample for a pilot |
| Social connections | unlimited ("subject to system limitations") | Google + GitHub fine |
| MFA | Pro and Enterprise MFA factors "Not available" | Auth0 MFA **cannot** be required on Free. Participants rely on their Google/GitHub account security. A paid plan is needed if MFA must be enforced (e.g. for stewards) |
| Dashboard admins | 3 Admin/Contributors, Admin role only | at most 3 people can administer the tenant, all with full rights |
| Logs | 1-day retention, no log streaming | no durable sign-in audit trail from Auth0. BSO's `auth_session` table is the record |
| Brute-force / suspicious IP | included | — |
| Breached password detection | not available | another reason to keep the password database off |
| Support | community only | no support SLA |
| Custom domain | 1, needs card verification | optional, **but decide before real users sign in**: switching an existing tenant to a custom domain changes `iss`, so every person becomes a new BSO actor and `OIDC_ISSUER` must change |

Open review items. None are decided by this document:
- **Account recovery.** With social login only, recovery is Google's or GitHub's. If a participant loses that account, they come back as a new BSO actor. Re-attaching their old actor would need a steward procedure that does not exist yet; that is a governance decision (M09).
- **Privacy and data processing.** Auth0, now part of Okta, stores each user's social profile (name, email, picture) in the tenant, even though BSO requests only `openid` and stores none of it. Review Okta's data processing terms, the sub-processor list and the tenant region with the ethics process before real participants sign in.
- **Logout confirmation.** BSO keeps no ID token, so it cannot send `id_token_hint` to Auth0's logout endpoint. Auth0 may then show a logout confirmation page. Check this during real-tenant verification (section 9), and decide whether that is acceptable.
- **Access tokens (only if `OIDC_API_AUDIENCE` is set).** BSO checks the signature, issuer, audience and expiry. It does not check scopes or the client application. Any application in the tenant that gets a token for that audience is accepted, but only for an actor that already exists. Restrict which applications may request the API in Auth0 before enabling this.
- **Client address behind a proxy.** Sign-in rate limits are keyed by the TCP peer. Behind the reverse proxy that production needs, all users share one peer address. A trusted-proxy client-address rule must be decided before deployment.
- **Final community authentication policy and alternative login methods** (e.g. email passwordless, institution SSO). These remain open collaborative decisions.

## 9. Verify with your tenant (record the result in PROJECT_STATE)

1. Start the stack with the variables set and open `http://localhost:5173/investigations`. The sidebar shows **Sign in**.
2. Sign in with Google. You return to `/investigations`, signed in as "Participant".
3. In DevTools → Application → Cookies there is only `__Host-bso_session` (HttpOnly, Secure). Local and session storage hold no token.
4. Create an investigation. It succeeds, and the request carries `X-CSRF-Token`.
5. Sign out. You pass through Auth0's logout and come back to `/`.
6. Sign in with GitHub. Expect a **different** actor, even with the same email.
7. Optional: `docker compose -f infra/docker-compose.yml exec api python -m bso.manage disable-actor <actor id>`. The next request answers 401, and sign-in shows "This account is disabled".
