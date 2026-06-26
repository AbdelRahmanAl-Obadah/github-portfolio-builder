"""
Project Analyzer
================
Scans a project directory and extracts metadata about its tech stack,
files, structure, and source code samples for AI processing.
"""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import yaml

from src.models import ProjectAnalysis, ProjectFiles, TechStack


# Extension → language mapping
LANG_MAP: Dict[str, str] = {
    ".py": "Python",
    ".js": "JavaScript",
    ".ts": "TypeScript",
    ".jsx": "JavaScript",
    ".tsx": "TypeScript",
    ".go": "Go",
    ".rs": "Rust",
    ".rb": "Ruby",
    ".php": "PHP",
    ".java": "Java",
    ".kt": "Kotlin",
    ".swift": "Swift",
    ".cs": "C#",
    ".cpp": "C++",
    ".c": "C",
    ".h": "C/C++",
    ".dart": "Dart",
    ".vue": "Vue",
    ".svelte": "Svelte",
    ".html": "HTML",
    ".css": "CSS",
    ".scss": "SCSS",
    ".sass": "Sass",
    ".sh": "Shell",
    ".bash": "Bash",
    ".zsh": "Zsh",
    ".r": "R",
    ".scala": "Scala",
    ".ex": "Elixir",
    ".exs": "Elixir",
    ".clj": "Clojure",
    ".hs": "Haskell",
    ".ml": "OCaml",
    ".lua": "Lua",
}

# Directories to skip when walking project
SKIP_DIRS = {
    "node_modules", "vendor", ".git", "dist", "build",
    ".cache", "__pycache__", "coverage", ".next", ".nuxt",
    ".venv", "venv", "env", ".env", "target", "out",
    ".gradle", ".idea", ".vscode", "Pods",
}

# Screenshot/image directories
IMAGE_DIRS = {"screenshots", "images", "assets", "docs", "media", "img"}
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"}


