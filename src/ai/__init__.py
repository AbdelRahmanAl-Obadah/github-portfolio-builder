"""
AI Client
=========
Interfaces with Ollama to generate README content, metadata,
and project summaries using locally-running LLMs.
"""

from __future__ import annotations

import json
import logging
import time
from typing import Optional

import requests

from src.config import AIConfig
from src.models import ProjectAnalysis, ProjectMetadata


README_SYSTEM_PROMPT = """You are an expert technical writer and senior software engineer.
Your job is to write professional, LONG, deeply detailed GitHub README files that are
genuinely impressive and leave nothing important unexplained.

Rules:
- Write in clear, excellent English
- Be specific to this exact project — never use generic placeholder text
- Include real technical details from the code analysis provided
- Go deep: explain the problem the project solves, who it's for, and the real-world
  impact or value it provides — don't just list features, explain their purpose
- This is a LONG-FORM document. Every section should be multiple sentences or full
  paragraphs — never a single line, never a bullet with no explanation
- Use proper GitHub Markdown with badges, tables, and code blocks
- Make it compelling — this README should make developers want to use and contribute to the project
- Infer the purpose from the actual code and architecture, and surface every meaningful
  idea/feature/capability present in the code, even minor ones
- Never write "TODO" or leave placeholder sections empty
- Never cut a section short just to save space — completeness matters more than brevity
"""

METADATA_SYSTEM_PROMPT = """You are a GitHub repository metadata specialist.
Generate SEO-optimized repository metadata based on the project analysis.
Respond ONLY with valid JSON — no preamble, no markdown fences, no explanation.
"""

SUMMARY_SYSTEM_PROMPT = """You are a concise technical summarizer.
Given a project analysis, write a 2-3 sentence plain-English summary of what the project does,
who it's for, and what makes it interesting. Be specific. No fluff.
"""


class OllamaClient:
    """Client for Ollama local LLM inference.

    Args:
        config: AI configuration (model, URL, etc.).
        logger: Logger instance.
    """

    def __init__(self, config: AIConfig, logger: Optional[logging.Logger] = None) -> None:
        self.config = config
        self.logger = logger or logging.getLogger("portfolio_builder.ai")
        self._session = requests.Session()

    def is_available(self) -> bool:
        """Check if Ollama is running and accessible.

        Returns:
            True if Ollama API is reachable.
        """
        try:
            resp = self._session.get(
                f"{self.config.base_url}/api/tags",
                timeout=5,
            )
            return resp.status_code == 200
        except Exception:
            return False

    def generate(
        self,
        prompt: str,
        system: str = "",
        max_retries: int = 2,
        max_tokens: int = -1,
    ) -> str:
        """Send a generation request to Ollama.

        Args:
            prompt: The user prompt.
            system: Optional system prompt.
            max_retries: Number of retry attempts on failure.
            max_tokens: Max tokens to generate (-1 = unlimited, up to context size).
                Use a large explicit value for long-form content like READMEs, since
                some Ollama versions default to a short cap otherwise.

        Returns:
            Generated text response.

        Raises:
            RuntimeError: If all attempts fail.
        """
        payload = {
            "model": self.config.model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": self.config.temperature,
                "num_ctx": self.config.max_context_tokens,
                "num_predict": max_tokens,
            },
        }
        if system:
            payload["system"] = system

        for attempt in range(max_retries + 1):
            try:
                resp = self._session.post(
                    f"{self.config.base_url}/api/generate",
                    json=payload,
                    timeout=self.config.timeout,
                )
                resp.raise_for_status()
                data = resp.json()
                return data.get("response", "").strip()
            except requests.exceptions.Timeout:
                self.logger.warning(
                    f"Ollama timeout on attempt {attempt + 1}/{max_retries + 1}"
                )
                if attempt < max_retries:
                    time.sleep(2)
            except Exception as e:
                self.logger.error(f"Ollama error: {e}")
                if attempt < max_retries:
                    time.sleep(2)
                else:
                    raise RuntimeError(f"Ollama generation failed after {max_retries + 1} attempts: {e}")

        raise RuntimeError("Ollama generation failed")


