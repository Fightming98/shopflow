"""TEST-060：健康检查返回 200。"""

import pytest
from fastapi.testclient import TestClient


@pytest.mark.api
def test_health_check_returns_ok(client: TestClient) -> None:
    response = client.get("/api/v1/health")

    # 响应必须严格符合 API-028，避免运维探针依赖多余字段。
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": "1.0.0"}
