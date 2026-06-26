"""
GitHub Client
=============
Manages GitHub repository creation and configuration via the GitHub CLI (gh).
Falls back to direct API calls where possible.
"""

from __future__ import annotations

import json
import logging
import subprocess
from typing import List, Optional, Tuple

from src.config import Config
from src.models import ProjectAnalysis


class GitHubClient:
    """Creates and configures GitHub repositories using the GitHub CLI.

    Requires `gh` to be installed and authenticated.

    Args:
        config: Application configuration.
        logger: Logger instance.
    """

    def __init__(self, config: Config, logger: Optional[logging.Logger] = None) -> None:
        self.config = config
        self.logger = logger or logging.getLogger("portfolio_builder.github")

    def is_available(self) -> bool:
        """Check if GitHub CLI is installed and authenticated.

        Returns:
            True if gh is available and authenticated.
        """
        try:
            result = subprocess.run(
                ["gh", "auth", "status"],
                capture_output=True,
                text=True,
            )
            return result.returncode == 0
        except FileNotFoundError:
            return False

    def repo_exists(self, repo_name: str) -> bool:
        """Check whether a repository already exists on GitHub.

        Args:
            repo_name: Repository name (without owner prefix).

        Returns:
            True if the repository exists.
        """
        result = subprocess.run(
            ["gh", "repo", "view", f"{self.config.github.username}/{repo_name}"],
            capture_output=True,
            text=True,
        )
        return result.returncode == 0

    def create_repo(self, analysis: ProjectAnalysis) -> Tuple[bool, str]:
        """Create a GitHub repository for the given project.

        Args:
            analysis: Project analysis with metadata.

        Returns:
            Tuple of (success, github_url).
        """
        meta = analysis.metadata
        repo_name = meta.repo_name or analysis.name

        # Check if repo already exists
        if self.repo_exists(repo_name):
            url = f"https://github.com/{self.config.github.username}/{repo_name}"
            self.logger.info(f"Repository already exists: {repo_name}")
            return True, url

        visibility_flag = "--public" if self.config.github.visibility == "public" else "--private"

        cmd = [
            "gh", "repo", "create",
            f"{self.config.github.username}/{repo_name}",
            visibility_flag,
            "--description", meta.description[:350] if meta.description else f"{analysis.name} project",
        ]

        if meta.homepage:
            cmd += ["--homepage", meta.homepage]

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                check=True,
            )
            url = result.stdout.strip() or f"https://github.com/{self.config.github.username}/{repo_name}"
            self.logger.info(f"Created repository: {url}")

            # Update topics separately (gh repo create doesn't support --add-topic yet in all versions)
            if meta.topics:
                self._set_topics(repo_name, meta.topics)

            # Configure features
            self._configure_features(repo_name)

            return True, url
        except subprocess.CalledProcessError as e:
            self.logger.error(f"Failed to create repo {repo_name}: {e.stderr}")
            return False, ""

    def push_repository(self, project_path, repo_name: str, branch: str = "main") -> bool:
        """Push a local repository to GitHub using gh.

        Args:
            project_path: Local project directory path.
            repo_name: GitHub repository name.
            branch: Branch to push.

        Returns:
            True if push succeeded.
        """
        remote_url = f"https://github.com/{self.config.github.username}/{repo_name}.git"

        # Set remote
        result = subprocess.run(
            ["git", "remote", "get-url", "origin"],
            cwd=project_path,
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            subprocess.run(
                ["git", "remote", "add", "origin", remote_url],
                cwd=project_path,
                capture_output=True,
            )
        else:
            subprocess.run(
                ["git", "remote", "set-url", "origin", remote_url],
                cwd=project_path,
                capture_output=True,
            )

        # Push using gh (handles auth automatically)
        try:
            subprocess.run(
                ["git", "push", "-u", "origin", branch, "--force"],
                cwd=project_path,
                capture_output=True,
                text=True,
                check=True,
                env={**__import__("os").environ, "GIT_TERMINAL_PROMPT": "0"},
            )
            # Push tags
            subprocess.run(
                ["git", "push", "--tags"],
                cwd=project_path,
                capture_output=True,
            )
            return True
        except subprocess.CalledProcessError as e:
            self.logger.error(f"Push failed for {repo_name}: {e.stderr}")
            return False

    def _set_topics(self, repo_name: str, topics: List[str]) -> None:
        """Set repository topics via GitHub CLI.

        Args:
            repo_name: Repository name.
            topics: List of topic strings.
        """
        clean_topics = [
            t.lower().replace(" ", "-").replace(".", "")[:35]
            for t in topics
            if t
        ][:10]

        try:
            subprocess.run(
                ["gh", "repo", "edit",
                 f"{self.config.github.username}/{repo_name}",
                 "--add-topic", ",".join(clean_topics)],
                capture_output=True,
                text=True,
            )
        except Exception as e:
            self.logger.debug(f"Could not set topics: {e}")

    def _configure_features(self, repo_name: str) -> None:
        """Enable/disable repository features via GitHub CLI.

        Args:
            repo_name: Repository name.
        """
        full_name = f"{self.config.github.username}/{repo_name}"
        flags = []

        if self.config.github.enable_issues:
            flags += ["--enable-issues"]
        if self.config.github.enable_discussions:
            flags += ["--enable-discussions"]
        if self.config.github.enable_wiki:
            flags += ["--enable-wiki"]

        if flags:
            try:
                subprocess.run(
                    ["gh", "repo", "edit", full_name] + flags,
                    capture_output=True,
                    text=True,
                )
            except Exception as e:
                self.logger.debug(f"Could not configure features: {e}")
