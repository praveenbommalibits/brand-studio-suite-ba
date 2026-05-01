"""Tests for Brand Asset Studio backend."""

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.workers.tasks import store, _mock_parsed_brief, _mock_plan, _mock_asset
from app.brain.canonical_channels import resolve_channel, CHANNELS
from tests.fixtures.briefs import SAMPLE_BRIEF, MINIMAL_BRIEF


# ── API integration tests ───────────────────────────────────────────────────

@pytest.fixture
def client():
    transport = ASGITransport(app=app)
    return AsyncClient(transport=transport, base_url="http://test")


@pytest.mark.asyncio
async def test_healthz(client):
    resp = await client.get("/healthz")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"


@pytest.mark.asyncio
async def test_list_jobs(client):
    resp = await client.get("/api/jobs")
    assert resp.status_code == 200
    data = resp.json()
    assert "items" in data
    assert "total" in data
    assert data["total"] >= 2  # seed jobs


@pytest.mark.asyncio
async def test_get_job(client):
    resp = await client.get("/api/jobs/job_demo01")
    assert resp.status_code == 200
    job = resp.json()
    assert job["id"] == "job_demo01"
    assert job["status"] == "review"
    assert len(job["assets"]) == 11
    assert job["brand_name"] == "Loma Coffee Roasters"
    assert job["parsed_brief"] is not None
    assert job["plan"] is not None


@pytest.mark.asyncio
async def test_get_job_not_found(client):
    resp = await client.get("/api/jobs/nonexistent")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_job_status(client):
    resp = await client.get("/api/jobs/job_demo01/status")
    assert resp.status_code == 200
    data = resp.json()
    assert data["job_id"] == "job_demo01"
    assert data["status"] == "review"
    assert "current_step" in data
    assert "recent_log_entries" in data


@pytest.mark.asyncio
async def test_list_brands(client):
    resp = await client.get("/api/brands")
    assert resp.status_code == 200
    brands = resp.json()
    assert len(brands) >= 1
    assert brands[0]["name"] == "Loma Coffee Roasters"


@pytest.mark.asyncio
async def test_get_brand(client):
    resp = await client.get("/api/brands/brand_loma")
    assert resp.status_code == 200
    brand = resp.json()
    assert brand["name"] == "Loma Coffee Roasters"
    assert len(brand["dominant_palette"]) == 5


@pytest.mark.asyncio
async def test_approve_asset(client):
    job = (await client.get("/api/jobs/job_demo01")).json()
    asset_id = job["assets"][0]["id"]
    resp = await client.post(f"/api/assets/{asset_id}/approve")
    assert resp.status_code == 200
    assert resp.json()["status"] == "approved"


@pytest.mark.asyncio
async def test_reject_asset(client):
    job = (await client.get("/api/jobs/job_demo01")).json()
    asset_id = job["assets"][1]["id"]
    resp = await client.post(f"/api/assets/{asset_id}/reject", json={"reason": "Too dark"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "rejected"
    assert data["rejection_reason"] == "Too dark"


@pytest.mark.asyncio
async def test_download_job(client):
    resp = await client.get("/api/jobs/job_demo01/download")
    assert resp.status_code == 200
    data = resp.json()
    assert "url" in data
    assert "expires_at" in data


@pytest.mark.asyncio
async def test_cancel_job(client):
    resp = await client.post("/api/jobs/job_demo02/cancel")
    assert resp.status_code == 200
    # Restore for other tests
    store.jobs["job_demo02"]["status"] = "awaiting_approval"


# ── Brain module unit tests ─────────────────────────────────────────────────

def test_mock_parsed_brief_loma():
    parsed = _mock_parsed_brief(SAMPLE_BRIEF)
    assert parsed["brand_name"] == "Loma Coffee Roasters"
    assert len(parsed["channels"]) == 5
    assert len(parsed["extracted_palette"]) == 4
    assert len(parsed["constraints"]) == 5
    assert parsed["deadline"] is not None


def test_mock_parsed_brief_other():
    parsed = _mock_parsed_brief("Brand: Acme Corp\nCampaign: Winter Sale")
    assert parsed["brand_name"] == "Northshore Outfitters"  # default fallback
    assert parsed["deadline"] is None


def test_mock_plan():
    parsed = _mock_parsed_brief(SAMPLE_BRIEF)
    plan = _mock_plan(parsed)
    assert plan["total_assets"] == 11  # 4+3+2+1+1
    assert len(plan["tasks"]) == 11
    assert plan["unmet_constraints"] == []
    for task in plan["tasks"]:
        assert len(task["tool_chain"]) == 4
        assert task["tool_chain"][0]["tool_name"] == "remove-bg-v2"
        assert task["tool_chain"][-1]["tool_name"] == "brand-qa-v3"


def test_mock_asset():
    parsed = _mock_parsed_brief(SAMPLE_BRIEF)
    plan = _mock_plan(parsed)
    asset = _mock_asset("test_job", plan["tasks"][0])
    assert asset["channel"] == "Instagram Feed"
    assert asset["status"] == "pending"
    assert 70 <= asset["alignment_score"] <= 98
    assert asset["cost_cents"] == 12  # 2+6+3+1


# ── Canonical channels tests ────────────────────────────────────────────────

def test_resolve_exact():
    spec = resolve_channel("instagram_feed")
    assert spec is not None
    assert spec.canonical_name == "Instagram Feed"
    assert spec.width == 1080


def test_resolve_alias():
    spec = resolve_channel("ig story")
    assert spec is not None
    assert spec.canonical_name == "Instagram Story"


def test_resolve_unknown():
    spec = resolve_channel("tiktok_ad")
    assert spec is None


def test_all_channels_have_specs():
    assert len(CHANNELS) >= 10
    for key, spec in CHANNELS.items():
        assert spec.width > 0
        assert spec.height > 0
