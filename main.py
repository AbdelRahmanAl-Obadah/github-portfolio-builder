#!/usr/bin/env python3
"""
GitHub Portfolio Builder
========================
Transforms a folder of projects into a professional GitHub portfolio
using AI-powered documentation generation via Ollama.

Usage:
    python main.py [--config config.yaml] [--project PROJECT_NAME] [--dry-run]
"""

import argparse
import sys
import time
from pathlib import Path

from src.config import Config
from src.pipeline import PortfolioPipeline
from src.ui import TerminalUI
from src.logger import setup_logger


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments.

    Returns:
        Parsed argument namespace.
    """
    parser = argparse.ArgumentParser(
        description="GitHub Portfolio Builder - Transform projects into a professional portfolio",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py
  python main.py --config my_config.yaml
  python main.py --project MyApp --dry-run
  python main.py --list
        """,
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("config.yaml"),
        help="Path to configuration file (default: config.yaml)",
    )
    parser.add_argument(
        "--project",
        type=str,
        default=None,
        help="Process only a specific project by name",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Analyze and generate docs without uploading to GitHub",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="List all discovered projects and exit",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        default=True,
        help="Skip already uploaded repositories (default: True)",
    )
    parser.add_argument(
        "--no-resume",
        action="store_false",
        dest="resume",
        help="Re-process all repositories even if already uploaded",
    )
    parser.add_argument(
        "--report-only",
        action="store_true",
        help="Generate HTML report from existing state without processing",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable verbose/debug output",
    )
    return parser.parse_args()


def main() -> int:
    """Application entry point.

    Returns:
        Exit code (0 = success, 1 = failure).
    """
    args = parse_args()

    # Load configuration
    try:
        config = Config.load(args.config)
    except FileNotFoundError:
        print(f"[ERROR] Config file not found: {args.config}")
        print("Run with default config.yaml or specify --config path")
        return 1
    except Exception as e:
        print(f"[ERROR] Failed to load config: {e}")
        return 1

    # Override log level if verbose
    if args.verbose:
        config.output.log_level = "DEBUG"

    # Setup logging
    logger = setup_logger(
        log_file=Path(config.output.log_file),
        level=config.output.log_level,
    )

    # Initialize terminal UI
    ui = TerminalUI()
    ui.print_banner()

    logger.info("GitHub Portfolio Builder started")
    logger.info(f"Config: {args.config}")
    logger.info(f"Projects folder: {config.projects.folder}")
    logger.info(f"Dry run: {args.dry_run}")

    # Initialize pipeline
    pipeline = PortfolioPipeline(config=config, logger=logger, ui=ui)

    start_time = time.time()

    try:
        if args.list:
            # Just list projects
            projects = pipeline.discover_projects()
            ui.print_project_list(projects)
            return 0

        if args.report_only:
            # Just regenerate the report
            pipeline.generate_report()
            ui.print_success(f"Report generated: {config.output.report_path}")
            return 0

        # Run full pipeline
        results = pipeline.run(
            project_filter=args.project,
            dry_run=args.dry_run,
            resume=args.resume,
        )

        elapsed = time.time() - start_time
        ui.print_summary(results, elapsed)

        # Generate HTML report
        report_path = pipeline.generate_report()
        ui.print_success(f"Portfolio report: {report_path}")

        failed = sum(1 for r in results if not r.success)
        if failed > 0:
            logger.warning(f"{failed} project(s) failed — check log for details")
            return 1

        return 0

    except KeyboardInterrupt:
        ui.print_warning("\nInterrupted by user. Progress has been saved.")
        logger.info("Pipeline interrupted by user")
        return 130
    except Exception as e:
        logger.exception(f"Unexpected error: {e}")
        ui.print_error(f"Fatal error: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
