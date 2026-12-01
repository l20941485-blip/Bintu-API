"""Read-only Control Plane health and readiness diagnostics."""

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from bintu_api.control.registry import (
    get_error_catalog,
    get_features,
    get_tools,
)

CONTROL_PLANE_VERSION = "1.0.0"

router = APIRouter(prefix="/control", tags=["Control Plane"])


@router.get("/health")
def control_health() -> JSONResponse:
    """Return safe aggregate health without exposing validation internals."""
    checks = {
        "registry": "ok",
        "contracts": "ok",
        "errors": "ok",
        "feature_flags": "ok",
    }
    tools_registered = 0

    try:
        tools = get_tools()
        tools_registered = len(tools["tools"])
    except Exception:
        checks["registry"] = "failed"
        checks["contracts"] = "failed"

    try:
        get_features()
    except Exception:
        checks["feature_flags"] = "failed"

    try:
        get_error_catalog()
    except Exception:
        checks["errors"] = "failed"

    registry_loaded = checks["registry"] == "ok"
    registry_valid = all(
        checks[name] == "ok"
        for name in ("registry", "contracts", "errors", "feature_flags")
    )
    status = "ok" if registry_valid else "degraded"
    payload = {
        "status": status,
        "version": CONTROL_PLANE_VERSION,
        "registry_loaded": registry_loaded,
        "tools_registered": tools_registered,
        "registry_validation": "ok" if checks["registry"] == "ok" else "failed",
        "contract_validation": "ok" if checks["contracts"] == "ok" else "failed",
        "checks": checks,
    }
    return JSONResponse(
        status_code=200 if status == "ok" else 503,
        content=payload,
    )
