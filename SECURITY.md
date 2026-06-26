# Security Policy

## Reporting a Vulnerability

Please **do not** open a public GitHub issue for security vulnerabilities.

Instead, email the maintainer directly with:
- Description of the vulnerability
- Steps to reproduce
- Potential impact

You will receive a response within 48 hours. We take all reports seriously.

## Scope

This tool processes local files and uses the GitHub CLI and Ollama locally.
It does not transmit data to any external service other than GitHub (via `gh`).

## Secret Detection

The built-in secret scanner warns about potential credentials before upload
but is **not a substitute** for a dedicated secrets management solution.
Always review your projects before publishing.
