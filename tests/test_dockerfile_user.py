from pathlib import Path


def test_dockerfile_runs_as_non_root():
    lines = Path("Dockerfile").read_text().splitlines()
    users = [line.split()[1] for line in lines if line.strip().upper().startswith("USER ")]
    assert users, "Dockerfile must set a USER"
    assert users[-1] not in {"root", "0"}
