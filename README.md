# Invoice Automation Agent

Zero-cost, client-agnostic invoice extraction. Clients send invoice PDFs or photos by email → the system extracts structured fields → writes a row to their Google Sheet (`Pending`) → backs up the original to Drive → and sends a daily Telegram batch summary for confirmation.

Built once; onboard a new client by adding one registry row (plus their Sheet and Drive folder).

## Features

- **Client registry** — map sender email → sheet, Drive folder, Telegram chat
- **PDF + image extraction** — text-layer PDFs via PyMuPDF; images / scanned PDFs via PaddleOCR
- **Groq structuring** — raw text → JSON (`invoice_number`, date, vendor, amount, GST, etc.)
- **Exception flagging** — incomplete extracts land as `Needs review` instead of batch-confirmable `Pending`
- **Daily Telegram summary** — count, total, sheet link; reply `CONFIRM` to mark Pending → Confirmed
- **Ops alerts** — pipeline failures notify you (not the client)

## Architecture

```mermaid
flowchart TD
  email[Gmail_invoice] --> n8n[n8n_workflow]
  n8n --> registry[Client_registry]
  n8n --> drive[Google_Drive_backup]
  n8n --> ocr[OCR_service_8089]
  ocr --> groq[Groq_structuring]
  groq --> sheet[Client_Google_Sheet]
  sheet --> telegram[Daily_Telegram_CONFIRM]
```

## Stack

| Layer | Tool |
| ----- | ---- |
| Orchestration | n8n (Docker, self-hosted) |
| OCR / PDF text | PaddleOCR + PyMuPDF (`ocr-service`, port **8089**) |
| Structuring | Groq API |
| Output / config | Google Sheets (per-client + Ops Tracker registry) |
| Backup | Google Drive (per-client folder) |
| Notifications | Telegram Bot API |
| Hosting (Phase 3) | Oracle Cloud Free Tier VM — not deployed yet |

## Repo layout

```text
ocr-service/          # FastAPI PaddleOCR service (Dockerfile, port 8089)
n8n-workflow/         # Exported main invoice workflow JSON
prompts/v1/           # PDF + image extract prompts
roadmap-current.md    # Build phases, ops KPIs, checklists
archive/              # Older roadmap snapshot
```

## Prerequisites

- Docker Desktop
- Groq API key
- Google credentials in n8n: Gmail OAuth, Sheets (service account or OAuth), Drive OAuth
- Telegram bot token (Phase 2 workflows)

Secrets stay in the n8n credential store (or a local `.env` that is gitignored). There is no committed `.env.example`.

## Local setup

### 1. OCR service

```powershell
cd "c:\Users\pvrns\Downloads\Invoice automation agent"
docker build -t invoice-ocr ./ocr-service
docker run -d --name invoice-ocr -p 8089:8089 --restart unless-stopped invoice-ocr
```

- Health: `GET http://localhost:8089/health`
- Extract: `POST http://localhost:8089/extract` (multipart field `file`)
- First request may download OCR models (slow once)

After reboot, prefer `docker start invoice-ocr` over rebuild/rm unless the image changed.

### 2. n8n

```powershell
docker run -d --name n8n -p 5678:5678 `
  -v n8n_data:/home/node/.n8n `
  --restart unless-stopped `
  n8nio/n8n
```

Open `http://localhost:5678`.

From inside the n8n container, the workflow calls OCR at:

```text
http://host.docker.internal:8089/extract
```

Import [`n8n-workflow/My workflow.json`](n8n-workflow/My%20workflow.json), attach credentials in the UI, then activate the Gmail trigger.

**Other workflows** (Daily summary, Confirm Pending, Error alerts) often live only in your local n8n instance. Re-export them into `n8n-workflow/` when you want them versioned in git. The committed file today is the **main invoice pipeline**.

After reboot: `docker start n8n` (and OCR). Only `docker rm` + a fresh `docker run` when you must change env (for example `WEBHOOK_URL` for a new tunnel).

### 3. Live Telegram Confirm (optional)

Outbound Daily Telegram messages do **not** need a public URL.  
**Telegram Trigger** (inbound `CONFIRM`) needs HTTPS that Telegram can reach (e.g. Cloudflare quick tunnel) and n8n `WEBHOOK_URL` / `N8N_HOST` set to that URL, then Publish the Confirm workflow.

Quick tunnels change hostname on every restart — without a fixed domain, expect to refresh `WEBHOOK_URL` when you need live Confirm again.

## Client onboarding (plug-and-play)

In the Ops Tracker **Client registry** sheet, add one row:

| Field | Purpose |
| ----- | ------- |
| `client_name` | Display name |
| `sender_email` | Allowed invoice sender (lookup key) |
| `sheet_id` | Client invoice Google Sheet |
| `drive_folder_id` | Backup folder |
| `telegram_chat_id` | Daily summary / Confirm chat |
| `status` | `active` to process |

Create their Sheet (columns matching the append mapping) and Drive folder first. Unknown senders should not be processed (alert ops).

## When something breaks — check first

1. Are `invoice-ocr` and `n8n` running? (`docker ps`)
2. OCR health on `:8089`?
3. Client registry: sender email, `status=active`, valid `sheet_id` / `drive_folder_id`
4. n8n credentials still valid (Gmail, Groq, Google, Telegram)
5. Latest n8n execution error on the failing node
6. For Confirm only: tunnel up, `WEBHOOK_URL` matches, workflow Published

## Status

| Phase | Status |
| ----- | ------ |
| Phase 1 — Core pipeline | Done |
| Phase 2 — Confirmation & monitoring | Mostly done (weekly execution-log review is a habit, not build) |
| Phase 3 — Always-on deploy | Not started |
| Phase 4 — Hardening (dupes, validation, accuracy tracker) | Not started |

Full checklist and ops KPIs: [`roadmap-current.md`](roadmap-current.md).

## Project status

Internal / WIP. No public license file yet.
