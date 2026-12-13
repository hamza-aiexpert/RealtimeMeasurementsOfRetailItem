# Contributing to Retail Measure

Thanks for taking the time to improve Retail Measure. This guide covers the development
workflow and what a good contribution looks like.

## Reporting bugs and requesting features

- Search the existing issues before opening a new one.
- Use the bug report or feature request template.
- For a bug, include the steps to reproduce it, the expected and actual behaviour, your
  operating system, Python version and, when possible, a sample image.

Please do not report security vulnerabilities in a public issue. See [SECURITY.md](SECURITY.md).

## Development setup

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev,gui]"
pytest
```

The GUI extra is only needed to run the desktop application. The test suite and the command
line work without it.

## Guidelines

- Keep the measurement pipeline free of trained models, GPU requirements and network calls.
- Add or update tests for behaviour changes. Run `pytest` before opening a pull request.
- Keep pull requests focused. Separate refactoring from behaviour changes.
- Follow the existing style: standard library and NumPy/OpenCV where they fit, clear names,
  small modules and comments only where the reason is not obvious.
- Update the documentation when user-facing behaviour changes.

## Pull request checklist

- [ ] The change has a clear purpose and a short description.
- [ ] Tests cover the new or changed behaviour.
- [ ] `pytest` passes locally.
- [ ] Documentation and the changelog are updated when needed.
- [ ] No generated files, build output, credentials or personal data are included.

## License

By contributing, you agree that your contributions are licensed under the
[MIT License](LICENSE).
