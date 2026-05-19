# Tools

Python scripts for deterministic execution. Each script does one thing well.

## Conventions
- Scripts load credentials from `.env` via `python-dotenv`
- All scripts are callable from the project root: `python tools/<script>.py`
- Scripts accept arguments via CLI flags or stdin; output results to stdout or cloud services
- No script should store secrets — read from `.env` only
