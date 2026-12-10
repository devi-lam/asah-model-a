"""Pengujian unit & kontrak API Model A (tanpa panggilan jaringan ke Gemini)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import jsonschema
import pytest
from fastapi.testclient import TestClient

MODEL_DIR = Path(__file__).resolve().parent
REPO_DIR = MODEL_DIR.parents[1]
if str(MODEL_DIR) not in sys.path:
    sys.path.insert(0, str(MODEL_DIR))

import genai_insight  # noqa: E402
import main as api_main  # noqa: E402
import sentra_features as sf  # noqa: E402


RESPONSE_SCHEMA = json.loads(
    (REPO_DIR / "data" / "handoff" / "02_brief_model" / "kontrak_api" / "model_a_response.schema.json")
    .read_text(encoding="utf-8")
)


def _dummy_bundle() -> dict:
    return {
        "model_tag": "lgbm-poisson-v1-test",
        "model": None,
        "use_model": {"laris": False, "sedang": False, "jarang": False},
        "ratio": {"laris": 1.0, "sedang": 1.0, "jarang": 1.0},
        "q": sf.MA7_Q,
    }


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(api_main, "bundle", _dummy_bundle())
    monkeypatch.delenv("MODEL_A_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    return TestClient(api_main.app)


@pytest.mark.parametrize("point,lower,upper", [
    (0.0, 0.0, 0.0),
    (0.03, 0.0, 0.03),
    (0.04, 0.0, 0.04),
    (0.04, 0.04, 0.04),
    (10.71, 2.15, 28.13),
    (100.01, 50.0, 150.05),
])
def test_allocate_daily_invariants(point, lower, upper):
    days = sf.allocate_daily(point, lower, upper, horizon=7)
    assert len(days) == 7
    assert round(sum(p for p, _, _ in days), 2) == round(point, 2)
    assert round(sum(lo for _, lo, _ in days), 2) == round(lower, 2)
    assert round(sum(hi for _, _, hi in days), 2) == round(upper, 2)
    for p, lo, hi in days:
        assert 0.0 <= lo <= p <= hi


def test_v1_forecast_matches_response_json_schema(client):
    payload = {
        "request_id": "req-schema-001",
        "as_of_date": "2026-10-05",
        "timezone": "Asia/Makassar",
        "horizon_days": 7,
        "target": "quantity",
        "series": [
            {
                "product_id": "11111111-1111-4111-8111-111111111111",
                "history": [0, 0, 0, 0, 0, 0, 0.04],
                "first_sale_date": "2025-11-01",
                "category": "Barang",
                "demand_group": "sedang",
            },
            {
                "product_id": "22222222-2222-4222-8222-222222222222",
                "history": [-1, 2],  # tidak valid -> harus masuk errors[] berformat kontrak
            },
        ],
    }
    resp = client.post("/v1/forecast", json=payload)
    assert resp.status_code == 200
    body = resp.json()
    jsonschema.validate(instance=body, schema=RESPONSE_SCHEMA)
    assert len(body["predictions"]) == 1
    assert len(body["errors"]) == 1
    assert body["errors"][0]["code"] == "INVALID_HISTORY"
    assert "message" in body["errors"][0]
    for day in body["predictions"][0]["daily"]:
        assert 0.0 <= day["lower"] <= day["point"] <= day["upper"]


def test_predict_model_a_alias_works(client):
    payload = {
        "request_id": "req-alias-001",
        "as_of_date": "2026-10-05",
        "horizon_days": 7,
        "series": [{"product_id": "11111111-1111-4111-8111-111111111111", "history": [1, 2, 3]}],
    }
    assert client.post("/predict/model_a", json=payload).status_code == 200
    assert client.post("/predict", json=payload).status_code == 200


def test_api_key_auth_enforced_when_configured(client, monkeypatch):
    token = "k" * 24
    monkeypatch.setenv("MODEL_A_API_KEY", token)
    payload = {
        "request_id": "req-auth-001",
        "as_of_date": "2026-10-05",
        "horizon_days": 7,
        "series": [{"product_id": "11111111-1111-4111-8111-111111111111", "history": [1, 2]}],
    }
    assert client.get("/health").status_code == 200
    assert client.post("/v1/forecast", json=payload).status_code == 401
    assert client.post("/v1/forecast", json=payload, headers={"X-API-Key": "wrong"}).status_code == 401
    assert client.post("/v1/forecast", json=payload, headers={"X-API-Key": token}).status_code == 200


def test_insight_skips_gemini_when_all_items_invalid(client, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g" * 24)

    def _must_not_call(*_args, **_kwargs):
        raise AssertionError("Gemini tidak boleh dipanggil saat prediksi kosong")

    monkeypatch.setattr(genai_insight.requests, "post", _must_not_call)
    payload = {
        "request_id": "req-empty-001",
        "as_of_date": "2026-10-05",
        "horizon_days": 7,
        "series": [{"product_id": "bad-item", "history": [-5]}],
    }
    resp = client.post("/insight/model_a", json=payload)
    assert resp.status_code == 200
    body = resp.json()
    assert body["insight_source"] == "template"
    assert body["predictions"] == []
    assert body["errors"][0]["code"] == "INVALID_HISTORY"


def test_genai_uses_gemini_35_flash_lite_without_temperature_and_skips_thought(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g" * 24)
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    captured = {}

    class _FakeResp:
        def raise_for_status(self):
            pass

        def json(self):
            return {
                "candidates": [{
                    "content": {
                        "parts": [
                            {"text": "ringkasan berpikir internal", "thought": True},
                            {"text": "Prioritaskan stok Pakan Kucing minggu depan."},
                        ]
                    }
                }]
            }

    def _fake_post(url, *, headers, json, timeout):
        captured["url"] = url
        captured["json"] = json
        return _FakeResp()

    monkeypatch.setattr(genai_insight.requests, "post", _fake_post)
    out = genai_insight.generate_insight(
        [{"name": "Pakan Kucing", "point": 12.0, "lower": 8.0, "upper": 18.0, "method": "model", "warnings": []}],
        store_name="Bugis Petshop",
    )
    assert out["source"] == "llm"
    assert out["model"] == "gemini-3.5-flash-lite"
    assert "gemini-3.5-flash-lite:generateContent" in captured["url"]
    assert "temperature" not in captured["json"]["generationConfig"]
    assert out["insight"] == "Prioritaskan stok Pakan Kucing minggu depan."

