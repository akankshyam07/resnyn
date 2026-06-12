"""Static repository safety checks."""

from pathlib import Path


def test_gitignore_keeps_env_files_private_but_allows_example():
    gitignore = Path(".gitignore").read_text(encoding="utf-8").splitlines()

    assert ".env" in gitignore
    assert ".env.*" in gitignore
    assert "!.env.example" in gitignore
    assert "outputs/" in gitignore
    assert "memory/db/" in gitignore
