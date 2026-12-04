# Contributing Guidelines

First off, thanks for considering to contribute to this project!

These are mostly guidelines, not rules. Use your best judgment, and feel free to propose changes to this document in a pull request.

## Git hooks

We use git hooks through [pre-commit](https://pre-commit.com/) to enforce and automatically check some "rules". Please install it before to push any commit.

See the relevant configuration file: `.pre-commit-config.yaml`.

## Code Style

Make sure your code *roughly* follows [PEP-8](https://www.python.org/dev/peps/pep-0008/) and keeps things consistent with the rest of the code:

- docstrings: [sphinx-style](https://sphinx-rtd-tutorial.readthedocs.io/en/latest/docstrings.html#the-sphinx-docstring-format) is used to write technical documentation.
- formatting, sorted imports and linting: [ruff](https://docs.astral.sh/ruff/) formats the code without debate and fixes what it can.
- QGIS-specific checks: [flake8](https://flake8.pycqa.org/en/latest/) with [flake8-qgis](https://github.com/GispoCoding/flake8-qgis), limited to fatal errors and QGIS rules.
