# DineFlow AI

DineFlow AI is a local-first restaurant ordering prototype. Diners browse a
real menu loaded from the backend, build a cart, review and place an order,
then follow the actual kitchen status and download a PDF invoice. Staff use
the same local app for the kitchen board, menu and order administration,
manual inventory, and a read-only operations brief.

This is a portfolio prototype that runs on your own PC over localhost. It is
not a public deployment and it has no online payment step: placing an order
records the order in the local system, and "Paid" is an order status set by
staff, not a verified payment.

## What is in the app

- Customer menu at `/`: menu-first page with search, category filters, and
  distinct loading, connection-failed, genuinely empty, sold-out, and
  no-search-match states. A failed menu request is never shown as zero
  dishes.
- AI ordering assistant: optional and collapsed by default. It interprets
  typed requests against the live menu, returns an editable draft, and adds
  items to the cart only after explicit approval. The AI never places an
  order by itself. Manual ordering works without the AI service.
- Cart and checkout: persistent cart, server-confirmed prices and totals,
  quantity and note editing, duplicate-submit protection, and a clear
  warning if a network failure means the order outcome is unconfirmed, so
  the order is not blindly sent twice.
- Confirmation and tracking: after ordering, the customer sees the actual
  backend status (received, preparing, ready, served, paid) in a live
  tracking panel that refreshes every 10 seconds and keeps the last known
  status if a refresh fails. The invoice PDF download is on that panel.
- Kitchen display at `/kitchen`: Pending, Preparing, and Ready columns,
  oldest ticket first, waiting-time flags, last-updated time, and refresh
  error reporting.
- Admin at `/admin`: order list and menu management with filters, and an
  inline confirmation before deleting a dish.
- Inventory at `/inventory`: a manual stock ledger with balances, reorder
  levels, adjustments for receipt, usage, waste, and counts, and movement
  history. Orders do not deduct stock automatically.
- Operations at `/operations`: a read-only brief computed from the database,
  with optional local Ollama routing for unfamiliar questions. Facts and
  answers are computed by code; no AI-generated SQL, writes, or forecasts.

Backend prices, availability, tax, totals, and order snapshots are
authoritative. Money is handled in integer paise on the server.

## Run it locally (Windows PowerShell)

You need Python 3.11, Node.js 20.19 or newer (22.12 or newer recommended),
and, only for the AI features, Ollama running locally.

1. Backend setup. From the `backend` folder, activate your existing Python
   environment, then install the locked dependencies:

   ```powershell
   python -m pip install -r requirements-lock.txt
   ```

2. Set the staff password with the backend stopped. Input is hidden while
   you type; enter the same password twice. Never put the password in chat,
   commands, `.env`, or source control.

   ```powershell
   python -m app.core.setup_staff
   ```

   This writes a salted password hash and signing key to a private local
   file, `backend/.dineflow-security.json`. That file, your `.env`, and your
   database are excluded by `.gitignore` and must never be committed.

3. Start the backend, one worker, on loopback only:

   ```powershell
   python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```

   Copy `.env.example` to `.env` in the backend folder first if you need to
   change the database path or Ollama settings. Keep the same working
   directory and `DATABASE_PATH` across restarts so existing data stays.

4. Frontend, in a second terminal from the `frontend` folder:

   ```powershell
   npm.cmd ci
   npm.cmd run build
   npm.cmd run dev
   ```

   On Windows PowerShell, use `npm.cmd` if plain `npm` is blocked by the
   execution policy.

5. Open `http://127.0.0.1:5173` in a browser on this PC. Customer ordering
   is open locally. Kitchen, admin, inventory, and operations require the
   staff password set in step 2. Sign out to check the pages ask again.

Keep both servers running in their own terminals. If the header shows
"Service connection unavailable", the backend on port 8000 is not reachable;
the menu will say the menu is temporarily unavailable rather than showing
zero dishes.

## Tests and build

Backend (from the `backend` folder, existing environment active):

```powershell
python -m pytest tests -q
```

Frontend (from the `frontend` folder):

```powershell
npm.cmd run build
```

## Security boundary

Read `backend/SECURITY.md` before running this anywhere except your own PC.
In short: one shared local staff role with eight-hour sessions, loopback-only
serving, HttpOnly cookies for customer order access in the ordering browser,
and request protections on write endpoints. There are no individual staff
accounts, roles, MFA, HTTPS deployment, or production monitoring. Do not
expose either server beyond localhost.

## Repository notes

No real `.env`, database, `.dineflow-security.json`, password, virtual
environment, `node_modules`, or build output is tracked in this repository.
Only the example environment files (`.env.example`) are included.
