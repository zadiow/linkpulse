from datetime import UTC, datetime, timedelta

CHROME = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)


def register_and_token(test_client, email="alex@example.com"):
    response = test_client.post(
        "/api/v1/workspace/auth/register",
        json={
            "firstName": "Alex",
            "lastName": "Morgan",
            "email": email,
            "password": "pass12345",
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["user"]["email"] == email
    assert body["user"]["firstName"] == "Alex"
    assert body["user"]["lastName"] == "Morgan"
    assert body["user"]["username"]
    headers = {"Authorization": f"Bearer {body['access_token']}"}
    return headers, body["user"]


def test_workspace_auth_register_login_and_me(client):
    test_client, _factory = client
    headers, user = register_and_token(test_client)

    duplicate = test_client.post(
        "/api/v1/workspace/auth/register",
        json={
            "firstName": "Alex",
            "lastName": "Other",
            "email": "alex@example.com",
            "password": "pass12345",
        },
    )
    assert duplicate.status_code == 409
    assert isinstance(duplicate.json()["detail"], str)
    assert duplicate.json()["field"] == "email"

    login = test_client.post(
        "/api/v1/workspace/auth/login",
        json={"email": "alex@example.com", "password": "pass12345"},
    )
    assert login.status_code == 200
    assert login.json()["user"]["id"] == user["id"]

    bad_login = test_client.post(
        "/api/v1/workspace/auth/login",
        json={"email": "alex@example.com", "password": "wrong-password"},
    )
    assert bad_login.status_code == 401
    assert isinstance(bad_login.json()["detail"], str)

    me = test_client.get("/api/v1/workspace/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["id"] == user["id"]

    same_username = test_client.post(
        "/api/v1/workspace/auth/register",
        json={
            "firstName": "Alex",
            "lastName": "Morgan",
            "email": "alex2@example.com",
            "password": "pass12345",
        },
    )
    assert same_username.status_code == 201
    assert same_username.json()["user"]["username"] != user["username"]


def test_workspace_links_crud_and_validation(client):
    test_client, _factory = client
    headers, _user = register_and_token(test_client)

    assert test_client.get("/api/v1/workspace/links").status_code == 401

    check_free = test_client.get(
        "/api/v1/workspace/links/check-alias",
        headers=headers,
        params={"alias": "my-launch"},
    )
    assert check_free.status_code == 200
    assert check_free.json() == {
        "alias": "my-launch",
        "available": True,
        "reason": None,
    }

    check_reserved = test_client.get(
        "/api/v1/workspace/links/check-alias",
        headers=headers,
        params={"alias": "links"},
    )
    assert check_reserved.json()["available"] is False

    expires_at = (datetime.now(UTC) + timedelta(days=3)).isoformat()
    created = test_client.post(
        "/api/v1/workspace/links",
        headers=headers,
        json={
            "destinationUrl": "https://example.com/landing",
            "alias": "my-launch",
            "maxClicks": 5,
            "expiresAt": expires_at,
        },
    )
    assert created.status_code == 201
    link = created.json()
    assert link["alias"] == "my-launch"
    assert link["code"] == "my-launch"
    assert link["destinationUrl"] == "https://example.com/landing"
    assert link["clicks"] == 0
    assert link["maxClicks"] == 5
    assert link["status"] == "ACTIVE"
    assert link["shortUrl"].endswith("/my-launch")

    listing = test_client.get("/api/v1/workspace/links", headers=headers)
    assert listing.status_code == 200
    assert isinstance(listing.json(), list)
    assert len(listing.json()) == 1

    taken = test_client.get(
        "/api/v1/workspace/links/check-alias",
        headers=headers,
        params={"alias": "my-launch"},
    )
    assert taken.json()["available"] is False

    by_id = test_client.get(
        f"/api/v1/workspace/links/{link['id']}",
        headers=headers,
    )
    assert by_id.status_code == 200
    assert by_id.json()["id"] == link["id"]

    by_alias = test_client.get(
        "/api/v1/workspace/links/my-launch",
        headers=headers,
    )
    assert by_alias.status_code == 200
    assert by_alias.json()["id"] == link["id"]

    duplicate = test_client.post(
        "/api/v1/workspace/links",
        headers=headers,
        json={"destinationUrl": "https://example.com", "alias": "my-launch"},
    )
    assert duplicate.status_code == 409
    assert isinstance(duplicate.json()["detail"], str)
    assert duplicate.json()["field"] == "alias"

    bad_url = test_client.post(
        "/api/v1/workspace/links",
        headers=headers,
        json={"destinationUrl": "http://localhost:8000/loop"},
    )
    assert bad_url.status_code == 422
    assert isinstance(bad_url.json()["detail"], str)
    assert bad_url.json()["field"] == "destinationUrl"

    short_alias = test_client.post(
        "/api/v1/workspace/links",
        headers=headers,
        json={"destinationUrl": "https://example.com", "alias": "ab"},
    )
    assert short_alias.status_code == 422
    assert isinstance(short_alias.json()["detail"], str)

    disabled = test_client.patch(
        f"/api/v1/workspace/links/{link['id']}",
        headers=headers,
        json={"status": "DISABLED"},
    )
    assert disabled.status_code == 200
    assert disabled.json()["status"] == "DISABLED"
    gone = test_client.get("/my-launch", follow_redirects=False)
    assert gone.status_code == 410

    enabled = test_client.patch(
        f"/api/v1/workspace/links/{link['id']}",
        headers=headers,
        json={"status": "ACTIVE"},
    )
    assert enabled.json()["status"] == "ACTIVE"
    redirected = test_client.get(
        "/my-launch",
        follow_redirects=False,
        headers={"User-Agent": CHROME},
    )
    assert redirected.status_code == 302
    assert redirected.headers["location"] == "https://example.com/landing"

    updated = test_client.patch(
        f"/api/v1/workspace/links/{link['id']}",
        headers=headers,
        json={
            "destinationUrl": "https://example.com/updated",
            "maxClicks": None,
            "expiresAt": None,
        },
    )
    assert updated.status_code == 200
    assert updated.json()["destinationUrl"] == "https://example.com/updated"
    assert updated.json()["maxClicks"] is None
    assert updated.json()["expiresAt"] is None

    other_headers, _ = register_and_token(
        test_client,
        email="other@example.com",
    )
    forbidden = test_client.get(
        f"/api/v1/workspace/links/{link['id']}",
        headers=other_headers,
    )
    assert forbidden.status_code == 403
    missing = test_client.get(
        "/api/v1/workspace/links/nonexistent",
        headers=headers,
    )
    assert missing.status_code == 404

    deleted = test_client.delete(
        f"/api/v1/workspace/links/{link['id']}",
        headers=headers,
    )
    assert deleted.status_code == 200
    assert deleted.json() == {"deleted": True, "id": link["id"]}
    assert (
        test_client.get(
            f"/api/v1/workspace/links/{link['id']}",
            headers=headers,
        ).status_code
        == 404
    )
    assert (
        test_client.get(
            "/api/v1/workspace/links/my-launch",
            headers=headers,
        ).status_code
        == 404
    )
    check_deleted = test_client.get(
        "/api/v1/workspace/links/check-alias",
        headers=headers,
        params={"alias": "my-launch"},
    )
    assert check_deleted.status_code == 200
    assert check_deleted.json()["available"] is False
    recreate = test_client.post(
        "/api/v1/workspace/links",
        headers=headers,
        json={
            "destinationUrl": "https://example.com/other",
            "alias": "my-launch",
        },
    )
    assert recreate.status_code == 409
    assert recreate.json()["field"] == "alias"


def test_workspace_analytics_endpoints(client):
    test_client, _factory = client
    headers, _user = register_and_token(test_client)

    expires_at = (datetime.now(UTC) + timedelta(days=2)).isoformat()
    first = test_client.post(
        "/api/v1/workspace/links",
        headers=headers,
        json={
            "destinationUrl": "https://example.com/one",
            "alias": "firstlink",
            "expiresAt": expires_at,
        },
    ).json()
    second = test_client.post(
        "/api/v1/workspace/links",
        headers=headers,
        json={
            "destinationUrl": "https://example.com/two",
            "alias": "secondlink",
        },
    ).json()

    for code in ("firstlink", "firstlink", "secondlink"):
        response = test_client.get(
            f"/{code}",
            follow_redirects=False,
            headers={
                "User-Agent": CHROME,
                "Referer": "https://t.co/something",
            },
        )
        assert response.status_code == 302

    summary = test_client.get(
        "/api/v1/workspace/analytics/summary",
        headers=headers,
        params={"range": "7d"},
    )
    assert summary.status_code == 200
    body = summary.json()
    assert body["totalClicks"] == 3
    assert body["clicksToday"] == 3
    assert body["activeLinks"] == 2
    assert body["expiringSoon"] == 1
    assert body["hasAnyClicks"] is True
    assert isinstance(body["changePct"], (int, float))

    scoped = test_client.get(
        "/api/v1/workspace/analytics/summary",
        headers=headers,
        params={"range": "7d", "link_id": second["id"]},
    )
    assert scoped.status_code == 200
    assert scoped.json()["totalClicks"] == 1

    series = test_client.get(
        "/api/v1/workspace/analytics/timeseries",
        headers=headers,
        params={"range": "24h", "group_by": "hour"},
    )
    assert series.status_code == 200
    points = series.json()
    assert len(points) == 24
    assert all("label" in p and "clicks" in p for p in points)
    assert sum(p["clicks"] for p in points) == 3

    for dimension in ("browser", "os", "device", "country", "referrer"):
        response = test_client.get(
            "/api/v1/workspace/analytics/breakdown",
            headers=headers,
            params={"dimension": dimension, "range": "7d"},
        )
        assert response.status_code == 200
        rows = response.json()
        assert all({"name", "value"} <= set(row) for row in rows)

    browsers = test_client.get(
        "/api/v1/workspace/analytics/breakdown",
        headers=headers,
        params={"dimension": "browser", "range": "7d"},
    ).json()
    assert {"name": "Chrome", "value": 3} in browsers

    referrers = test_client.get(
        "/api/v1/workspace/analytics/breakdown",
        headers=headers,
        params={"dimension": "referrer", "range": "7d"},
    ).json()
    assert {"name": "X / Twitter", "value": 3} in referrers

    top_links = test_client.get(
        "/api/v1/workspace/analytics/top-links",
        headers=headers,
        params={"range": "7d"},
    )
    assert top_links.status_code == 200
    assert top_links.json()[0]["id"] == first["id"]
    assert top_links.json()[0]["clicks"] == 2

    recent = test_client.get(
        "/api/v1/workspace/analytics/recent-clicks",
        headers=headers,
        params={"limit": 10},
    )
    assert recent.status_code == 200
    clicks = recent.json()
    assert len(clicks) == 3
    assert clicks[0]["linkId"] == second["id"]
    assert clicks[0]["alias"] == "secondlink"
    for click in clicks:
        assert {
            "id",
            "linkId",
            "alias",
            "timestamp",
            "country",
            "flag",
            "browser",
            "referrer",
        } <= set(click)

    legacy_list = test_client.get("/api/v1/links", headers=headers)
    assert legacy_list.status_code == 200
    assert legacy_list.json()["total"] == 2
