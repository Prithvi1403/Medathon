"""Tests for Resource-Efficient Advanced Surgical Imaging Upgrade (Phases B-I)."""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.ultrasound_input.openigtl import OpenIGTLinkInputAdapter


def test_openigtl_stub_and_baseline_comparison_and_cache():
    with pytest.raises(NotImplementedError):
        OpenIGTLinkInputAdapter().read_frame(0)

    with TestClient(app) as client:
        adapters = client.get("/api/ultrasound/adapters").json()
        names = {a["name"] for a in adapters["adapters"]}
        assert "OpenIGTLinkInputAdapter" in names
        assert adapters["hardware_connected"] is False

        # Snapshot 1st call (cold or warm) & 2nd call (must be cache_hit=True)
        s1 = client.get("/api/ultrasound/frame-snapshot/BRATIOUS-001/0").json()
        assert s1["expert_available"] is True
        assert s1["is_synthetic"] is False
        s2 = client.get("/api/ultrasound/frame-snapshot/BRATIOUS-001/0").json()
        assert s2["cache_hit"] is True

        # Save Baseline vs. Comparison & verify Timeline event
        comp = client.post(
            "/api/ultrasound/baseline-comparison",
            json={
                "baseline_sequence_id": "BRATIOUS-001",
                "baseline_frame_index": 0,
                "comparison_sequence_id": "BRATIOUS-001",
                "comparison_frame_index": 3,
                "reviewer_name": "Dr. Benchmark",
                "notes": "Baseline vs frame 4 comparison",
            },
        )
        assert comp.status_code == 201
        assert comp.json()["saved"] is True
        assert "do not prove residual cancer" in comp.json()["caveat"]

        timeline = client.get("/api/timeline").json()
        assert any(e["event_type"] == "baseline_vs_comparison_saved" for e in timeline)
