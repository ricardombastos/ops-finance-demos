import subprocess

from engine.config import repo_root

TEXT_SUFFIXES = {".py", ".md", ".yaml", ".yml", ".sql", ".json", ".toml", ".txt"}
THIS_FILE = "tests/test_copy_rules.py"


def _files():
    """Every text file that is or could be committed: the repo is public, so docs count as much as code, and a new demo
    counts before its first commit."""
    root = repo_root()
    listed = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=root, capture_output=True, text=True, check=True).stdout
    for name in listed.splitlines():
        if "/zz_" in name:  # a throwaway demo another test is making right now
            continue
        path = root / name
        if path.is_file() and path.suffix in TEXT_SUFFIXES and name != THIS_FILE:
            yield path


def test_no_em_dashes():
    for path in _files():
        text = path.read_text(encoding="utf-8")
        assert "\u2014" not in text, f"em dash in {path}"


def test_no_past_employer_content():
    for path in _files():
        words = path.read_text(encoding="utf-8").lower()
        assert not any(name in words for name in ("gusto", "btg", "pactual")), f"past employer mention in {path}"


def test_no_litigation_or_regulator_commentary():
    for path in _files():
        text = path.read_text(encoding="utf-8").lower()
        for word in ("lawsuit", "litigation", "vouch", "papermark"):
            assert word not in text, f"'{word}' in {path}"


def test_requirements_are_pinned_and_runtime_only():
    lines = [line.strip() for line in (repo_root() / "requirements.txt").read_text().splitlines() if line.strip()]
    assert all("==" in line for line in lines), lines
    assert not any(line.startswith(("pytest", "playwright")) for line in lines)


def test_a_new_file_is_checked_before_it_is_committed():
    path = repo_root() / "docs" / "new_file_check.md"
    path.write_text("Plain words.\n")
    try:
        assert path in set(_files())
    finally:
        path.unlink()
