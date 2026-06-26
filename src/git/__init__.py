"""
Repository Preparer
===================
Generates missing repository files (LICENSE, .gitignore, CONTRIBUTING.md, etc.)
and cleans unwanted artifacts before pushing to GitHub.
"""

from __future__ import annotations

import logging
import re
import shutil
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from src.config import Config
from src.models import ProjectAnalysis


# ------------------------------------------------------------------ #
# License templates                                                    #
# ------------------------------------------------------------------ #

LICENSE_TEMPLATES = {
    "MIT": """\
MIT License

Copyright (c) {year} {author}

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
""",
    "Apache-2.0": """\
Apache License
Version 2.0, January 2004
http://www.apache.org/licenses/

Copyright {year} {author}

Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

    http://www.apache.org/licenses/LICENSE-2.0

Unless required by applicable law or agreed to in writing, software
distributed under the License is distributed on an "AS IS" BASIS,
WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
See the License for the specific language governing permissions and
limitations under the License.
""",
}

# ------------------------------------------------------------------ #
# .gitignore templates by language                                    #
# ------------------------------------------------------------------ #

GITIGNORE_TEMPLATES = {
    "Python": """\
# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
build/
dist/
*.egg-info/
.eggs/
*.egg
.env
.venv
venv/
env/
*.log
.pytest_cache/
.coverage
htmlcov/
.mypy_cache/
.ruff_cache/
""",
    "JavaScript": """\
# Node.js
node_modules/
npm-debug.log*
yarn-debug.log*
yarn-error.log*
.pnpm-debug.log*
.env
.env.local
.env.*.local
dist/
build/
.next/
.nuxt/
coverage/
*.log
.DS_Store
""",
    "TypeScript": """\
# TypeScript / Node.js
node_modules/
dist/
build/
.next/
.nuxt/
.env
.env.local
*.log
coverage/
.DS_Store
*.tsbuildinfo
""",
    "Go": """\
# Go
*.exe
*.exe~
*.dll
*.so
*.dylib
*.test
*.out
vendor/
go.sum
""",
    "Rust": """\
# Rust
/target/
Cargo.lock
*.pdb
""",
    "PHP": """\
# PHP / Laravel
/vendor/
/node_modules/
.env
.env.backup
.phpunit.result.cache
public/hot
public/storage
storage/*.key
*.log
""",
    "Java": """\
# Java
*.class
*.jar
*.war
*.ear
*.zip
*.tar.gz
*.rar
target/
build/
.gradle/
*.iml
.idea/
.DS_Store
""",
    "Swift": """\
# Swift / Xcode
.DS_Store
*.xcodeproj/xcuserdata/
*.xcworkspace/xcuserdata/
*.xcworkspace/contents.xcworkspacedata
xcuserdata/
DerivedData/
build/
Pods/
*.ipa
""",
    "Dart": """\
# Dart / Flutter
.dart_tool/
.flutter-plugins
.flutter-plugins-dependencies
.pub-cache/
.pub/
build/
*.iml
.idea/
""",
    "default": """\
# Build artifacts
build/
dist/
out/
target/

# Dependencies
node_modules/
vendor/

# Environment
.env
.env.local
*.log

# OS
.DS_Store
Thumbs.db

# IDE
.idea/
.vscode/
*.iml
""",
}


