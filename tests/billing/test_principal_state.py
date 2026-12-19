from fastapi import Depends, FastAPI, Request
from fastapi.testclient import TestClient

import bintu.api.dependencies as deps


def test_principal_is_stored_on_request_state(monkeypatch):
    monkeypatch.setattr(deps, "verify_supabase_user", lambda request, settings: "user-1")
    app = FastAPI()
    app.state.settings = object()

    @app.get("/probe")
    async def probe(request: Request, principal=Depends(deps.authenticate_principal)):
        return {"same": request.state.bintu_principal is principal}

    response = TestClient(app).get("/probe", headers={"Authorization": "Bearer jwt-token"})
    assert response.status_code == 200
    assert response.json() == {"same": True}
