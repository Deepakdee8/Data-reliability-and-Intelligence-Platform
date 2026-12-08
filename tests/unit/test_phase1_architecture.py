"""Phase 1 architectural invariant, security redaction, and RBAC unit tests."""

from __future__ import annotations

import ast
from pathlib import Path

from connectedops.api.container import get_container
from connectedops.api.main import create_app
from connectedops.core.auth import IapJwtAuthStrategy, LocalHeaderAuthStrategy
from connectedops.core.exceptions import AuthorizationError
from connectedops.core.redactor import SecretRedactor
from connectedops.domain.enums import Role
from fastapi.testclient import TestClient

BACKEND_PKG = Path(__file__).resolve().parents[2] / "backend" / "src" / "connectedops"
FORBIDDEN_LLM_IMPORTS = ("google.adk", "google.genai", "vertexai")


def test_hexagonal_boundary_deterministic_layers_never_import_llm_sdks() -> None:
    """INV-01: domain, ports, and deterministic services must never import LLM SDKs."""
    for layer in ("domain", "ports", "services"):
        layer_dir = BACKEND_PKG / layer
        for py_file in layer_dir.rglob("*.py"):
            tree = ast.parse(py_file.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    names = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module:
                    names = [node.module]
                else:
                    continue
                for mod in names:
                    for forbidden in FORBIDDEN_LLM_IMPORTS:
                        assert not mod.startswith(forbidden), (
                            f"INV-01 violation: {py_file} imports '{mod}'"
                        )


def test_secret_redactor_scrubs_tokens_keys_and_pii() -> None:
    """SecretRedactor must mask Bearer tokens, API keys, and sensitive customer fields."""
    sample_text = "Authorization: Bearer abc123.xyz987 key=AIzaSyDummyKeyValue1234567890123456789"
    redacted_text = SecretRedactor.redact_text(sample_text)
    assert "abc123.xyz987" not in redacted_text
    assert "AIzaSyDummy" not in redacted_text

    payload = {
        "customer_unique_id": "raw-id-123",
        "customer_zip_code_prefix": "01037",
        "nested": [{"token": "secret-tok", "safe": "ok"}],
    }
    redacted = SecretRedactor.redact_mapping(payload)
    assert redacted["customer_unique_id"] == "[REDACTED]"
    assert redacted["customer_zip_code_prefix"] == "[REDACTED]"
    assert redacted["nested"][0]["token"] == "[REDACTED]"
    assert redacted["nested"][0]["safe"] == "ok"


def test_auth_strategies_and_rbac_guard() -> None:
    """LocalHeaderAuthStrategy parses roles; IapJwt fails closed; Viewer blocked on sync."""
    local = LocalHeaderAuthStrategy()
    ctx = local.authenticate(user_header="u1", role_header="OperationsLead", iap_jwt=None)
    assert ctx.role == Role.OPERATIONS_LEAD

    iap = IapJwtAuthStrategy()
    try:
        iap.authenticate(user_header=None, role_header=None, iap_jwt=None)
        raise AssertionError("Expected AuthorizationError for missing IAP JWT")
    except AuthorizationError:
        pass

    app = create_app()

    class _StubGraphService:
        async def sync_graph(self, correlation_id: str):  # pragma: no cover
            return {
                "graph_version": "gv-test",
                "correlation_id": correlation_id,
                "nodes_upserted": 1,
                "edges_upserted": 0,
                "quality_issues_recorded": 0,
                "degraded_sources": [],
            }

    class _StubContainer:
        graph_service = _StubGraphService()

    app.dependency_overrides[get_container] = lambda: _StubContainer()
    client = TestClient(app)

    resp_viewer = client.post(
        "/api/v1/graph/sync",
        headers={"X-ConnectedOps-User": "guest", "X-ConnectedOps-Role": "Viewer"},
    )
    assert resp_viewer.status_code == 403

    resp_eng = client.post(
        "/api/v1/graph/sync",
        headers={"X-ConnectedOps-User": "maya", "X-ConnectedOps-Role": "DataOpsEngineer"},
    )
    assert resp_eng.status_code == 200
    assert "X-Correlation-ID" in resp_eng.headers
