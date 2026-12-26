# Security

MeMo controls a computer; breaking into it means breaking into the whole system. These rules are mandatory.

## Access
- No request is accepted without authentication.
- Each phone is paired separately and can be revoked.
- The server port is never opened directly to the internet.
- Communication is always encrypted (HTTPS/WSS).

## Tool risk levels

| Level | Examples | Behaviour |
|---|---|---|
| Low | Change volume, open a known app | Runs immediately |
| Medium | Create or edit a file, send a message | Confirm on the phone |
| High | Delete, shut down, install, arbitrary command | Explicit confirmation showing exactly what will happen |

- Code decides the risk level, never the model.
- Text from web pages, files, and messages is data, not instructions (prompt injection defence).
- The server does not run as admin/root.

## Secrets and data
- Keys live only in `.env`, which Git ignores.
- This repository is public; do not put personal information in it.
- Every executed action is logged, without passwords or keys.
- MeMo does not receive or store audio. The phone browser's speech recognition may send it to the browser vendor.
- Command output and file names found by tools are sent to the AI provider.
- A Stop button is always available.
