"""
Tests for GitHub Portfolio Builder
===================================
"""

import json
import tempfile
from pathlib import Path

import pytest

from src.analyzer import ProjectAnalyzer
from src.config import Config
from src.models import ProjectAnalysis, TechStack, UploadStatus
from src.state import StateManager
from src.models import ProcessingResult


# ------------------------------------------------------------------ #
# Fixtures                                                             #
# ------------------------------------------------------------------ #

@pytest.fixture
def temp_project(tmp_path):
    """Create a minimal Python project for testing."""
    project = tmp_path / "test_project"
    project.mkdir()

    (project / "main.py").write_text(
        "import flask\n\napp = flask.Flask(__name__)\n\n@app.route('/')\ndef index():\n    return 'Hello'\n"
    )
    (project / "requirements.txt").write_text("flask>=2.0\nsqlalchemy\npytest\n")
    (project / "README.md").write_text("# Test Project\nA test Flask app.\n")
    (project / ".gitignore").write_text("__pycache__/\n*.pyc\n")
    (project / "Dockerfile").write_text("FROM python:3.12\nCOPY . .\nRUN pip install -r requirements.txt\n")
    (project / "tests").mkdir()
    (project / "tests" / "test_main.py").write_text("import pytest\n\ndef test_sample():\n    assert True\n")

    return project


@pytest.fixture
def temp_node_project(tmp_path):
    """Create a minimal Node.js/React project for testing."""
    project = tmp_path / "react_app"
    project.mkdir()

    package = {
        "name": "react-app",
        "dependencies": {"react": "^18.0", "react-dom": "^18.0"},
        "devDependencies": {"jest": "^29.0", "typescript": "^5.0"},
    }
    (project / "package.json").write_text(json.dumps(package))
    (project / "tsconfig.json").write_text('{"compilerOptions": {"strict": true}}')
    (project / "src").mkdir()
    (project / "src" / "index.tsx").write_text("import React from 'react';\nexport default function App() { return <div>Hello</div>; }\n")
    (project / "yarn.lock").write_text("# yarn lockfile\n")

    return project


@pytest.fixture
def config_file(tmp_path):
    """Create a minimal config.yaml."""
    cfg = tmp_path / "config.yaml"
    cfg.write_text(
        "github:\n  username: testuser\n  visibility: public\n"
        "projects:\n  folder: ./Projects\nai:\n  model: qwen2.5\n"
    )
    return cfg


# ------------------------------------------------------------------ #
# Config tests                                                         #
# ------------------------------------------------------------------ #

class TestConfig:
    def test_load_valid_config(self, config_file):
        config = Config.load(config_file)
        assert config.github.username == "testuser"
        assert config.github.visibility == "public"
        assert config.ai.model == "qwen2.5"

    def test_missing_config_raises(self, tmp_path):
        with pytest.raises(FileNotFoundError):
            Config.load(tmp_path / "nonexistent.yaml")

    def test_missing_username_raises(self, tmp_path):
        cfg = tmp_path / "config.yaml"
        cfg.write_text("github:\n  username: ''\n")
        with pytest.raises(ValueError, match="username"):
            Config.load(cfg)

    def test_invalid_visibility_raises(self, tmp_path):
        cfg = tmp_path / "config.yaml"
        cfg.write_text("github:\n  username: testuser\n  visibility: secret\n")
        with pytest.raises(ValueError, match="visibility"):
            Config.load(cfg)


# ------------------------------------------------------------------ #
# Analyzer tests                                                       #
# ------------------------------------------------------------------ #

