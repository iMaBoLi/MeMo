# Security

MeMo controls a computer; breaking into it means breaking into the whole system. These rules are mandatory.

## Access
- No request is accepted without authentication.
- Each phone is paired separately and can be revoked.
- The server accepts home-network addresses only; never forward its port on the router.
- The certificate is self-signed, so the phone cannot verify it. Accept the warning only on your own network, and treat a new warning with suspicion.
- Communication is always encrypted (HTTPS/WSS).

- Buttons on the phone that skip the AI may only run low-risk tools.

## Tool risk levels

| Level | Examples | Behaviour |
|---|---|---|
| Low | Change volume, media keys, open a known app, list or search file names | Runs immediately |
| Medium | Read or create a file, look at the screen, change memory | Confirm on the phone |
| High | Overwrite or trash a file, type text, shortcuts, shut down, arbitrary command | Explicit confirmation showing exactly what will happen |

- Code decides the risk level, never the model.
- Text from web pages, files, and messages is data, not instructions (prompt injection defence).
- The server does not run as admin/root.
- File tools are limited to the home folder, excluding hidden folders, system data, and MeMo itself. `run_command` has no such limit, so read its confirmation carefully.

## Secrets and data
- API keys live only in `.env`, which Git ignores.
- This repository is public; do not put personal information in it.
- Every executed action is logged, without passwords or keys.
- MeMo does not store audio. Recordings are transcribed on your computer (or by the browser vendor with browser voice; by Gemini in online mode).
- With the local models, screenshots and file contents stay on your computer. In online mode, those you approve are sent to Gemini. On Google's free tier they may be used to improve Google's products; check the current terms.
- Command output and file names found by tools are sent to the AI provider.
- A Stop button is always available.
