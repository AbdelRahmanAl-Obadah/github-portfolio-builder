# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2024-01-01

### Added
- Full project analysis: language, framework, backend, frontend, DB, Docker, CI/CD detection
- Ollama AI integration for unique README generation per project
- Repository preparation: LICENSE, .gitignore, CHANGELOG, CONTRIBUTING, SECURITY auto-generation
- Secret scanner with 12 pattern types (AWS, GitHub tokens, API keys, etc.)
- Git integration: init, commit, branch rename, semantic version tagging
- GitHub CLI wrapper for repo creation, topic/description setting, push
- Parallel processing with configurable concurrency
- Resumable pipeline with JSON state persistence
- HTML portfolio dashboard with search, filters, and stats
- Rich terminal UI with progress bars and colored output
- Comprehensive unit test suite (config, analyzer, state, report)
- Full type hints and dataclass-based models throughout
