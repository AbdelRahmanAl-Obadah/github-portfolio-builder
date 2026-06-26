"""
Portfolio Pipeline
==================
Orchestrates the full project-to-GitHub workflow:
discover → analyze → secret scan → AI generate → prepare → git init → GitHub upload → report.

Supports parallel processing via ThreadPoolExecutor.
"""

from __future__ import annotations

import logging
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import List, Optional

from src.analyzer import ProjectAnalyzer
from src.ai import AIDocumentGenerator, OllamaClient
from src.config import Config
from src.git.manager import GitManager
from src.git import RepositoryPreparer
from src.github import GitHubClient
from src.models import ProcessingResult, ProjectAnalysis, UploadStatus
from src.report import ReportGenerator
from src.scanner import SecretScanner
from src.state import StateManager
from src.ui import TerminalUI


class PortfolioPipeline:
    """Full pipeline from project discovery to GitHub upload.

    Args:
        config: Application configuration.
        logger: Logger instance.
        ui: Terminal UI instance.
    """

    def __init__(
        self,
        config: Config,
        logger: logging.Logger,
        ui: TerminalUI,
    ) -> None:
        self.config = config
        self.logger = logger
        self.ui = ui

        self._analyzer = ProjectAnalyzer(logger=logger)
        self._ai_client = OllamaClient(config=config.ai, logger=logger)
        self._ai_gen = AIDocumentGenerator(client=self._ai_client, logger=logger)
        self._preparer = RepositoryPreparer(config=config, logger=logger)
        self._git = GitManager(config=config, logger=logger)
        self._github = GitHubClient(config=config, logger=logger)
        self._scanner = SecretScanner(logger=logger)
        self._report_gen = ReportGenerator(
            config_username=config.github.username, logger=logger
        )
        self._state = StateManager(
            state_file=Path(config.output.log_file).parent / ".portfolio_state.json",
            logger=logger,
        )
        self._results: List[ProcessingResult] = []

    # ------------------------------------------------------------------ #
    # Public interface                                                     #
    # ------------------------------------------------------------------ #

    def discover_projects(self) -> List[Path]:
        """Discover project directories in the configured folder.

        Returns:
            Sorted list of project directory paths.
        """
        projects_folder = Path(self.config.projects.folder)
        if not projects_folder.exists():
            raise FileNotFoundError(f"Projects folder not found: {projects_folder}")

        ignored = set(self.config.projects.ignored_folders)
        projects: List[Path] = []

        for entry in sorted(projects_folder.iterdir()):
            if entry.is_dir() and entry.name not in ignored and not entry.name.startswith("."):
                projects.append(entry)

        self.logger.info(f"Discovered {len(projects)} projects in {projects_folder}")
        return projects

    def run(
        self,
        project_filter: Optional[str] = None,
        dry_run: bool = False,
        resume: bool = True,
    ) -> List[ProcessingResult]:
        """Run the full pipeline for all discovered projects.

        Args:
            project_filter: If provided, process only this project name.
            dry_run: If True, skip GitHub upload step.
            resume: If True, skip projects already successfully processed.

        Returns:
            List of processing results.
        """
        # Pre-flight checks
        if not dry_run:
            if not self._github.is_available():
                self.ui.print_warning(
                    "GitHub CLI (gh) not found or not authenticated. "
                    "Run 'gh auth login' first, or use --dry-run."
                )

        ai_ok = self._ai_client.is_available()
        if not ai_ok:
            self.ui.print_warning(
                f"Ollama not reachable at {self.config.ai.base_url}. "
                "README generation will be skipped — start Ollama first."
            )

        # Discover
        projects = self.discover_projects()
        if project_filter:
            projects = [p for p in projects if p.name == project_filter]
            if not projects:
                self.ui.print_error(f"No project named '{project_filter}' found.")
                return []

        self.ui.print_info(f"Processing {len(projects)} project(s)...")

        # Filter already-done projects
        if resume:
            pending = []
            for p in projects:
                if self._state.is_completed(p.name):
                    self.ui.print_info(f"Skipping (already uploaded): {p.name}")
                    self._results.append(
                        ProcessingResult(
                            project_name=p.name,
                            project_path=p,
                            status=UploadStatus.SKIPPED,
                            success=True,
                            upload_skipped=True,
                            github_url=self._state.get_github_url(p.name) or "",
                        )
                    )
                else:
                    pending.append(p)
            projects = pending

        if not projects:
            self.ui.print_success("All projects already processed.")
            return self._results

        # Progress bar
        progress = self.ui.create_progress(len(projects))

        with progress:
            concurrency = self.config.projects.concurrency
            if concurrency == 1:
                for project_path in projects:
                    result = self._process_project(project_path, dry_run=dry_run, ai_available=ai_ok)
                    self._results.append(result)
                    self._state.save_result(result)
                    self.ui.update_progress(project_path.name, result.status.value)
            else:
                futures = {}
                with ThreadPoolExecutor(max_workers=concurrency) as executor:
                    for project_path in projects:
                        future = executor.submit(
                            self._process_project, project_path, dry_run, ai_ok
                        )
                        futures[future] = project_path

                    for future in as_completed(futures):
                        project_path = futures[future]
                        try:
                            result = future.result()
                        except Exception as e:
                            self.logger.exception(
                                f"Unexpected error processing {project_path.name}: {e}"
                            )
                            result = ProcessingResult(
                                project_name=project_path.name,
                                project_path=project_path,
                                status=UploadStatus.FAILED,
                                success=False,
                                errors=[str(e)],
                            )

                        self._results.append(result)
                        self._state.save_result(result)
                        self.ui.update_progress(project_path.name, result.status.value)

        return self._results

    def generate_report(self) -> Path:
        """Generate the HTML portfolio report from current results.

        Returns:
            Path to the generated HTML file.
        """
        output_path = Path(self.config.output.report_path)
        total_elapsed = sum(r.elapsed_seconds for r in self._results)
        return self._report_gen.generate(self._results, output_path, total_elapsed)

    # ------------------------------------------------------------------ #
    # Per-project pipeline                                                 #
    # ------------------------------------------------------------------ #

    def _process_project(
        self,
        project_path: Path,
        dry_run: bool = False,
        ai_available: bool = True,
    ) -> ProcessingResult:
        """Run the full pipeline for a single project.

        Steps:
            1. Analyze tech stack and files
            2. Scan for secrets (warn only)
            3. Generate AI documentation
            4. Prepare repository files
            5. Git init + commit
            6. Create GitHub repo
            7. Push to GitHub

        Args:
            project_path: Path to the project directory.
            dry_run: Skip GitHub upload if True.
            ai_available: Whether Ollama is reachable.

        Returns:
            Processing result.
        """
        result = ProcessingResult(
            project_name=project_path.name,
            project_path=project_path,
            status=UploadStatus.ANALYZING,
        )
        start_time = time.time()

        try:
            # Step 1: Analyze
            self.logger.info(f"[{project_path.name}] Analyzing...")
            analysis = self._analyzer.analyze(project_path)
            result.primary_language = analysis.tech_stack.primary_language
            result.framework = (
                analysis.tech_stack.frameworks[0] if analysis.tech_stack.frameworks else ""
            )

            # Step 2: Secret scan
            self.logger.info(f"[{project_path.name}] Scanning for secrets...")
            findings = self._scanner.scan(project_path)
            if findings:
                for f in findings[:5]:  # cap warnings in result
                    result.warnings.append(
                        f"Potential secret in {f.file}:{f.line_number} [{f.pattern_name}]"
                    )
                result.secret_count = len(findings)

                # Redact every found secret in place, before anything is
                # generated or committed, and collect the env var names so
                # we can document them in the README / .env.example.
                env_vars = self._scanner.redact_in_place(project_path, findings)
                if env_vars:
                    analysis_env_vars = env_vars  # used after analyze() below
                    result.secrets_redacted = sorted(env_vars.keys())
                    result.warnings.append(
                        f"Redacted {len(env_vars)} secret(s) and replaced with "
                        f"placeholders: {', '.join(sorted(env_vars.keys()))}"
                    )
                else:
                    analysis_env_vars = {}
            else:
                analysis_env_vars = {}

            analysis.redacted_env_vars = analysis_env_vars

            # Step 3: AI generation
            result.status = UploadStatus.GENERATING
            if ai_available:
                self.logger.info(f"[{project_path.name}] Generating documentation...")
                try:
                    analysis.generated_readme = self._ai_gen.generate_readme(analysis)
                    analysis.metadata = self._ai_gen.generate_metadata(analysis)
                    analysis.ai_summary = self._ai_gen.generate_summary(analysis)
                    analysis.generated_changelog = self._ai_gen.generate_changelog(analysis)
                    result.ai_summary = analysis.ai_summary
                except Exception as e:
                    self.logger.warning(f"[{project_path.name}] AI generation failed: {e}")
                    result.warnings.append(f"AI generation failed: {e}")
                    analysis.generated_readme = self._fallback_readme(analysis)
            else:
                analysis.generated_readme = self._fallback_readme(analysis)
                result.warnings.append("Ollama unavailable — basic README generated")

            # Step 4: Prepare repository files
            result.status = UploadStatus.PREPARING
            self.logger.info(f"[{project_path.name}] Preparing repository...")
            prep_actions = self._preparer.prepare(analysis)
            result.readme_generated = bool(analysis.generated_readme)
            result.license_added = not analysis.files.has_license
            self.logger.debug(f"[{project_path.name}] Prep actions: {prep_actions}")

            # Step 5: Git init + commit
            self.logger.info(f"[{project_path.name}] Initializing git...")
            git_actions = self._git.initialize(project_path)
            self.logger.debug(f"[{project_path.name}] Git actions: {git_actions}")

            if dry_run:
                self.logger.info(f"[{project_path.name}] Dry run — skipping GitHub upload")
                result.status = UploadStatus.SKIPPED
                result.success = True
                result.upload_skipped = True
                result.repo_name = analysis.metadata.repo_name
                return result

            # Step 6: Create GitHub repo
            result.status = UploadStatus.UPLOADING
            self.logger.info(f"[{project_path.name}] Creating GitHub repository...")
            created, github_url = self._github.create_repo(analysis)

            if not created:
                raise RuntimeError("Failed to create GitHub repository")

            result.github_url = github_url
            result.repo_name = analysis.metadata.repo_name

            # Step 7: Push
            self.logger.info(f"[{project_path.name}] Pushing to GitHub...")
            pushed = self._github.push_repository(
                project_path,
                analysis.metadata.repo_name,
                self.config.github.default_branch,
            )
            if not pushed:
                raise RuntimeError("Failed to push to GitHub")

            result.status = UploadStatus.SUCCESS
            result.success = True
            self.logger.info(f"[{project_path.name}] ✅ Done → {github_url}")

        except Exception as e:
            self.logger.error(f"[{project_path.name}] Failed: {e}")
            result.status = UploadStatus.FAILED
            result.success = False
            result.errors.append(str(e))

        finally:
            result.elapsed_seconds = time.time() - start_time

        return result

    # ------------------------------------------------------------------ #
    # Fallback README                                                      #
    # ------------------------------------------------------------------ #

    @staticmethod
    def _fallback_readme(analysis: ProjectAnalysis) -> str:
        """Generate a minimal README when AI is unavailable."""
        ts = analysis.tech_stack
        lines = [
            f"# {analysis.name}",
            "",
            f"> {analysis.name} — built with {ts.primary_language}",
            "",
            "## Tech Stack",
            "",
            f"- **Language:** {ts.primary_language}",
        ]
        if ts.frameworks:
            lines.append(f"- **Frameworks:** {', '.join(ts.frameworks)}")
        if ts.databases:
            lines.append(f"- **Databases:** {', '.join(ts.databases)}")
        if ts.has_docker:
            lines.append("- **Docker:** Yes")
        lines += [
            "",
            "## Installation",
            "",
            "```bash",
            f"git clone https://github.com/YOUR_USERNAME/{analysis.name}.git",
            f"cd {analysis.name}",
            "```",
            "",
            "## License",
            "",
            "See [LICENSE](LICENSE) for details.",
        ]
        return "\n".join(lines)