class ProjectAnalyzer:
    """Analyzes a project directory to extract tech stack and metadata.

    Args:
        logger: Logger instance.
    """

    def __init__(self, logger: Optional[logging.Logger] = None) -> None:
        self.logger = logger or logging.getLogger("portfolio_builder.analyzer")

    def analyze(self, project_path: Path) -> ProjectAnalysis:
        """Run full analysis on a project directory.

        Args:
            project_path: Root directory of the project.

        Returns:
            Complete ProjectAnalysis result.
        """
        self.logger.debug(f"Analyzing: {project_path.name}")
        analysis = ProjectAnalysis(path=project_path, name=project_path.name)

        try:
            analysis.files = self._scan_files(project_path)
            analysis.tech_stack = self._detect_tech_stack(project_path, analysis.files)
            analysis.metadata.repo_name = self._sanitize_repo_name(project_path.name)
        except Exception as e:
            self.logger.error(f"Analysis error for {project_path.name}: {e}")
            analysis.analysis_errors.append(str(e))

        return analysis

    # ------------------------------------------------------------------ #
    # File scanning                                                        #
    # ------------------------------------------------------------------ #

    def _scan_files(self, root: Path) -> ProjectFiles:
        """Scan project directory and collect file inventory.

        Args:
            root: Project root directory.

        Returns:
            Populated ProjectFiles instance.
        """
        pf = ProjectFiles()

        # Check important root-level files
        readme_path = self._find_case_insensitive(root, "README.md") or \
                      self._find_case_insensitive(root, "README.rst") or \
                      self._find_case_insensitive(root, "README")
        if readme_path:
            pf.has_readme = True
            pf.readme_content = self._safe_read(readme_path, max_chars=4000)

        license_path = self._find_case_insensitive(root, "LICENSE") or \
                       self._find_case_insensitive(root, "LICENSE.md") or \
                       self._find_case_insensitive(root, "LICENSE.txt")
        if license_path:
            pf.has_license = True
            pf.license_content = self._safe_read(license_path, max_chars=500)
            pf.license_type = self._detect_license_type(pf.license_content)

        if (root / ".gitignore").exists():
            pf.has_gitignore = True

        if (root / "Dockerfile").exists() or (root / "dockerfile").exists():
            pf.has_dockerfile = True

        if (root / "docker-compose.yml").exists() or (root / "docker-compose.yaml").exists():
            pf.has_docker_compose = True

        if (root / "Makefile").exists():
            pf.has_makefile = True

        if (root / "CHANGELOG.md").exists() or (root / "CHANGELOG").exists():
            pf.has_changelog = True

        # Config files
        config_files = [
            "package.json", "composer.json", "Cargo.toml", "requirements.txt",
            "pyproject.toml", "pubspec.yaml", "Podfile", "build.gradle",
            "go.mod", "pom.xml", "Gemfile", "mix.exs", "build.sbt",
            "CMakeLists.txt", ".env.example", "tsconfig.json",
        ]
        for cf in config_files:
            if (root / cf).exists():
                pf.config_files.append(cf)

        # Screenshots
        pf.screenshot_paths = self._find_screenshots(root)

        # Source code samples
        pf.source_samples = self._collect_source_samples(root)

        # Folder tree
        pf.folder_tree = self._build_folder_tree(root)

        return pf

    def _find_case_insensitive(self, directory: Path, filename: str) -> Optional[Path]:
        """Find a file in a directory, case-insensitively.

        Args:
            directory: Directory to search.
            filename: Target filename.

        Returns:
            Path if found, else None.
        """
        target = filename.lower()
        try:
            for p in directory.iterdir():
                if p.is_file() and p.name.lower() == target:
                    return p
        except PermissionError:
            pass
        return None

    def _safe_read(self, path: Path, max_chars: int = 2000) -> str:
        """Read file content safely with length limit.

        Args:
            path: File to read.
            max_chars: Maximum characters to return.

        Returns:
            File content string, truncated if necessary.
        """
        try:
            content = path.read_text(encoding="utf-8", errors="replace")
            return content[:max_chars]
        except Exception:
            return ""

    def _find_screenshots(self, root: Path) -> List[Path]:
        """Find screenshot/image files in common directories.

        Args:
            root: Project root directory.

        Returns:
            List of image file paths.
        """
        images: List[Path] = []
        for dir_name in IMAGE_DIRS:
            img_dir = root / dir_name
            if img_dir.is_dir():
                for img in img_dir.rglob("*"):
                    if img.suffix.lower() in IMAGE_EXTS:
                        images.append(img)
        return images[:10]  # Cap at 10 images

    def _collect_source_samples(self, root: Path, max_files: int = 8) -> Dict[str, str]:
        """Collect representative source code samples for AI analysis.

        Prefers entry-point files (main, index, app) and limits total size.

        Args:
            root: Project root directory.
            max_files: Maximum number of source files to sample.

        Returns:
            Dict mapping relative file path to content snippet.
        """
        samples: Dict[str, str] = []
        priority_names = {"main", "index", "app", "server", "cli", "core", "api"}
        all_files: List[Path] = []

        for p in root.rglob("*"):
            if p.is_file() and p.suffix in LANG_MAP:
                skip = False
                for part in p.parts:
                    if part in SKIP_DIRS:
                        skip = True
                        break
                if not skip:
                    all_files.append(p)

        # Sort: priority names first
        def sort_key(p: Path) -> int:
            stem = p.stem.lower()
            return 0 if any(n in stem for n in priority_names) else 1

        all_files.sort(key=sort_key)

        result: Dict[str, str] = {}
        for file_path in all_files[:max_files]:
            rel = str(file_path.relative_to(root))
            content = self._safe_read(file_path, max_chars=1200)
            if content.strip():
                result[rel] = content

        return result

    def _build_folder_tree(self, root: Path, max_depth: int = 3) -> str:
        """Build a text representation of the folder structure.

        Args:
            root: Project root directory.
            max_depth: Maximum depth to traverse.

        Returns:
            ASCII folder tree string.
        """
        lines: List[str] = [root.name + "/"]

        def _recurse(directory: Path, prefix: str, depth: int) -> None:
            if depth > max_depth:
                return
            try:
                entries = sorted(
                    [e for e in directory.iterdir() if e.name not in SKIP_DIRS and not e.name.startswith(".")],
                    key=lambda e: (not e.is_dir(), e.name.lower()),
                )
            except PermissionError:
                return

            for i, entry in enumerate(entries[:20]):
                connector = "└── " if i == len(entries) - 1 else "├── "
                lines.append(prefix + connector + entry.name + ("/" if entry.is_dir() else ""))
                if entry.is_dir():
                    extension = "    " if i == len(entries) - 1 else "│   "
                    _recurse(entry, prefix + extension, depth + 1)

        _recurse(root, "", 1)
        return "\n".join(lines)

    # ------------------------------------------------------------------ #
    # Tech stack detection                                                 #
    # ------------------------------------------------------------------ #

    def _detect_tech_stack(self, root: Path, files: ProjectFiles) -> TechStack:
        """Detect programming languages, frameworks, and tools.

        Args:
            root: Project root directory.
            files: Pre-scanned ProjectFiles data.

        Returns:
            Populated TechStack instance.
        """
        ts = TechStack()

        ts.has_docker = files.has_dockerfile or files.has_docker_compose

        # Language detection from extensions
        lang_counts: Dict[str, int] = {}
        for p in root.rglob("*"):
            if p.is_file() and p.suffix in LANG_MAP:
                skip = any(part in SKIP_DIRS for part in p.parts)
                if not skip:
                    lang = LANG_MAP[p.suffix]
                    lang_counts[lang] = lang_counts.get(lang, 0) + 1

        ts.languages = sorted(lang_counts, key=lang_counts.get, reverse=True)
        ts.primary_language = ts.languages[0] if ts.languages else "Unknown"

        # Framework detection
        ts.frameworks, ts.backend, ts.frontend = self._detect_frameworks(root, files)

        # Build system / package manager
        ts.build_system, ts.package_manager = self._detect_build_tools(root, files)

        # Database
        ts.databases = self._detect_databases(root, files)

        # Testing
        ts.testing = self._detect_testing(root, files)

        # CI/CD
        ts.has_ci, ts.ci_providers = self._detect_ci(root)

        return ts

    def _detect_frameworks(
        self, root: Path, files: ProjectFiles
    ) -> Tuple[List[str], List[str], List[str]]:
        """Detect frameworks from config files and source code.

        Returns:
            Tuple of (all_frameworks, backend_frameworks, frontend_frameworks).
        """
        frameworks: List[str] = []
        backend: List[str] = []
        frontend: List[str] = []

        # Node.js / JavaScript
        if "package.json" in files.config_files:
            pkg = self._parse_json(root / "package.json")
            if pkg:
                deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
                js_frameworks = {
                    "react": ("React", "frontend"),
                    "next": ("Next.js", "frontend"),
                    "vue": ("Vue.js", "frontend"),
                    "nuxt": ("Nuxt.js", "frontend"),
                    "angular": ("Angular", "frontend"),
                    "svelte": ("Svelte", "frontend"),
                    "express": ("Express.js", "backend"),
                    "fastify": ("Fastify", "backend"),
                    "nestjs": ("NestJS", "backend"),
                    "koa": ("Koa", "backend"),
                    "electron": ("Electron", "frontend"),
                    "gatsby": ("Gatsby", "frontend"),
                    "remix": ("Remix", "frontend"),
                }
                for key, (name, category) in js_frameworks.items():
                    if any(key in d.lower() for d in deps):
                        frameworks.append(name)
                        if category == "frontend":
                            frontend.append(name)
                        else:
                            backend.append(name)

        # Python
        if "requirements.txt" in files.config_files or "pyproject.toml" in files.config_files:
            py_content = ""
            req_path = root / "requirements.txt"
            pyr_path = root / "pyproject.toml"
            if req_path.exists():
                py_content += self._safe_read(req_path)
            if pyr_path.exists():
                py_content += self._safe_read(pyr_path)
            py_frameworks = {
                "django": ("Django", "backend"),
                "flask": ("Flask", "backend"),
                "fastapi": ("FastAPI", "backend"),
                "tornado": ("Tornado", "backend"),
                "aiohttp": ("aiohttp", "backend"),
                "streamlit": ("Streamlit", "frontend"),
                "gradio": ("Gradio", "frontend"),
                "celery": ("Celery", "backend"),
                "sqlalchemy": ("SQLAlchemy", "backend"),
            }
            for key, (name, category) in py_frameworks.items():
                if key.lower() in py_content.lower():
                    frameworks.append(name)
                    if category == "frontend":
                        frontend.append(name)
                    else:
                        backend.append(name)

        # PHP / Laravel
        if "composer.json" in files.config_files:
            composer = self._parse_json(root / "composer.json")
            if composer:
                deps = {**composer.get("require", {}), **composer.get("require-dev", {})}
                if "laravel/framework" in deps:
                    frameworks.append("Laravel")
                    backend.append("Laravel")
                if "symfony/symfony" in deps or any("symfony" in d for d in deps):
                    frameworks.append("Symfony")
                    backend.append("Symfony")

        # Flutter / Dart
        if "pubspec.yaml" in files.config_files:
            frameworks.append("Flutter")
            frontend.append("Flutter")

        # Swift / iOS
        if "Podfile" in files.config_files:
            backend.append("CocoaPods")

        # Java / Spring
        if "pom.xml" in files.config_files or "build.gradle" in files.config_files:
            content = ""
            pom = root / "pom.xml"
            gradle = root / "build.gradle"
            if pom.exists():
                content += self._safe_read(pom)
            if gradle.exists():
                content += self._safe_read(gradle)
            if "spring" in content.lower():
                frameworks.append("Spring Boot")
                backend.append("Spring Boot")

        # Rust / Cargo
        if "Cargo.toml" in files.config_files:
            cargo = self._parse_toml_basic(root / "Cargo.toml")
            if cargo:
                deps_str = str(cargo.get("dependencies", {})).lower()
                if "actix" in deps_str:
                    frameworks.append("Actix-web")
                    backend.append("Actix-web")
                if "axum" in deps_str:
                    frameworks.append("Axum")
                    backend.append("Axum")
                if "rocket" in deps_str:
                    frameworks.append("Rocket")
                    backend.append("Rocket")

        return list(dict.fromkeys(frameworks)), list(dict.fromkeys(backend)), list(dict.fromkeys(frontend))

    def _detect_build_tools(self, root: Path, files: ProjectFiles) -> Tuple[str, str]:
        """Detect build system and package manager.

        Returns:
            Tuple of (build_system, package_manager).
        """
        build_system = ""
        package_manager = ""

        if "package.json" in files.config_files:
            if (root / "yarn.lock").exists():
                package_manager = "Yarn"
            elif (root / "pnpm-lock.yaml").exists():
                package_manager = "pnpm"
            else:
                package_manager = "npm"

        if "pyproject.toml" in files.config_files:
            content = self._safe_read(root / "pyproject.toml")
            if "poetry" in content.lower():
                package_manager = "Poetry"
            elif "hatch" in content.lower():
                package_manager = "Hatch"
            else:
                package_manager = "pip"
        elif "requirements.txt" in files.config_files:
            package_manager = package_manager or "pip"

        if "Cargo.toml" in files.config_files:
            package_manager = "Cargo"
            build_system = "Cargo"

        if "build.gradle" in files.config_files:
            build_system = "Gradle"
            package_manager = package_manager or "Gradle"

        if "pom.xml" in files.config_files:
            build_system = "Maven"
            package_manager = package_manager or "Maven"

        if "composer.json" in files.config_files:
            package_manager = "Composer"

        if "Makefile" in [f.name for f in [root / "Makefile"]]:
            build_system = build_system or "Make"

        if "go.mod" in files.config_files:
            package_manager = "Go Modules"
            build_system = build_system or "Go"

        return build_system, package_manager

    def _detect_databases(self, root: Path, files: ProjectFiles) -> List[str]:
        """Detect database usage from dependencies and config files.

        Args:
            root: Project root.
            files: Scanned files info.

        Returns:
            List of detected databases.
        """
        databases: List[str] = []
        content = " ".join(files.source_samples.values()).lower()

        # Add requirements / package content
        for cf in files.config_files:
            try:
                content += (root / cf).read_text(encoding="utf-8", errors="replace").lower()
            except Exception:
                pass

        db_keywords = {
            "postgresql": "PostgreSQL",
            "postgres": "PostgreSQL",
            "psycopg": "PostgreSQL",
            "mysql": "MySQL",
            "sqlite": "SQLite",
            "sqlite3": "SQLite",
            "mongodb": "MongoDB",
            "mongoose": "MongoDB",
            "redis": "Redis",
            "firestore": "Firestore",
            "firebase": "Firebase",
            "supabase": "Supabase",
            "dynamodb": "DynamoDB",
            "cassandra": "Cassandra",
            "elasticsearch": "Elasticsearch",
            "prisma": "Prisma (ORM)",
            "sequelize": "Sequelize (ORM)",
            "typeorm": "TypeORM",
            "hibernate": "Hibernate",
            "sqlalchemy": "SQLAlchemy (ORM)",
        }

        for keyword, name in db_keywords.items():
            if keyword in content and name not in databases:
                databases.append(name)

        return databases

    def _detect_testing(self, root: Path, files: ProjectFiles) -> List[str]:
        """Detect testing frameworks.

        Args:
            root: Project root.
            files: Scanned files info.

        Returns:
            List of detected testing frameworks.
        """
        testing: List[str] = []
        content = " ".join(files.source_samples.values()).lower()

        for cf in files.config_files:
            try:
                content += (root / cf).read_text(encoding="utf-8", errors="replace").lower()
            except Exception:
                pass

        test_frameworks = {
            "jest": "Jest",
            "vitest": "Vitest",
            "mocha": "Mocha",
            "cypress": "Cypress",
            "playwright": "Playwright",
            "pytest": "pytest",
            "unittest": "unittest",
            "phpunit": "PHPUnit",
            "rspec": "RSpec",
            "junit": "JUnit",
            "testify": "Testify",
            "cargo test": "Cargo Test",
            "xctest": "XCTest",
        }

        for keyword, name in test_frameworks.items():
            if keyword in content and name not in testing:
                testing.append(name)

        # Check for test directories
        test_dirs = ["tests", "test", "__tests__", "spec"]
        for td in test_dirs:
            if (root / td).is_dir() and not testing:
                testing.append("Custom Tests")
                break

        return testing

    def _detect_ci(self, root: Path) -> Tuple[bool, List[str]]:
        """Detect CI/CD configuration.

        Args:
            root: Project root.

        Returns:
            Tuple of (has_ci, list_of_providers).
        """
        providers: List[str] = []
        gh_workflows = root / ".github" / "workflows"
        if gh_workflows.is_dir():
            providers.append("GitHub Actions")

        if (root / ".travis.yml").exists():
            providers.append("Travis CI")
        if (root / "Jenkinsfile").exists():
            providers.append("Jenkins")
        if (root / ".circleci").is_dir():
            providers.append("CircleCI")
        if (root / ".gitlab-ci.yml").exists():
            providers.append("GitLab CI")
        if (root / "bitbucket-pipelines.yml").exists():
            providers.append("Bitbucket Pipelines")
        if (root / "Procfile").exists():
            providers.append("Heroku")

        return bool(providers), providers

    # ------------------------------------------------------------------ #
    # License detection                                                    #
    # ------------------------------------------------------------------ #

    def _detect_license_type(self, content: str) -> str:
        """Identify license type from license file content.

        Args:
            content: License file content.

        Returns:
            License identifier string.
        """
        content_upper = content.upper()
        if "MIT LICENSE" in content_upper or "MIT " in content_upper:
            return "MIT"
        if "APACHE LICENSE" in content_upper:
            return "Apache-2.0"
        if "GNU GENERAL PUBLIC LICENSE" in content_upper:
            if "VERSION 3" in content_upper:
                return "GPL-3.0"
            return "GPL-2.0"
        if "BSD 2-CLAUSE" in content_upper:
            return "BSD-2-Clause"
        if "BSD 3-CLAUSE" in content_upper:
            return "BSD-3-Clause"
        if "MOZILLA PUBLIC LICENSE" in content_upper:
            return "MPL-2.0"
        if "ISC LICENSE" in content_upper or "ISC " in content_upper:
            return "ISC"
        if "UNLICENSE" in content_upper:
            return "Unlicense"
        return "Custom"

    # ------------------------------------------------------------------ #
    # Helpers                                                              #
    # ------------------------------------------------------------------ #

    @staticmethod
    def _sanitize_repo_name(name: str) -> str:
        """Convert a folder name to a valid GitHub repository name.

        Args:
            name: Raw folder name.

        Returns:
            Sanitized repository name.
        """
        name = re.sub(r"[^a-zA-Z0-9._-]", "-", name)
        name = re.sub(r"-+", "-", name)
        return name.strip("-")

    @staticmethod
    def _parse_json(path: Path) -> Optional[dict]:
        """Parse a JSON file safely.

        Args:
            path: Path to JSON file.

        Returns:
            Parsed dict or None on failure.
        """
        try:
            return json.loads(path.read_text(encoding="utf-8", errors="replace"))
        except Exception:
            return None

    @staticmethod
    def _parse_toml_basic(path: Path) -> Optional[dict]:
        """Parse a TOML file using yaml-compatible approach.

        Args:
            path: Path to TOML file.

        Returns:
            Parsed dict or None on failure.
        """
        try:
            import tomllib
        except ImportError:
            try:
                import tomli as tomllib  # type: ignore
            except ImportError:
                return None
        try:
            return tomllib.loads(path.read_text(encoding="utf-8", errors="replace"))
        except Exception:
            return None