class TestProjectAnalyzer:
    def test_analyze_python_project(self, temp_project):
        analyzer = ProjectAnalyzer()
        result = analyzer.analyze(temp_project)

        assert result.name == "test_project"
        assert result.path == temp_project
        assert "Python" in result.tech_stack.languages
        assert result.tech_stack.primary_language == "Python"

    def test_detects_flask(self, temp_project):
        analyzer = ProjectAnalyzer()
        result = analyzer.analyze(temp_project)

        assert "Flask" in result.tech_stack.frameworks
        assert "Flask" in result.tech_stack.backend

    def test_detects_docker(self, temp_project):
        analyzer = ProjectAnalyzer()
        result = analyzer.analyze(temp_project)
        assert result.tech_stack.has_docker is True

    def test_detects_existing_readme(self, temp_project):
        analyzer = ProjectAnalyzer()
        result = analyzer.analyze(temp_project)
        assert result.files.has_readme is True
        assert "Test Project" in result.files.readme_content

    def test_detects_existing_gitignore(self, temp_project):
        analyzer = ProjectAnalyzer()
        result = analyzer.analyze(temp_project)
        assert result.files.has_gitignore is True

    def test_detects_pytest(self, temp_project):
        analyzer = ProjectAnalyzer()
        result = analyzer.analyze(temp_project)
        assert "pytest" in result.tech_stack.testing

    def test_analyze_node_project(self, temp_node_project):
        analyzer = ProjectAnalyzer()
        result = analyzer.analyze(temp_node_project)

        assert "React" in result.tech_stack.frameworks
        assert result.tech_stack.package_manager == "Yarn"
        assert "Jest" in result.tech_stack.testing

    def test_sanitize_repo_name(self):
        assert ProjectAnalyzer._sanitize_repo_name("My Project!") == "My-Project"
        assert ProjectAnalyzer._sanitize_repo_name("hello world") == "hello-world"
        assert ProjectAnalyzer._sanitize_repo_name("my-repo") == "my-repo"

    def test_folder_tree_generated(self, temp_project):
        analyzer = ProjectAnalyzer()
        result = analyzer.analyze(temp_project)
        assert result.files.folder_tree
        assert "test_project" in result.files.folder_tree

    def test_source_samples_collected(self, temp_project):
        analyzer = ProjectAnalyzer()
        result = analyzer.analyze(temp_project)
        assert len(result.files.source_samples) > 0
        assert any("main.py" in k for k in result.files.source_samples)

    def test_empty_project_no_crash(self, tmp_path):
        empty_project = tmp_path / "empty"
        empty_project.mkdir()
        analyzer = ProjectAnalyzer()
        result = analyzer.analyze(empty_project)
        assert result.name == "empty"
        assert result.tech_stack.primary_language == "Unknown"


# ------------------------------------------------------------------ #
# State manager tests                                                  #
# ------------------------------------------------------------------ #

class TestStateManager:
    def test_initially_not_completed(self, tmp_path):
        state = StateManager(tmp_path / "state.json")
        assert state.is_completed("my_project") is False

    def test_mark_completed(self, tmp_path):
        state = StateManager(tmp_path / "state.json")
        result = ProcessingResult(
            project_name="my_project",
            status=UploadStatus.SUCCESS,
            success=True,
            github_url="https://github.com/user/my_project",
            repo_name="my_project",
        )
        state.save_result(result)
        assert state.is_completed("my_project") is True

    def test_failed_not_completed(self, tmp_path):
        state = StateManager(tmp_path / "state.json")
        result = ProcessingResult(
            project_name="bad_project",
            status=UploadStatus.FAILED,
            success=False,
        )
        state.save_result(result)
        assert state.is_completed("bad_project") is False

    def test_persists_to_disk(self, tmp_path):
        state_file = tmp_path / "state.json"
        state = StateManager(state_file)
        result = ProcessingResult(
            project_name="persistent",
            status=UploadStatus.SUCCESS,
            success=True,
            github_url="https://github.com/user/persistent",
            repo_name="persistent",
        )
        state.save_result(result)

        # Reload from disk
        state2 = StateManager(state_file)
        assert state2.is_completed("persistent") is True
        assert state2.get_github_url("persistent") == "https://github.com/user/persistent"

    def test_clear_project(self, tmp_path):
        state = StateManager(tmp_path / "state.json")
        result = ProcessingResult(
            project_name="to_clear",
            status=UploadStatus.SUCCESS,
            success=True,
        )
        state.save_result(result)
        assert state.is_completed("to_clear") is True
        state.clear("to_clear")
        assert state.is_completed("to_clear") is False

    def test_clear_all(self, tmp_path):
        state = StateManager(tmp_path / "state.json")
        for name in ["p1", "p2", "p3"]:
            result = ProcessingResult(
                project_name=name,
                status=UploadStatus.SUCCESS,
                success=True,
            )
            state.save_result(result)

        state.clear()
        for name in ["p1", "p2", "p3"]:
            assert state.is_completed(name) is False


# ------------------------------------------------------------------ #
# Report tests                                                         #
# ------------------------------------------------------------------ #

class TestReportGenerator:
    def test_generates_html(self, tmp_path):
        from src.report import ReportGenerator

        results = [
            ProcessingResult(
                project_name="ProjectA",
                status=UploadStatus.SUCCESS,
                success=True,
                primary_language="Python",
                github_url="https://github.com/user/ProjectA",
                repo_name="ProjectA",
                elapsed_seconds=5.2,
            ),
            ProcessingResult(
                project_name="ProjectB",
                status=UploadStatus.FAILED,
                success=False,
                errors=["Push failed"],
                elapsed_seconds=2.1,
            ),
        ]

        gen = ReportGenerator(config_username="testuser")
        output_path = tmp_path / "report.html"
        result_path = gen.generate(results, output_path, elapsed_seconds=10.0)

        assert result_path.exists()
        html = result_path.read_text(encoding="utf-8")
        assert "ProjectA" in html
        assert "ProjectB" in html
        assert "testuser" in html
        assert "GitHub Portfolio Builder" in html