class RepositoryPreparer:
    """Prepares a project directory for GitHub by generating missing files
    and cleaning up artifacts.

    Args:
        config: Application configuration.
        logger: Logger instance.
    """

    def __init__(self, config: Config, logger: Optional[logging.Logger] = None) -> None:
        self.config = config
        self.logger = logger or logging.getLogger("portfolio_builder.preparer")

    def prepare(self, analysis: ProjectAnalysis) -> List[str]:
        """Run full preparation on a project directory.

        Generates missing files, cleans artifacts, and returns a list of
        actions taken.

        Args:
            analysis: Project analysis result.

        Returns:
            List of human-readable actions performed.
        """
        root = analysis.path
        actions: List[str] = []

        # Write generated README
        if analysis.generated_readme:
            readme_content = analysis.generated_readme
            if analysis.redacted_env_vars:
                readme_content = readme_content.rstrip() + "\n\n" + self._env_section(
                    analysis.redacted_env_vars
                )
            readme_path = root / "README.md"
            readme_path.write_text(readme_content, encoding="utf-8")
            actions.append("README.md written")

        # .env.example for any secrets that were redacted out of the code
        if analysis.redacted_env_vars:
            self._write_env_example(root, analysis.redacted_env_vars)
            actions.append(".env.example created (redacted secrets)")

        # LICENSE
        if not analysis.files.has_license:
            license_type = self.config.license.default
            self._write_license(root, license_type, self.config.github.username)
            analysis.files.has_license = True
            analysis.files.license_type = license_type
            actions.append(f"LICENSE created ({license_type})")

        # .gitignore
        if not analysis.files.has_gitignore:
            lang = analysis.tech_stack.primary_language
            self._write_gitignore(root, lang)
            actions.append(f".gitignore created ({lang})")

        # CHANGELOG.md
        if not analysis.files.has_changelog and analysis.generated_changelog:
            (root / "CHANGELOG.md").write_text(analysis.generated_changelog, encoding="utf-8")
            actions.append("CHANGELOG.md created")

        # CONTRIBUTING.md
        if not (root / "CONTRIBUTING.md").exists():
            self._write_contributing(root, analysis)
            actions.append("CONTRIBUTING.md created")

        # SECURITY.md
        if not (root / "SECURITY.md").exists():
            self._write_security(root, analysis)
            actions.append("SECURITY.md created")

        # CODE_OF_CONDUCT.md
        if not (root / "CODE_OF_CONDUCT.md").exists():
            self._write_code_of_conduct(root)
            actions.append("CODE_OF_CONDUCT.md created")

        # GitHub templates
        github_dir = root / ".github"
        github_dir.mkdir(exist_ok=True)

        if not (github_dir / "PULL_REQUEST_TEMPLATE.md").exists():
            self._write_pr_template(github_dir)
            actions.append(".github/PULL_REQUEST_TEMPLATE.md created")

        issue_dir = github_dir / "ISSUE_TEMPLATE"
        issue_dir.mkdir(exist_ok=True)
        if not list(issue_dir.iterdir()):
            self._write_issue_templates(issue_dir)
            actions.append(".github/ISSUE_TEMPLATE/ created")

        # Dependabot
        if not (github_dir / "dependabot.yml").exists():
            self._write_dependabot(github_dir, analysis)
            actions.append(".github/dependabot.yml created")

        # Clean artifacts
        if self.config.cleaning.enabled:
            cleaned = self._clean_artifacts(root)
            if cleaned:
                actions.append(f"Cleaned {len(cleaned)} artifact(s)")

        return actions

    # ------------------------------------------------------------------ #
    # File writers                                                         #
    # ------------------------------------------------------------------ #

    @staticmethod
    def _env_section(redacted_env_vars: dict) -> str:
        """Build a README section documenting redacted secrets and how to
        supply them locally via a `.env` file.

        Args:
            redacted_env_vars: Mapping of {ENV_VAR_NAME: secret type that was found}.
        """
        rows = "\n".join(
            f"| `{name}` | {kind} |" for name, kind in sorted(redacted_env_vars.items())
        )
        return f"""\
## 🔐 Environment Variables

This repository originally contained hard-coded secrets. They were
automatically detected and **replaced with placeholders** before upload —
nothing sensitive was pushed to GitHub.

| Variable | Type detected |
|----------|---------------|
{rows}

### How to run this project

1. Copy the example env file:
   ```bash
   cp .env.example .env
   ```
2. Open `.env` and fill in your own real values for the variables above.
3. Make sure your code reads them from the environment (e.g. `os.environ["{next(iter(redacted_env_vars))}"]` in Python, or `process.env.{next(iter(redacted_env_vars))}` in Node) instead of the hard-coded values that were removed.
4. `.env` is already git-ignored — never commit your real secrets.
"""

    @staticmethod
    def _write_env_example(root: Path, redacted_env_vars: dict) -> None:
        lines = ["# Auto-generated — fill in your real values, then copy to .env\n"]
        for name in sorted(redacted_env_vars):
            lines.append(f"{name}=\n")
        (root / ".env.example").write_text("".join(lines), encoding="utf-8")

    def _write_license(self, root: Path, license_type: str, author: str) -> None:
        template = LICENSE_TEMPLATES.get(license_type, LICENSE_TEMPLATES["MIT"])
        content = template.format(year=datetime.now().year, author=author)
        (root / "LICENSE").write_text(content, encoding="utf-8")

    def _write_gitignore(self, root: Path, language: str) -> None:
        template = GITIGNORE_TEMPLATES.get(language, GITIGNORE_TEMPLATES["default"])
        (root / ".gitignore").write_text(template, encoding="utf-8")

    def _write_contributing(self, root: Path, analysis: ProjectAnalysis) -> None:
        content = f"""\
# Contributing to {analysis.name}

Thank you for your interest in contributing! Here's how to get started.

## Getting Started

1. Fork the repository
2. Create a feature branch: `git checkout -b feature/your-feature-name`
3. Make your changes and add tests where appropriate
4. Commit with a clear message: `git commit -m "feat: add amazing feature"`
5. Push to your fork: `git push origin feature/your-feature-name`
6. Open a Pull Request

## Code Style

- Follow the conventions already used in the codebase
- Write clear commit messages following [Conventional Commits](https://conventionalcommits.org)
- Add tests for new functionality

## Reporting Issues

Please use the GitHub Issues tracker. Include:
- A clear description of the problem
- Steps to reproduce
- Expected vs actual behavior
- Your environment ({analysis.tech_stack.primary_language} version, OS)

## Pull Request Guidelines

- Keep PRs focused — one feature or fix per PR
- Update documentation if needed
- Ensure all tests pass before submitting

## Code of Conduct

Please read and follow our [Code of Conduct](CODE_OF_CONDUCT.md).
"""
        (root / "CONTRIBUTING.md").write_text(content, encoding="utf-8")

    def _write_security(self, root: Path, analysis: ProjectAnalysis) -> None:
        content = f"""\
# Security Policy

## Supported Versions

| Version | Supported |
|---------|-----------|
| latest  | ✅        |

## Reporting a Vulnerability

If you discover a security vulnerability in {analysis.name}, please do **not** open a public issue.

Instead, please email the maintainer directly or use GitHub's private vulnerability reporting feature.

You can expect:
- Acknowledgment within 48 hours
- A fix or mitigation plan within 7 days for critical issues
- Credit in the release notes (if desired)

Thank you for helping keep this project secure.
"""
        (root / "SECURITY.md").write_text(content, encoding="utf-8")

    @staticmethod
    def _write_code_of_conduct(root: Path) -> None:
        content = """\
# Contributor Covenant Code of Conduct

## Our Pledge

We pledge to make participation in our project a harassment-free experience for everyone,
regardless of age, body size, disability, ethnicity, gender identity and expression,
level of experience, nationality, personal appearance, race, religion, or sexual identity and orientation.

## Our Standards

**Positive behavior includes:**
- Using welcoming and inclusive language
- Respecting differing viewpoints and experiences
- Gracefully accepting constructive criticism
- Focusing on what is best for the community

**Unacceptable behavior includes:**
- Harassment, insults, or derogatory comments
- Personal or political attacks
- Publishing others' private information without permission
- Other conduct which could reasonably be considered inappropriate

## Enforcement

Instances of abusive behavior may be reported to the project maintainer.
All complaints will be reviewed and investigated.

This Code of Conduct is adapted from the [Contributor Covenant](https://www.contributor-covenant.org), version 2.1.
"""
        (root / "CODE_OF_CONDUCT.md").write_text(content, encoding="utf-8")

    @staticmethod
    def _write_pr_template(github_dir: Path) -> None:
        content = """\
## Description

<!-- What does this PR do? Why is it needed? -->

## Type of Change

- [ ] 🐛 Bug fix
- [ ] ✨ New feature
- [ ] 🔧 Refactor
- [ ] 📚 Documentation
- [ ] ⚙️ CI/CD or tooling

## Testing

- [ ] I have added/updated tests
- [ ] All existing tests pass

## Checklist

- [ ] Code follows the project style guide
- [ ] I have self-reviewed my code
- [ ] I have commented on complex sections
- [ ] Documentation has been updated
"""
        (github_dir / "PULL_REQUEST_TEMPLATE.md").write_text(content, encoding="utf-8")

    @staticmethod
    def _write_issue_templates(issue_dir: Path) -> None:
        bug_template = """\
---
name: Bug Report
about: Report a bug to help us improve
labels: bug
---

## Bug Description

<!-- Clear description of the bug -->

## Steps to Reproduce

1. 
2. 
3. 

## Expected Behavior

## Actual Behavior

## Environment

- OS: 
- Version: 

## Additional Context
"""
        feature_template = """\
---
name: Feature Request
about: Suggest an idea for this project
labels: enhancement
---

## Feature Description

<!-- What should this feature do? -->

## Motivation

<!-- Why is this feature needed? What problem does it solve? -->

## Proposed Solution

## Alternatives Considered
"""
        (issue_dir / "bug_report.md").write_text(bug_template, encoding="utf-8")
        (issue_dir / "feature_request.md").write_text(feature_template, encoding="utf-8")

    @staticmethod
    def _write_dependabot(github_dir: Path, analysis: ProjectAnalysis) -> None:
        lang = analysis.tech_stack.primary_language
        pm = analysis.tech_stack.package_manager

        ecosystem_map = {
            "npm": "npm",
            "yarn": "npm",
            "pnpm": "npm",
            "pip": "pip",
            "poetry": "pip",
            "cargo": "cargo",
            "maven": "maven",
            "gradle": "gradle",
            "composer": "composer",
            "go modules": "gomod",
        }

        ecosystem = ecosystem_map.get(pm.lower() if pm else "", "")
        if not ecosystem:
            return

        content = f"""\
version: 2
updates:
  - package-ecosystem: "{ecosystem}"
    directory: "/"
    schedule:
      interval: "weekly"
    open-pull-requests-limit: 5
    labels:
      - "dependencies"
"""
        (github_dir / "dependabot.yml").write_text(content, encoding="utf-8")

    # ------------------------------------------------------------------ #
    # Cleaning                                                             #
    # ------------------------------------------------------------------ #

    def _clean_artifacts(self, root: Path) -> List[str]:
        """Remove build artifacts and temporary files.

        Args:
            root: Project root directory.

        Returns:
            List of removed paths.
        """
        removed: List[str] = []
        for pattern in self.config.cleaning.patterns:
            if "*" in pattern:
                for match in root.rglob(pattern):
                    try:
                        match.unlink()
                        removed.append(str(match.relative_to(root)))
                    except Exception as e:
                        self.logger.debug(f"Could not remove {match}: {e}")
            else:
                target = root / pattern
                if target.exists():
                    try:
                        if target.is_dir():
                            shutil.rmtree(target)
                        else:
                            target.unlink()
                        removed.append(pattern)
                    except Exception as e:
                        self.logger.debug(f"Could not remove {target}: {e}")

        return removed
