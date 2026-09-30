"""Legacy backend-rendered public pages are intentionally removed.

The React/Vite app is the user-facing frontend. The FastAPI service keeps API
and data endpoints only; old HTML page routes should not keep rendering stale UI.
"""


def test_legacy_public_get_pages_are_removed(client):
    """Legacy 后端渲染页已移除。

    M12 前端 SPA 托管后，这些路径返回 index.html（200）或 404（无 dist 时）。
    重点：不再返回旧 HTML 页面内容。
    """
    from pathlib import Path
    web_dist = Path(__file__).resolve().parents[2] / "apps" / "web" / "dist"
    has_spa = web_dist.is_dir()
    removed_paths = [
        "/",
        "/pricing",
        "/checkout/standard",
        "/privacy",
        "/service-terms",
        "/deletion-policy",
        "/policy-center",
        "/same-score-reference",
        "/my-orders",
        "/my-reports",
        "/data-query",
        "/score-line-query",
        "/rank-estimator",
        "/majors-query",
        "/schools-query",
        "/compare-reports",
    ]
    for path in removed_paths:
        resp = client.get(path)
        if has_spa:
            assert resp.status_code == 200, path  # SPA index.html
        else:
            assert resp.status_code == 404, path


def test_public_order_api_is_still_registered(client):
    resp = client.post("/api/public/orders", json={})
    assert resp.status_code in {400, 422}


def test_health_route_still_registered(client):
    resp = client.get("/health")
    assert resp.status_code == 200


def test_portal_api_helpers_are_still_importable():
    from admin.routes.web_public import _build_portal_context, _load_latest_review_result, _resolve_order_from_token

    assert callable(_build_portal_context)
    assert callable(_load_latest_review_result)
    assert callable(_resolve_order_from_token)
