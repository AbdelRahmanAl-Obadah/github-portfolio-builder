"""
Git Manager
===========
Handles local Git operations: init, add, commit, branch rename, and tagging.
"""

from __future__ import annotations

import logging
import subprocess
from pathlib import Path
from typing import List, Optional, Tuple

from src.config import Config


class GitManager:
    """Manages Git repository operations for a project directory.

    Args:
        config: Application configuration.
        logger: Logger instance.
    """

    def __init__(self, config: Config, logger: Optional[logging.Logger] = None) -> None:
        self.config = config
        self.logger = logger or logging.getLogger("portfolio_builder.git")

    def initialize(self, project_path: Path) -> List[str]:
        """Initialize or update a Git repository for a project.

        Performs: git init, git add -A, git commit, rename branch to main,
        and creates an initial v1.0.0 tag.

        Args:
            project_path: Path to the project directory.

        Returns:
            List of actions performed.
        """
        actions: List[str] = []

        # git init (idempotent)
        git_dir = project_path / ".git"
        if not git_dir.exists():
            self._run(["git", "init"], project_path)
            actions.append("git init")
        else:
            actions.append("git already initialized")

        # Set author if configured
        if self.config.git.author_name:
            self._run(
                ["git", "config", "user.name", self.config.git.author_name],
                project_path,
            )
        if self.config.git.author_email:
            self._run(
                ["git", "config", "user.email", self.config.git.author_email],
                project_path,
            )

        # Stage all files
        self._run(["git", "add", "-A"], project_path)
        actions.append("git add -A")

        # Check if there are changes to commit
        status_output = self._run_output(["git", "status", "--porcelain"], project_path)
        if not status_output.strip():
            actions.append("nothing to commit")
            return actions

        # Commit
        commit_msg = self.config.git.commit_message
        self._run(["git", "commit", "-m", commit_msg], project_path)
        actions.append(f"git commit: {commit_msg[:60]}")

        # Rename branch to main (may fail gracefully if already main)
        current_branch = self._run_output(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"], project_path
        ).strip()

        if current_branch and current_branch != self.config.github.default_branch:
            result = self._run_safe(
                ["git", "branch", "-M", self.config.github.default_branch],
                project_path,
            )
            if result:
                actions.append(f"branch renamed to {self.config.github.default_branch}")

        # Create initial tag
        tags = self._run_output(["git", "tag", "-l"], project_path).strip()
        if not tags:
            self._run_safe(["git", "tag", "-a", "v1.0.0", "-m", "Initial release"], project_path)
            actions.append("tag v1.0.0 created")

        return actions

    def get_remote_url(self, project_path: Path) -> Optional[str]:
        """Get the existing remote origin URL if set.

        Args:
            project_path: Project directory.

        Returns:
            Remote URL string or None.
        """
        output = self._run_output(
            ["git", "remote", "get-url", "origin"], project_path
        ).strip()
        return output if output else None

    def set_remote(self, project_path: Path, url: str) -> None:
        """Set or update the remote origin URL.

        Args:
            project_path: Project directory.
            url: Remote URL to set.
        """
        existing = self.get_remote_url(project_path)
        if existing:
            self._run_safe(["git", "remote", "set-url", "origin", url], project_path)
        else:
            self._run_safe(["git", "remote", "add", "origin", url], project_path)

    def push(self, project_path: Path, branch: str = "main", tags: bool = True) -> bool:
        """Push commits and optionally tags to remote.

        Args:
            project_path: Project directory.
            branch: Branch to push.
            tags: Whether to push tags.

        Returns:
            True if push succeeded.
        """
        result = self._run_safe(
            ["git", "push", "-u", "origin", branch], project_path
        )
        if not result:
            return False

        if tags:
            self._run_safe(["git", "push", "--tags"], project_path)

        return True

    # ------------------------------------------------------------------ #
    # Subprocess helpers                                                   #
    # ------------------------------------------------------------------ #

    def _run(self, cmd: List[str], cwd: Path) -> None:
        """Run a git command, raising on failure.

        Args:
            cmd: Command arguments.
            cwd: Working directory.

        Raises:
            subprocess.CalledProcessError: If command fails.
        """
        subprocess.run(
            cmd,
            cwd=cwd,
            check=True,
            capture_output=True,
            text=True,
        )

    def _run_safe(self, cmd: List[str], cwd: Path) -> bool:
        """Run a git command, returning success/failure without raising.

        Args:
            cmd: Command arguments.
            cwd: Working directory.

        Returns:
            True if command succeeded.
        """
        try:
            subprocess.run(
                cmd,
                cwd=cwd,
                check=True,
                capture_output=True,
                text=True,
            )
            return True
        except subprocess.CalledProcessError as e:
            self.logger.debug(f"Git command failed ({' '.join(cmd)}): {e.stderr}")
            return False

    def _run_output(self, cmd: List[str], cwd: Path) -> str:
        """Run a git command and return stdout.

        Args:
            cmd: Command arguments.
            cwd: Working directory.

        Returns:
            stdout string (empty string on failure).
        """
        try:
            result = subprocess.run(
                cmd,
                cwd=cwd,
                capture_output=True,
                text=True,
            )
            return result.stdout
        except Exception:
            return ""
