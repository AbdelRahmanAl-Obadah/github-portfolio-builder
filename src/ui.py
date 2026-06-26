"""
Terminal UI
===========
Rich-powered terminal interface with progress bars, colored output,
and upload statistics for the GitHub Portfolio Builder.
"""

from __future__ import annotations

from typing import List

from rich.console import Console
from rich.panel import Panel
from rich.progress import (
    BarColumn,
    MofNCompleteColumn,
    Progress,
    SpinnerColumn,
    TaskID,
    TextColumn,
    TimeElapsedColumn,
    TimeRemainingColumn,
)
from rich.table import Table
from rich.text import Text

from src.models import ProcessingResult, UploadStatus


BANNER = """\
[bold blue]╔════════════════════════════════════════════╗[/]
[bold blue]║  [bold white]GitHub Portfolio Builder[/]                  [bold blue]║[/]
[bold blue]║  [dim]AI-powered project documentation & upload[/]  [bold blue]║[/]
[bold blue]╚════════════════════════════════════════════╝[/]"""


class TerminalUI:
    """Rich-based terminal interface for the portfolio builder.

    Provides a consistent visual layer over the console: banner,
    progress tracking, result tables, and summary output.
    """

    def __init__(self) -> None:
        self.console = Console()
        self._progress: Progress | None = None
        self._main_task: TaskID | None = None

    # ------------------------------------------------------------------ #
    # Static display                                                       #
    # ------------------------------------------------------------------ #

    def print_banner(self) -> None:
        """Print the application banner."""
        self.console.print()
        self.console.print(BANNER)
        self.console.print()

    def print_success(self, message: str) -> None:
        """Print a success message.

        Args:
            message: Text to display.
        """
        self.console.print(f"[bold green]✅  {message}[/]")

    def print_warning(self, message: str) -> None:
        """Print a warning message.

        Args:
            message: Text to display.
        """
        self.console.print(f"[bold yellow]⚠️   {message}[/]")

    def print_error(self, message: str) -> None:
        """Print an error message.

        Args:
            message: Text to display.
        """
        self.console.print(f"[bold red]❌  {message}[/]")

    def print_info(self, message: str) -> None:
        """Print an informational message.

        Args:
            message: Text to display.
        """
        self.console.print(f"[dim]ℹ  {message}[/]")

    def print_project_list(self, project_paths: list) -> None:
        """Print a table of discovered projects.

        Args:
            project_paths: List of project directory paths.
        """
        table = Table(
            title="Discovered Projects",
            show_header=True,
            header_style="bold blue",
        )
        table.add_column("#", style="dim", width=4)
        table.add_column("Project", style="bold")
        table.add_column("Path", style="dim")

        for i, path in enumerate(project_paths, 1):
            table.add_row(str(i), path.name, str(path))

        self.console.print(table)
        self.console.print(f"\n[bold]Total: {len(project_paths)} projects[/]")

    # ------------------------------------------------------------------ #
    # Progress tracking                                                    #
    # ------------------------------------------------------------------ #

    def create_progress(self, total: int) -> Progress:
        """Create and return a Rich progress bar for the pipeline.

        Args:
            total: Total number of projects to process.

        Returns:
            Configured Progress instance (not yet started).
        """
        self._progress = Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(bar_width=40),
            MofNCompleteColumn(),
            TextColumn("[bold blue]{task.percentage:>3.0f}%[/]"),
            TimeElapsedColumn(),
            TimeRemainingColumn(),
            console=self.console,
            transient=False,
        )
        self._main_task = self._progress.add_task(
            "[bold green]Processing projects...", total=total
        )
        return self._progress

    def update_progress(self, project_name: str, status: str = "") -> None:
        """Advance the main progress bar.

        Args:
            project_name: Name of the just-processed project.
            status: Short status description.
        """
        if self._progress and self._main_task is not None:
            desc = f"[bold green]Processed:[/] [cyan]{project_name}[/]"
            if status:
                desc += f"  [dim]({status})[/]"
            self._progress.update(self._main_task, advance=1, description=desc)

    # ------------------------------------------------------------------ #
    # Summary output                                                       #
    # ------------------------------------------------------------------ #

    def print_summary(self, results: List[ProcessingResult], elapsed: float) -> None:
        """Print the final processing summary table and stats.

        Args:
            results: All processing results.
            elapsed: Total elapsed seconds.
        """
        self.console.print()

        # Stats panel
        success = sum(1 for r in results if r.status == UploadStatus.SUCCESS)
        failed = sum(1 for r in results if r.status == UploadStatus.FAILED)
        skipped = sum(1 for r in results if r.status == UploadStatus.SKIPPED)

        elapsed_str = f"{elapsed:.1f}s" if elapsed < 60 else f"{int(elapsed//60)}m {int(elapsed%60)}s"

        stats_text = (
            f"[bold green]✅ Uploaded:[/] {success}   "
            f"[bold yellow]⏭ Skipped:[/] {skipped}   "
            f"[bold red]❌ Failed:[/] {failed}   "
            f"[dim]⏱  {elapsed_str}[/]"
        )
        self.console.print(Panel(stats_text, title="[bold]Summary[/]", border_style="blue"))

        # Results table (show failures prominently)
        if failed > 0:
            self.console.print("\n[bold red]Failed projects:[/]")
            table = Table(show_header=True, header_style="bold red")
            table.add_column("Project", style="bold")
            table.add_column("Error", style="red")

            for r in results:
                if r.status == UploadStatus.FAILED:
                    error = r.errors[0] if r.errors else "Unknown error"
                    table.add_row(r.project_name, error[:80])

            self.console.print(table)

        # Uploaded repos
        uploaded = [r for r in results if r.github_url]
        if uploaded:
            self.console.print("\n[bold green]Uploaded repositories:[/]")
            for r in uploaded:
                self.console.print(
                    f"  [dim]•[/] [bold]{r.project_name}[/] → [blue]{r.github_url}[/]"
                )
