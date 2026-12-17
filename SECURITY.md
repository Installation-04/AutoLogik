# Security policy

## Reporting a vulnerability

Please do **not** open a public issue for a security problem. Use GitHub's private reporting instead:
**Security → Report a vulnerability** on this repository. Include the version, the steps to reproduce and the impact you see.
You will get an answer as soon as possible; there is no bounty program.

## Scope and design notes

AutoLogik is a **local, single-user desktop tool**. It is designed to listen on `127.0.0.1` only and has no authentication.
Do not expose it to a network or the internet (for example with a reverse proxy or `--host 0.0.0.0`).

- **API keys** for AI providers are stored in the local SQLite database **unencrypted**. They are never included in backups and never written to logs. Encrypting them with the OS keychain is on the roadmap.
- **AI providers**: when a hosted provider is configured, the program, the specification text and any uploaded document text are sent to that provider. Use a local model (Ollama, LM Studio) to keep everything on your machine.
- **Uploaded documents** are parsed in memory and not stored; only the extracted text you keep in the notes is saved.
- **Telemetry**: none.

## Functional safety

AutoLogik generates PLC code with the help of an AI model. Generated programs must be reviewed, simulated and tested by a qualified person before any commissioning. The tool does not replace the vendors' software or a functional-safety validation (IEC 61508 / ISO 13849 / IEC 62061).