class AIDocumentGenerator:
    """Generates documentation and metadata for projects using Ollama.

    Args:
        client: OllamaClient instance.
        logger: Logger instance.
    """

    def __init__(
        self,
        client: OllamaClient,
        logger: Optional[logging.Logger] = None,
    ) -> None:
        self.client = client
        self.logger = logger or logging.getLogger("portfolio_builder.ai_gen")

    def generate_readme(self, analysis: ProjectAnalysis) -> str:
        """Generate a complete README.md for a project.

        Args:
            analysis: Full project analysis including tech stack and code samples.

        Returns:
            Markdown content for README.md.
        """
        context = self._build_project_context(analysis)
        screenshots_section = self._build_screenshots_section(analysis)

        prompt = f"""Generate a complete, professional, LONG-FORM README.md for this GitHub project.
It should read like serious project documentation, not a quick summary — aim for thorough,
well-organized, multi-paragraph sections throughout.

PROJECT CONTEXT:
{context}

SCREENSHOTS:
{screenshots_section}

INSTRUCTIONS:
Write a full README.md that includes, IN THIS ORDER:
1. # Project Name with a one-line tagline
2. Badges (build, license, language, version)
3. A compelling overview (4-6 sentences): what this does, the problem it solves, and why it matters
4. ## Table of Contents (linking every section below)
5. ## Why This Project Matters — 2-3 full paragraphs explaining the real problem it solves,
   who runs into that problem, and the concrete value/impact of solving it. Be specific
   and grounded in what the code actually does — no generic startup-pitch language.
6. ## Features — every meaningful feature/capability found in the code analysis, each as
   a sub-heading or bold bullet followed by 1-3 sentences explaining what it does and why
   it exists. Cover ALL ideas present in the code, including smaller/secondary ones —
   do not leave any real capability undocumented.
7. ## Architecture — how the system is designed end-to-end, the major components/modules,
   how data/control flows between them, and why this design was chosen
8. ## Tech Stack (table: technology | purpose | version)
9. ## Folder Structure (use the tree provided, with a short note on what each key folder/file is for)
10. ## Prerequisites — exact software/tools/accounts needed before installing (versions, accounts, API keys, etc.)
11. ## Installation — a complete, numbered, copy-pasteable step-by-step guide from a totally
    clean machine to a working local setup (cloning, dependency install, environment setup,
    database/service setup if relevant). Be exhaustive, not just "run npm install".
12. ## Configuration — every environment variable / config file value, what it controls,
    and where to get it if it's a secret/API key
13. ## Running the Project — exact commands to start it in development AND production if
    applicable, what to expect (ports, URLs, output), and how to verify it's working
14. ## Usage — real, concrete usage examples and commands taken from the actual code
15. ## Screenshots (if images are provided)
16. ## API Documentation (if it's an API project — endpoints, methods, example requests/responses)
17. ## Testing — how to run the test suite if one exists
18. ## Roadmap / Future Ideas — realistic next steps and potential improvements based on
    the current code (not generic fluff)
19. ## Contributing
20. ## License
21. ## Author

Make it genuinely excellent, long, and thorough. Every section must contain real, specific,
detailed multi-sentence content — never a one-liner, never filler, never skipped.
"""
        self.logger.debug(f"Generating README for {analysis.name}")
        readme = self.client.generate(
            prompt=prompt, system=README_SYSTEM_PROMPT, max_tokens=4096
        )

        if not readme or len(readme) < 800:
            self.logger.warning(f"README generation produced short output for {analysis.name}")

        return readme

    def generate_metadata(self, analysis: ProjectAnalysis) -> ProjectMetadata:
        """Generate GitHub repository metadata for a project.

        Args:
            analysis: Full project analysis.

        Returns:
            Populated ProjectMetadata instance.
        """
        context = self._build_project_context(analysis)
        prompt = f"""Based on this project analysis, generate GitHub repository metadata.

PROJECT:
{context}

Return ONLY a JSON object with these exact keys:
{{
  "repo_name": "kebab-case-name",
  "description": "One sentence description under 350 chars",
  "topics": ["tag1", "tag2", "tag3", "tag4", "tag5"],
  "homepage": "",
  "seo_summary": "2-3 sentence SEO summary"
}}

Requirements:
- repo_name: lowercase, hyphens only, no underscores
- description: compelling, specific, under 350 characters
- topics: 5-10 relevant GitHub topics (lowercase, no spaces)
- seo_summary: explain what this project does, for whom, and why it's useful
"""
        self.logger.debug(f"Generating metadata for {analysis.name}")
        response = self.client.generate(prompt=prompt, system=METADATA_SYSTEM_PROMPT)

        return self._parse_metadata_response(response, analysis)

    def generate_summary(self, analysis: ProjectAnalysis) -> str:
        """Generate a short human-readable project summary.

        Args:
            analysis: Full project analysis.

        Returns:
            2-3 sentence plain-English summary.
        """
        context = self._build_project_context(analysis)
        prompt = f"""Summarize this project in 2-3 sentences for a portfolio report.

{context}

Be specific about what it does, the technology, and who would use it.
"""
        return self.client.generate(prompt=prompt, system=SUMMARY_SYSTEM_PROMPT)

    def generate_changelog(self, analysis: ProjectAnalysis) -> str:
        """Generate an initial CHANGELOG.md for a project.

        Args:
            analysis: Project analysis.

        Returns:
            Markdown CHANGELOG content.
        """
        prompt = f"""Generate an initial CHANGELOG.md for this project.

Project: {analysis.name}
Language: {analysis.tech_stack.primary_language}
Frameworks: {', '.join(analysis.tech_stack.frameworks) or 'None'}
Purpose: {analysis.inferred_purpose or 'See README'}

Use Keep a Changelog format (https://keepachangelog.com).
Create version 1.0.0 as the initial release with appropriate sections.
"""
        return self.client.generate(prompt=prompt)

    # ------------------------------------------------------------------ #
    # Private helpers                                                      #
    # ------------------------------------------------------------------ #

    def _build_project_context(self, analysis: ProjectAnalysis) -> str:
        """Assemble a compact project context string for AI prompts.

        Args:
            analysis: Project analysis data.

        Returns:
            Formatted context string.
        """
        ts = analysis.tech_stack
        files = analysis.files

        parts = [
            f"Name: {analysis.name}",
            f"Primary Language: {ts.primary_language}",
            f"All Languages: {', '.join(ts.languages[:5]) or 'Unknown'}",
            f"Frameworks: {', '.join(ts.frameworks) or 'None detected'}",
            f"Backend: {', '.join(ts.backend) or 'N/A'}",
            f"Frontend: {', '.join(ts.frontend) or 'N/A'}",
            f"Databases: {', '.join(ts.databases) or 'None detected'}",
            f"Package Manager: {ts.package_manager or 'Unknown'}",
            f"Build System: {ts.build_system or 'Unknown'}",
            f"Testing: {', '.join(ts.testing) or 'None detected'}",
            f"Docker: {'Yes' if ts.has_docker else 'No'}",
            f"CI/CD: {', '.join(ts.ci_providers) if ts.has_ci else 'None'}",
            "",
            "FOLDER STRUCTURE:",
            files.folder_tree[:1500] if files.folder_tree else "N/A",
        ]

        if files.readme_content:
            parts += ["", "EXISTING README (excerpt):", files.readme_content[:1200]]

        if files.source_samples:
            parts += ["", "SOURCE CODE SAMPLES:"]
            for filename, content in list(files.source_samples.items())[:8]:
                parts += [f"\n--- {filename} ---", content[:1000]]

        return "\n".join(parts)

    @staticmethod
    def _build_screenshots_section(analysis: ProjectAnalysis) -> str:
        """Format screenshot paths for README insertion.

        Args:
            analysis: Project analysis with screenshot paths.

        Returns:
            Markdown image section string.
        """
        if not analysis.files.screenshot_paths:
            return "No screenshots found."

        lines = []
        for img_path in analysis.files.screenshot_paths:
            rel = img_path.name
            lines.append(f"![Screenshot]({img_path.relative_to(analysis.path)})")

        return "\n".join(lines)

    @staticmethod
    def _parse_metadata_response(response: str, analysis: ProjectAnalysis) -> ProjectMetadata:
        """Parse JSON metadata response from AI.

        Falls back to safe defaults if JSON is invalid.

        Args:
            response: Raw AI response string.
            analysis: Project analysis for fallback values.

        Returns:
            ProjectMetadata instance.
        """
        meta = ProjectMetadata()
        meta.repo_name = analysis.metadata.repo_name or analysis.name.lower().replace(" ", "-")

        try:
            # Strip potential markdown fences
            clean = response.strip()
            if "```" in clean:
                start = clean.find("{")
                end = clean.rfind("}") + 1
                clean = clean[start:end]

            data = json.loads(clean)
            meta.repo_name = data.get("repo_name", meta.repo_name)
            meta.description = data.get("description", "")
            meta.topics = data.get("topics", [])[:10]
            meta.homepage = data.get("homepage", "")
            meta.seo_summary = data.get("seo_summary", "")
        except json.JSONDecodeError:
            # Use defaults derived from analysis
            meta.description = f"{analysis.name} — built with {analysis.tech_stack.primary_language}"
            meta.topics = [
                t.lower().replace(" ", "-").replace(".", "")
                for t in (analysis.tech_stack.languages[:3] + analysis.tech_stack.frameworks[:3])
                if t
            ]

        return meta
