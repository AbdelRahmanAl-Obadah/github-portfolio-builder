"""
Data models for project analysis results and pipeline state.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional


class UploadStatus(str, Enum):
    """Status of a project's GitHub upload."""

    PENDING = "pending"
    ANALYZING = "analyzing"
    GENERATING = "generating"
    PREPARING = "preparing"
    UPLOADING = "uploading"
    SKIPPED = "skipped"
    SUCCESS = "success"
    FAILED = "failed"


@dataclass
class ProjectMetadata:
    """GitHub metadata for a repository."""

    repo_name: str = ""
    description: str = ""
    topics: List[str] = field(default_factory=list)
    homepage: str = ""
    seo_summary: str = ""


@dataclass
class TechStack:
    """Detected technology stack of a project."""

    languages: List[str] = field(default_factory=list)
    primary_language: str = ""
    frameworks: List[str] = field(default_factory=list)
    backend: List[str] = field(default_factory=list)
    frontend: List[str] = field(default_factory=list)
    databases: List[str] = field(default_factory=list)
    build_system: str = ""
    package_manager: str = ""
    testing: List[str] = field(default_factory=list)
    has_docker: bool = False
    has_ci: bool = False
    ci_providers: List[str] = field(default_factory=list)


@dataclass
class ProjectFiles:
    """Inventory of important files found in the project."""

    has_readme: bool = False
    has_license: bool = False
    has_gitignore: bool = False
    has_dockerfile: bool = False
    has_docker_compose: bool = False
    has_makefile: bool = False
    has_changelog: bool = False
    readme_content: str = ""
    license_content: str = ""
    license_type: str = ""
    config_files: List[str] = field(default_factory=list)
    screenshot_paths: List[Path] = field(default_factory=list)
    source_samples: Dict[str, str] = field(default_factory=dict)  # filename -> content
    folder_tree: str = ""


@dataclass
class ProjectAnalysis:
    """Complete analysis result for a single project."""

    path: Path = field(default_factory=Path)
    name: str = ""
    tech_stack: TechStack = field(default_factory=TechStack)
    files: ProjectFiles = field(default_factory=ProjectFiles)
    metadata: ProjectMetadata = field(default_factory=ProjectMetadata)
    ai_summary: str = ""
    inferred_purpose: str = ""
    generated_readme: str = ""
    generated_changelog: str = ""
    analysis_errors: List[str] = field(default_factory=list)
    redacted_env_vars: Dict[str, str] = field(default_factory=dict)  # VAR_NAME -> secret type


@dataclass
class ProcessingResult:
    """Result of processing a single project through the full pipeline."""

    project_name: str = ""
    project_path: Path = field(default_factory=Path)
    status: UploadStatus = UploadStatus.PENDING
    success: bool = False
    github_url: str = ""
    repo_name: str = ""
    primary_language: str = ""
    framework: str = ""
    readme_generated: bool = False
    license_added: bool = False
    upload_skipped: bool = False
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    elapsed_seconds: float = 0.0
    ai_summary: str = ""
    secret_count: int = 0
    secrets_redacted: List[str] = field(default_factory=list)  # env var names
