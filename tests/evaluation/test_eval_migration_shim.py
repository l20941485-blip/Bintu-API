from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SHIM = REPO_ROOT / "standalone" / "bootstrap" / "00_supabase_compat.sql"
RUN_MIGRATIONS = REPO_ROOT / "standalone" / "bootstrap" / "run-migrations.sh"


def test_eval_compat_shim_has_no_psql_only_syntax():
    sql = SHIM.read_text(encoding="utf-8")
    assert ":'auth_admin_password'" not in sql
    assert "\\gexec" not in sql


def test_eval_compat_shim_creates_auth_admin_role_with_password():
    sql = SHIM.read_text(encoding="utf-8")
    assert "CREATE ROLE supabase_auth_admin" in sql
    assert "PASSWORD 'bintu_auth'" in sql


def test_migration_runner_applies_auth_password_after_shim():
    shell = RUN_MIGRATIONS.read_text(encoding="utf-8")
    shim_position = shell.find("run_psql -v auth_admin_password")
    password_position = shell.find(
        "-c \"ALTER ROLE supabase_auth_admin WITH LOGIN PASSWORD :'auth_admin_password'\"",
    )
    assert shim_position >= 0
    assert password_position > shim_position
