from datetime import UTC, datetime, timedelta

CHROME = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)


def test_root_health_and_readiness(client):
    test_client, _factory = client

    root = test_client.get("/")
    assert root.status_code == 200
    assert root.json()["docs"] == "/docs"

    health_legacy = test_client.get("/health")
    assert health_legacy.status_code == 200
    assert health_legacy.json()["status"] == "healthy"

    health_v1 = test_client.get("/api/v1/health")
    assert health_v1.status_code == 200
    assert health_v1.json() == {"status": "ok"}

    ready = test_client.get("/api/v1/health/ready")
    assert ready.status_code == 200
    assert ready.json() == {"status": "ready", "database": "ok"}


def test_openapi_registers_all_expected_endpoints(client):
    test_client, _factory = client
    spec = test_client.get("/openapi.json")
    assert spec.status_code == 200
    paths = spec.json()["paths"]

    expected = {
        "/": {"get"},
        "/health": {"get"},
        "/api/v1/health": {"get"},
        "/api/v1/health/ready": {"get"},
        "/api/v1/auth/register": {"post"},
        "/api/v1/auth/login": {"post"},
        "/api/v1/auth/me": {"get"},
        "/api/v1/links": {"post", "get"},
        "/api/v1/links/{code}/stats": {"get"},
        "/api/v1/links/{code}/qr": {"get"},
        "/api/v1/links/{code}": {"patch", "delete"},
        "/api/v1/workspace/auth/register": {"post"},
        "/api/v1/workspace/auth/login": {"post"},
        "/api/v1/workspace/auth/me": {"get"},
        "/api/v1/workspace/links/check-alias": {"get"},
        "/api/v1/workspace/links": {"get", "post"},
        "/api/v1/workspace/links/{ref}": {"get", "patch", "delete"},
        "/api/v1/workspace/analytics/summary": {"get"},
        "/api/v1/workspace/analytics/timeseries": {"get"},
        "/api/v1/workspace/analytics/breakdown": {"get"},
        "/api/v1/workspace/analytics/top-links": {"get"},
        "/api/v1/workspace/analytics/recent-clicks": {"get"},
        "/{code}": {"get"},
    }
    for path, methods in expected.items():
        assert path in paths, f"Missing path in OpenAPI: {path}"
        registered = {m.lower() for m in paths[path]}
        assert (
            methods <= registered
        ), f"Missing {methods - registered} on {path}"


def test_full_lifecycle_soft_delete_and_alias_rename(client):
    test_client, _factory = client

    # Core auth flow
    reg = test_client.post(
        "/api/v1/auth/register",
        json={
            "username": "e2e_user",
            "email": "e2e@example.com",
            "password": "securepassword123",
        },
    )
    assert reg.status_code == 201
    login = test_client.post(
        "/api/v1/auth/login",
        json={"email": "e2e@example.com", "password": "securepassword123"},
    )
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert (
        test_client.get("/api/v1/auth/me", headers=headers).status_code == 200
    )
    assert (
        test_client.get(
            "/api/v1/workspace/auth/me", headers=headers
        ).status_code
        == 200
    )

    # Create two workspace links
    expires = (datetime.now(UTC) + timedelta(days=3)).isoformat()
    first = test_client.post(
        "/api/v1/workspace/links",
        headers=headers,
        json={
            "destinationUrl": "https://example.com/first",
            "alias": "e2e-first",
            "expiresAt": expires,
            "maxClicks": 2,
        },
    )
    assert first.status_code == 201
    first_id = first.json()["id"]

    second = test_client.post(
        "/api/v1/workspace/links",
        headers=headers,
        json={
            "destinationUrl": "https://example.com/second",
            "alias": "e2e-second",
        },
    )
    assert second.status_code == 201
    second_id = second.json()["id"]

    # Hit first link twice (hits quota), third hit must return 410 Gone
    for _ in range(2):
        r = test_client.get(
            "/e2e-first",
            follow_redirects=False,
            headers={"User-Agent": CHROME, "Referer": "https://github.com/"},
        )
        assert r.status_code == 302
        assert r.headers["location"] == "https://example.com/first"
    gone = test_client.get("/e2e-first", follow_redirects=False)
    assert gone.status_code == 410

    # Cannot lower maxClicks below recorded click count via workspace API
    lower = test_client.patch(
        f"/api/v1/workspace/links/{first_id}",
        headers=headers,
        json={"maxClicks": 1},
    )
    assert lower.status_code == 422
    assert lower.json()["field"] == "maxClicks"

    # Check QR + stats on core API
    assert (
        test_client.get(
            "/api/v1/links/e2e-first/stats", headers=headers
        ).json()["total_clicks"]
        == 2
    )
    qr = test_client.get("/api/v1/links/e2e-first/qr", headers=headers)
    assert qr.status_code == 200
    assert qr.headers["content-type"] == "image/png"

    # Hit second link once
    assert (
        test_client.get(
            "/e2e-second",
            follow_redirects=False,
            headers={"User-Agent": CHROME},
        ).status_code
        == 302
    )

    # Confirm analytics include both (total = 3)
    summary_before = test_client.get(
        "/api/v1/workspace/analytics/summary",
        headers=headers,
        params={"range": "7d"},
    )
    assert summary_before.status_code == 200
    assert summary_before.json()["totalClicks"] == 3

    # Soft-delete first link via workspace API
    deleted = test_client.delete(
        f"/api/v1/workspace/links/{first_id}", headers=headers
    )
    assert deleted.status_code == 200
    assert deleted.json() == {"deleted": True, "id": first_id}
    assert (
        test_client.get("/e2e-first", follow_redirects=False).status_code
        == 404
    )

    # Analytics exclude soft-deleted link (only second link's 1 click remains)
    summary_after = test_client.get(
        "/api/v1/workspace/analytics/summary",
        headers=headers,
        params={"range": "7d"},
    )
    assert summary_after.json()["totalClicks"] == 1
    top_after = test_client.get(
        "/api/v1/workspace/analytics/top-links",
        headers=headers,
        params={"range": "7d"},
    ).json()
    assert [row["id"] for row in top_after] == [second_id]
    recent_after = test_client.get(
        "/api/v1/workspace/analytics/recent-clicks",
        headers=headers,
        params={"limit": 10},
    ).json()
    assert len(recent_after) == 1
    assert recent_after[0]["linkId"] == second_id

    # Cannot rename second link to soft-deleted link's alias
    rename_conflict = test_client.patch(
        f"/api/v1/workspace/links/{second_id}",
        headers=headers,
        json={"alias": "e2e-first"},
    )
    assert rename_conflict.status_code == 409
    assert rename_conflict.json()["field"] == "alias"

    # Valid alias rename succeeds and old alias 404s while new redirects
    rename_ok = test_client.patch(
        f"/api/v1/workspace/links/{second_id}",
        headers=headers,
        json={"alias": "e2e-renamed"},
    )
    assert rename_ok.status_code == 200
    assert rename_ok.json()["alias"] == "e2e-renamed"
    assert (
        test_client.get("/e2e-second", follow_redirects=False).status_code
        == 404
    )
    assert (
        test_client.get("/e2e-renamed", follow_redirects=False).status_code
        == 302
    )
