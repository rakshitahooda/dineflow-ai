# DineFlow local security boundary

This is a local portfolio prototype, not a production restaurant system. Do not expose either server to a LAN or the internet. Run one backend worker on 127.0.0.1 and use the frontend's localhost proxy. Public deployment remains out of scope.

## Staff access

From the backend directory, with the existing Python environment active and the backend stopped, run `python -m app.core.setup_staff`. The terminal asks for a 12–256 character password twice with hidden input. There is no default password and no web-based password setup endpoint. Restart after setup/reset. Do not put the password in `.env`, commands, source control or chat.

The local security file defaults to `backend/.dineflow-security.json`. It contains a random signing key and salted scrypt password hash, not the plaintext password. Its writes are atomic and permissions are best-effort owner-only; Windows ACLs must still protect your account and project directory. `SECURITY_FILE` can override its location. Keep the file private and out of source ZIPs. Back it up privately if you need to retain browser order claims. Resetting the staff password revokes staff sessions; deleting/replacing the security file also invalidates customer order claims.

The kitchen, admin, inventory and operations pages share ONE staff role/password. The API enforces staff access too: menu writes, order lists/status changes, inventory, operations and API docs are protected. Sessions expire after eight hours, are held only in this backend process and are revoked by logout or backend restart. Multiple workers are not supported. There are no individual staff accounts, roles, MFA, account recovery service or audit attribution.

## Customer orders

Menu reading, customer ordering and the AI receptionist remain accessible without staff sign-in, but only on this PC. A signed HttpOnly browser cookie permits a customer browser to retrieve its own last 50 orders and invoices for seven days. Existing orders without a claim cookie can be looked up by signed-in staff. Another browser cannot retrieve those orders merely by guessing their IDs. Clearing cookies, switching between localhost and 127.0.0.1 or changing browsers loses access; sign in as staff to look up old orders. Cookies are not a customer identity system and a shared browser shares its order access.

## Request hardening

The API rejects non-loopback clients and unexpected Host values. State-changing API requests require `X-Dineflow-Request: 1`, reject unapproved or cross-site Origins and have a 64 KiB request limit. CORS is not enabled. Cookies use HttpOnly and SameSite=Strict. Secure is enabled only when the request itself is HTTPS; this local HTTP prototype deliberately does not claim encrypted transport. Responses apply no-store, anti-framing and MIME-sniffing headers. PDF labels and user text are XML-escaped before ReportLab rendering. Failed staff logins and customer order/AI requests have local in-memory throttles.

These controls are not a substitute for HTTPS, a hardened reverse proxy, production identity and authorization, durable abuse controls, monitoring, backup/recovery, security review and an appropriate customer data policy. Rate limits reset with restart; one staff role cannot separate kitchen and management powers. Software running under your Windows account can read local files and attack local services; this does not defend against a compromised PC.

## Preserve the original data

No existing database, .env file, real security file, dependency directory or private data is included in the update. Keep the same backend working directory and DATABASE_PATH; inventory migration is additive. Back up the database before applying updates. Do not run tests against your real database: the supplied tests use isolated temporary stores. Inventory remains manual, Paid remains an order status rather than verified payment, and operations remains read-only. No stock is automatically deducted and no recipes or forecasts are inferred.

## Evidence and limitations

On Linux/Python 3.11, all 138 backend tests passed, including authentication, CSRF/origin rejection, session invalidation, rate limits, other-browser order/invoice denial, PDF escaping and existing feature regressions. The frontend production build passed on Node 22.17.0. Linux Chromium checked first-use setup, bad-password handling, staff pages, API denial, guest order/invoice ownership, kitchen transitions, logout, mobile layouts and offline errors using a separate test database. npm audit and pip-audit reported no known advisories in the tested dependency sets on 6 November 2026; that is a point-in-time advisory check, not proof of security. One Starlette/httpx test-client deprecation warning remains.

Windows application/testing and real Ollama inference were not performed. The lock includes Windows platform dependencies, but Windows compatibility still needs local verification. No deployment, publication, penetration test or production-security certification was performed.
