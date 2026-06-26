"""
State Manager
=============
Persists pipeline progress to disk so interrupted runs can be resumed
without re-uploading already-completed repositories.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Dict, Optional

from src.models import ProcessingResult, UploadStatus


class StateManager:
    """Tracks and persists pipeline processing state.

    State is saved to a JSON file alongside the log, keyed by project name.

    Args:
        state_file: Path to the JSON state file.
        logger: Logger instance.
    """

    def __init__(
        self,
        state_file: Path,
        logger: Optional[logging.Logger] = None,
    ) -> None:
        self.state_file = state_file
        self.logger = logger or logging.getLogger("portfolio_builder.state")
        self._state: Dict[str, dict] = self._load()

    def is_completed(self, project_name: str) -> bool:
        """Check if a project has already been successfully processed.

        Args:
            project_name: Project name to check.

        Returns:
            True if the project was previously completed successfully.
        """
        entry = self._state.get(project_name)
        if not entry:
            return False
        return entry.get("status") == UploadStatus.SUCCESS.value

    def get_github_url(self, project_name: str) -> Optional[str]:
        """Get the cached GitHub URL for a project.

        Args:
            project_name: Project name.

        Returns:
            GitHub URL string or None.
        """
        return self._state.get(project_name, {}).get("github_url")

    def save_result(self, result: ProcessingResult) -> None:
        """Persist a processing result to state.

        Args:
            result: Processing result to save.
        """
        self._state[result.project_name] = {
            "status": result.status.value,
            "github_url": result.github_url,
            "repo_name": result.repo_name,
            "primary_language": result.primary_language,
            "errors": result.errors,
        }
        self._persist()

    def clear(self, project_name: Optional[str] = None) -> None:
        """Clear state for a project or all projects.

        Args:
            project_name: If provided, clear only this project. Otherwise clear all.
        """
        if project_name:
            self._state.pop(project_name, None)
        else:
            self._state = {}
        self._persist()

    # ------------------------------------------------------------------ #
    # Internal                                                             #
    # ------------------------------------------------------------------ #

    def _load(self) -> Dict[str, dict]:
        """Load state from disk.

        Returns:
            State dictionary.
        """
        if self.state_file.exists():
            try:
                return json.loads(self.state_file.read_text(encoding="utf-8"))
            except Exception as e:
                self.logger.warning(f"Could not load state file: {e}")
        return {}

    def _persist(self) -> None:
        """Write current state to disk."""
        try:
            self.state_file.parent.mkdir(parents=True, exist_ok=True)
            self.state_file.write_text(
                json.dumps(self._state, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
        except Exception as e:
            self.logger.warning(f"Could not persist state: {e}")
