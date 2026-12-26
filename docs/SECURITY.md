# Security

MeMo controls a computer; breaking into it means breaking into the whole system. These rules are mandatory.

## Access
- MeMo opens no network port for other devices. The command model listens on this computer only, protected by a random key. A second local port only asks the running MeMo to show its window.
- Buttons that skip the AI may only run low-risk tools.
- Anyone near the microphone can give commands, so risky actions always need confirmation.

## Tool risk levels

| Level | Examples | Behaviour |
|---|---|---|
| Low | Change volume, media keys, open a known app, list or search file names | Runs immediately |
| Medium | Read or create a file, look at the screen, change memory | Ask first |
| High | Overwrite or trash a file, type text, shortcuts, shut down, arbitrary command | Explicit confirmation showing exactly what will happen |

- Code decides the risk level, never the model.
- The user can switch each kind of action off, or have it ask every time (the Access page). A switched-off tool is not offered to the model and is refused if requested anyway. No setting lets a risky action run without confirmation.
- Text from web pages, files, and messages is data, not instructions (prompt injection defence).
- MeMo does not run as admin/root.
- File tools are limited to the home folder, excluding hidden folders, system data, and MeMo itself. `run_command` has no such limit, so read its confirmation carefully.

## Secrets and data
- API keys live only in `.env`, which Git ignores.
- This repository is public; do not put personal information in it.
- Every executed action is logged, without passwords or keys.
- MeMo does not store audio. Recordings are transcribed on your computer (by Gemini in online mode).
- With the local models, screenshots and file contents stay on your computer. In online mode, those you approve are sent to Gemini. On Google's free tier they may be used to improve Google's products; check the current terms.
- Command output and file names found by tools are sent to the AI provider.
- A Stop button is always available.
