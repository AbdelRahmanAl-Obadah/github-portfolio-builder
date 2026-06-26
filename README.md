# GitHub Portfolio Builder

> Transform your project folder into a professional GitHub portfolio with minimal effort using AI-driven automation.

![Python](https://img.shields.io/badge/Python-3.12+-blue?logo=python)
![License](https://img.shields.io/badge/License-MIT-green)
![Ollama](https://img.shields.io/badge/AI-Ollama-orange)
![GitHub CLI](https://img.shields.io/badge/GitHub-CLI-black?logo=github)

---

## Table of Contents
- [Overview](#overview)
- [Why This Project Matters](#why-this-project-matters)
- [Features](#features)
- [Architecture](#architecture)
- [Tech Stack](#tech-stack)
- [Folder Structure](#folder-structure)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Configuration](#configuration)
- [Running the Project](#running-the-project)
- [Usage](#usage)
- [Screenshots](#screenshots)
- [Testing](#testing)
- [Roadmap / Future Ideas](#roadmap--future-ideas)
- [Contributing](#contributing)
- [License](#license)
- [Author](#author)

---

## Overview

GitHub Portfolio Builder is an AI-powered tool that automates the process of creating a polished, professional GitHub portfolio from a folder of projects. It leverages local machine learning models to analyze each project's codebase and generate comprehensive documentation automatically. The tool then cleans up and organizes repository files before uploading them to GitHub, ensuring everything is presentable and well-structured for potential employers or clients. This eliminates the need for manual effort in creating professional portfolios, saving time while enhancing visibility.

---

## Why This Project Matters

Creating a professional portfolio on GitHub can be a daunting task, especially when dealing with multiple projects written in different languages and frameworks. Developers often spend significant time manually documenting each project, ensuring it meets certain standards of presentation, and organizing the repository structure to look clean and polished. This process is both tedious and error-prone.

GitHub Portfolio Builder addresses this issue by automating the entire workflow. It not only scans your projects but also generates high-quality documentation using AI-driven insights. This significantly reduces the time developers spend on portfolio maintenance while ensuring their work is presented in a professional manner. The tool is designed for busy developers who want to streamline their process and focus more on coding than administrative tasks.

---

## Features

### Auto Detection
Automatically detects project language, framework, backend, frontend, databases, and dependencies using advanced pattern matching algorithms and machine learning models.

### AI-Powered Documentation Generation
Uses Ollama, a local AI model, to generate detailed documentation for each project. This includes READMEs, API documentation, and other necessary files to ensure your projects are well-documented and easily understandable by others.

### Repository Cleaning & Organization
Cleans up the repository structure by removing unnecessary files (e.g., `.git`, `node_modules`), ensuring only relevant files are uploaded to GitHub. It also organizes project directories according to best practices for code clarity and maintainability.

### Automated Uploads
Automatically uploads your cleaned and documented projects to a new or existing GitHub repository, following your specified configuration settings such as visibility, default branch, and issue settings.

### Secret Scanning & Alerts
Before uploading any files, the tool scans project directories for potential secrets, API keys, and credentials. It provides warnings but does not block uploads, allowing developers to make informed decisions about their data security.

---

## Architecture

The GitHub Portfolio Builder is organized into several key modules that handle different aspects of portfolio creation:

1. **Configuration (`src/config.py`)**: Loads configuration settings from `config.yaml`, including project folder paths, ignored folders, and AI model parameters.
2. **Logger (`src/logger.py`)**: Manages logging for the entire application to track progress, errors, and warnings during execution.
3. **Pipeline (`src/pipeline.py`)**: Orchestrates the overall workflow by coordinating different modules such as project analysis, documentation generation, cleaning, and uploading.
4. **Project Analysis (`src/analyzer/__init__.py`)**: Analyzes each project to determine language, framework, backend, frontend, databases, and dependencies.
5. **Documentation Generation (`src/report/__init__.py`)**: Generates detailed documentation for each project using AI models.
6. **Repository Cleaning & Organization (`src/git/manager.py`)**: Removes unnecessary files and organizes repository structure according to best practices.
7. **Secret Scanning (`src/scanner.py`)**: Identifies potential secrets, API keys, and credentials in project directories and provides warnings.

The data flow starts with the `main.py` script, which initializes the configuration and logger. The pipeline orchestrates each step of the process, coordinating between modules to ensure seamless execution from start to finish.

---

## Tech Stack

| Technology | Purpose | Version |
|------------|---------|---------|
| Python     | Primary language for the application | 3.12+ |
| Ollama     | AI model for documentation generation | `qwen2.5` |
| SQLAlchemy | ORM for managing database interactions (if applicable) | Latest stable release |
| pytest     | Testing framework | Latest stable release |

---

## Folder Structure

```plaintext
portfolio_builder/
├── src/
│   ├── ai/                  # Contains AI model integration code.
│   │   └── __init__.py      # Entry point for the AI module.
│   ├── analyzer/            # Analyzes project components (languages, frameworks).
│   │   └── __init__.py      # Entry point for analysis logic.
│   ├── git/                 # Manages Git operations such as cloning and pushing.
│   │   ├── __init__.py      # Entry point for the Git module.
│   │   └── manager.py       # Handles repository cleaning and organization.
│   ├── github/              # Contains GitHub API interactions.
│   │   └── __init__.py      # Entry point for the GitHub integration logic.
│   ├── report/              # Generates project documentation.
│   │   └── __init__.py      # Entry point for the report generation module.
│   ├── config.py            # Configuration settings loader.
│   ├── logger.py            # Logging utility functions.
│   ├── models.py            # Data models and enums used throughout the application.
│   ├── pipeline.py          # Orchestrates the entire portfolio creation workflow.
│   ├── scanner.py           # Secret scanning module.
│   ├── state.py             # Manages the internal state of the project pipeline.
│   └── ui.py                # Handles user interface interactions (console output).
├── tests/                   # Contains test cases for the application.
│   ├── __init__.py          # Entry point for testing package.
│   └── test_suite.py        # Main test suite file containing all test cases.
├── CHANGELOG.md             # Release history and version changes.
├── config.yaml              # Configuration settings file.
├── CONTRIBUTING.md          # Guidelines for contributing to the project.
├── LICENSE                  # License information.
├── main.py                  # Entry point of the application.
├── portfolio_builder.log    # Log file generated during execution.
├── portfolio_report.html    # Generated HTML report summarizing portfolio creation process.
├── pyproject.toml           # Project metadata for package management.
├── README.md                # Detailed documentation and information about the project.
├── requirements.txt         # List of Python dependencies.
├── SECURITY.md              # Security guidelines and best practices.
└── setup.sh                 # Quick setup script to install dependencies.
```

---

## Prerequisites

Before installing GitHub Portfolio Builder, ensure you have the following installed:

- **Python** (version 3.12+)
- **Ollama AI model** (`qwen2.5`)
- **GitHub CLI** (`gh`)

Additionally, make sure to install the required Python dependencies listed in `requirements.txt`.

---

## Installation

To set up GitHub Portfolio Builder on a clean machine:

1. Clone the repository:
   ```bash
   git clone https://github.com/yourusername/portfolio_builder.git
   cd portfolio_builder
   ```

2. Install Python dependencies:
   ```bash
   python -m pip install --upgrade pip
   pip install -r requirements.txt
   ```

3. Create a virtual environment (optional but recommended):
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # On Windows, use `.venv\Scripts\activate`
   ```

4. Set up the Ollama AI model:
   Ensure you have `qwen2.5` installed and accessible locally.

---

## Configuration

Configuration for GitHub Portfolio Builder is stored in `config.yaml`. Here are some key configuration options:

```yaml
github:
  username: "your-github-username"
  visibility: "public"  # or "private"
  default_branch: "main"
  enable_issues: true
  enable_discussions: false

projects:
  folder: "./Projects"
  ignored_folders:
    - ".git"
    - "node_modules"
    - "__pycache__"

ai:
  model: "qwen2.5"
  base_url: "http://localhost:8000"  # Ollama server URL
```

### Environment Variables

- `GITHUB_USERNAME`: GitHub username for repository creation.
- `OLLAMA_BASE_URL`: Base URL of the Ollama AI service.

---

## Running the Project

To run GitHub Portfolio Builder in development mode:

1. Activate your virtual environment (if not already activated).
2. Execute the main script with optional arguments:
   ```bash
   python src/main.py --project PROJECT_NAME --dry-run  # For testing purposes only
   ```

For production use, you can disable dry-run and upload directly to GitHub.

---

## Usage

Here are some concrete usage examples for running GitHub Portfolio Builder:

1. **Basic Usage**:
   ```bash
   python main.py
   ```
   This command scans the default project folder (`./Projects`) and uploads generated repositories to your GitHub account.

2. **Specifying Project Folder**:
   ```bash
   python main.py --project PROJECT_NAME
   ```

3. **Dry Run (No Uploads)**:
   ```bash
   python main.py --dry-run
   ```
   This runs all steps but does not upload any changes to GitHub, useful for testing.

---

## Screenshots

Screenshots will be added as they become available. Currently, no screenshots are provided.

---

## Testing

To run the test suite:

1. Activate your virtual environment (if not already activated).
2. Execute the tests using pytest:
   ```bash
   python -m pytest tests/
   ```

This command runs all test cases defined in `tests/test_suite.py`.

---

## Roadmap / Future Ideas

### Immediate Improvements
- Enhance secret scanning capabilities by adding more regex patterns and support for additional services.
- Optimize documentation generation to include more detailed insights from AI models.

### Long-term Goals
- Integrate with other CI/CD platforms like Jenkins or GitLab for automated pipeline management.
- Extend functionality to support multiple cloud storage providers (AWS S3, Google Cloud Storage).

---

## Contributing

Contributions are welcome! Please read the [CONTRIBUTING.md](./CONTRIBUTING.md) file before getting started. Follow the guidelines and submit your pull requests.

1. Fork this repository.
2. Create a new branch for your changes:
   ```bash
   git checkout -b feature/new-feature-name
   ```
3. Commit and push your changes to your fork.
4. Open a pull request against the main `master` branch of this repository.

---

## License

This project is licensed under the MIT License. See the [LICENSE](./LICENSE) file for more details.

---

## Author

**GitHub Portfolio Builder** was created by [Your Name]. For questions, issues, or contributions, feel free to reach out via GitHub.

---

## 🔐 Environment Variables

This repository originally contained hard-coded secrets. They were
automatically detected and **replaced with placeholders** before upload —
nothing sensitive was pushed to GitHub.

| Variable | Type detected |
|----------|---------------|
| `PRIVATE_EC_KEY` | Private EC Key |
| `PRIVATE_RSA_KEY` | Private RSA Key |

### How to run this project

1. Copy the example env file:
   ```bash
   cp .env.example .env
   ```
2. Open `.env` and fill in your own real values for the variables above.
3. Make sure your code reads them from the environment (e.g. `os.environ["PRIVATE_RSA_KEY"]` in Python, or `process.env.PRIVATE_RSA_KEY` in Node) instead of the hard-coded values that were removed.
4. `.env` is already git-ignored — never commit your real secrets.
