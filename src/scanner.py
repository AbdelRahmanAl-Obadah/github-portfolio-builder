"""
Secret Scanner
==============
Scans project files for potential secrets, API keys, and credentials
before uploading to GitHub. Warns — never blocks.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import List, NamedTuple, Optional


class SecretFinding(NamedTuple):
    """A potential secret found in a file."""

    file: str
    line_number: int
    pattern_name: str
    snippet: str  # Redacted preview
    env_var: str  # Suggested environment variable name (e.g. "API_KEY")


# Patterns that suggest secrets — ordered most-specific first
_SECRET_PATTERNS: List[tuple[str, re.Pattern[str]]] = [
    ("AWS Access Key",        re.compile(r"AKIA[0-9A-Z]{16}")),
    ("AWS Secret Key",        re.compile(r"(?i)aws.{0,20}secret.{0,20}['\"][0-9a-zA-Z/+]{40}['\"]")),
    ("GitHub Token",          re.compile(r"gh[pousr]_[A-Za-z0-9]{36}")),
    ("Google API Key",        re.compile(r"AIza[0-9A-Za-z\-_]{35}")),
    ("Stripe Secret Key",     re.compile(r"sk_live_[0-9a-zA-Z]{24}")),
    ("Stripe Publishable Key",re.compile(r"pk_live_[0-9a-zA-Z]{24}")),
    ("Twilio Auth Token",     re.compile(r"(?i)twilio.{0,20}['\"][0-9a-f]{32}['\"]")),
    ("SendGrid API Key",      re.compile(r"SG\.[A-Za-z0-9\-_]{22}\.[A-Za-z0-9\-_]{43}")),
    ("Private RSA Key",       re.compile(r"***REDACTED***")),
    ("Private EC Key",        re.compile(r"***REDACTED***")),
    ("Generic Secret",        re.compile(r"(?i)(secret|password|passwd|api_key|apikey|auth_token)\s*=\s*['\"][^'\"]{8,}['\"]")),
    ("Generic Bearer Token",  re.compile(r"(?i)bearer\s+[A-Za-z0-9\-_\.]{20,}")),
]

# Captures NAME = "value" / NAME: 'value' so we can name the .env variable
_VAR_CAPTURE = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)\s*[:=]\s*(['\"])([^'\"]{6,})\2")

# File extensions to skip (binaries, lock files, etc.)
_SKIP_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".gif", ".ico", ".svg", ".woff", ".woff2",
    ".ttf", ".eot", ".mp4", ".mp3", ".zip", ".tar", ".gz", ".lock",
    ".sum", ".min.js", ".map",
}

# Directories to skip
_SKIP_DIRS = {
    "node_modules", "vendor", ".git", "__pycache__", ".venv",
    "venv", "env", "dist", "build", ".cache",
}


class SecretScanner:
    """Scans project source files for potential secrets.

    Args:
        logger: Logger instance.
    """

    def __init__(self, logger: Optional[logging.Logger] = None) -> None:
        self.logger = logger or logging.getLogger("portfolio_builder.scanner")

    def scan(self, project_path: Path) -> List[SecretFinding]:
        """Scan all text files in a project for potential secrets.

        Args:
            project_path: Root directory of the project.

        Returns:
            List of findings (may be empty).
        """
        findings: List[SecretFinding] = []

        for path in self._iter_files(project_path):
            try:
                text = path.read_text(encoding="utf-8", errors="ignore")
                for line_num, line in enumerate(text.splitlines(), 1):
                    for name, pattern in _SECRET_PATTERNS:
                        if pattern.search(line):
                            snippet = self._redact(line.strip()[:120])
                            env_var = self._guess_var_name(line, name)
                            findings.append(SecretFinding(
                                file=str(path.relative_to(project_path)),
                                line_number=line_num,
                                pattern_name=name,
                                snippet=snippet,
                                env_var=env_var,
                            ))
                            break  # one finding per line
            except Exception:
                pass  # skip unreadable files silently

        if findings:
            self.logger.warning(
                f"⚠  {len(findings)} potential secret(s) found in {project_path.name} — "
                "review before publishing!"
            )

        return findings

    def redact_in_place(
        self, project_path: Path, findings: List[SecretFinding]
    ) -> "dict[str, str]":
        """Replace each found secret's value with a placeholder directly in the
        source file, so nothing sensitive ever reaches the GitHub upload.

        Args:
            project_path: Root directory of the project.
            findings: Findings previously returned by `scan()`.

        Returns:
            Mapping of {env_var_name: pattern_name} for every secret actually redacted.
            Use this to generate a `.env.example` and a README "Environment
            Variables" section.
        """
        env_vars: "dict[str, str]" = {}

        by_file: "dict[str, list[SecretFinding]]" = {}
        for f in findings:
            by_file.setdefault(f.file, []).append(f)

        for rel_path, file_findings in by_file.items():
            full_path = project_path / rel_path
            try:
                lines = full_path.read_text(
                    encoding="utf-8", errors="ignore"
                ).splitlines(keepends=True)
            except Exception:
                continue

            changed = False
            for finding in file_findings:
                idx = finding.line_number - 1
                if idx >= len(lines):
                    continue
                new_line, redacted = self._redact_line(lines[idx], finding.pattern_name)
                if redacted:
                    lines[idx] = new_line
                    env_vars[finding.env_var] = finding.pattern_name
                    changed = True

            if changed:
                try:
                    full_path.write_text("".join(lines), encoding="utf-8")
                    self.logger.warning(
                        f"⚠  Redacted secret(s) in {rel_path} before upload "
                        f"— replaced with placeholder(s)."
                    )
                except Exception as e:
                    self.logger.error(f"Could not redact secrets in {rel_path}: {e}")

        return env_vars

    # ------------------------------------------------------------------ #

    @staticmethod
    def _iter_files(root: Path):
        """Yield text files, skipping ignored dirs and binary extensions."""
        for path in root.rglob("*"):
            if path.is_file():
                if any(part in _SKIP_DIRS for part in path.parts):
                    continue
                if any(path.name.endswith(ext) for ext in _SKIP_EXTENSIONS):
                    continue
                yield path

    @staticmethod
    def _redact(line: str) -> str:
        """Partially redact a line to avoid logging the actual secret."""
        if len(line) <= 20:
            return "***"
        return line[:10] + "***" + line[-5:]

    @staticmethod
    def _guess_var_name(line: str, pattern_name: str) -> str:
        """Best-effort variable name to expose as an environment variable."""
        m = _VAR_CAPTURE.search(line)
        if m:
            return m.group(1).upper()
        slug = re.sub(r"[^A-Z0-9]+", "_", pattern_name.upper()).strip("_")
        return slug

    @staticmethod
    def _redact_line(line: str, pattern_name: str) -> "tuple[str, bool]":
        """Replace the secret value in a single line with a placeholder.

        Returns the (possibly modified) line and whether a replacement happened.
        """
        m = _VAR_CAPTURE.search(line)
        if m:
            var_name = m.group(1).upper()
            placeholder = f"YOUR_{var_name}_HERE"
            new_line = line[: m.start(3)] + placeholder + line[m.end(3) :]
            return new_line, True

        # Patterns without a clean NAME="value" shape (raw AWS keys, PEM
        # headers, bearer tokens, etc.) — just stamp over the match itself.
        for name, pattern in _SECRET_PATTERNS:
            if name == pattern_name:
                new_line, count = pattern.subn("***REDACTED***", line)
                if count:
                    return new_line, True

        return line, False
