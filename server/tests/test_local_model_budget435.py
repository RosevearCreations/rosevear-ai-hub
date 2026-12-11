from rosevear_ai_hub.local_model_budget435 import GIB, local_advice435, parse_gpu435


def test_435_gpu_metrics_reject_malformed_and_preserve_unknown():
    assert parse_gpu435("6144, 1024, 5000, 27") == [
        {
            "total_bytes": 6144 * 1024**2,
            "used_bytes": 1024 * 1024**2,
            "free_bytes": 5000 * 1024**2,
            "utilization_percent": 27,
        }
    ]
    for value in ("6144, N/A, 5000, 27", "6144, 4000, 4000, 27", "6144, 1, 1, 101"):
        assert parse_gpu435(value) == []


def test_435_local_model_advice_preserves_reserve_and_does_not_route():
    models = [
        {"name": "large", "size_bytes": 8 * GIB},
        {"name": "small", "size_bytes": GIB},
        {"name": "loaded", "size_bytes": 3 * GIB},
    ]
    resident = [{"name": "loaded"}]
    host = {"status": "within_guidelines", "host_memory": {"available_bytes": 4 * GIB}}
    flags = {"inventory_complete": True, "residency_complete": True, "local_endpoint": True}
    result = local_advice435(models, resident, host, **flags)
    assert [row["name"] for row in result["candidates"]] == ["loaded", "small"]
    assert result["automatic_routing"] is False
    assert result["peak_memory_verified"] is False
    assert not local_advice435(models, resident, host, **{**flags, "local_endpoint": False})[
        "candidates"
    ]
    assert not local_advice435(models, resident, host, **{**flags, "residency_complete": False})[
        "candidates"
    ]
    host["host_memory"]["available_bytes"] = GIB
    assert not local_advice435(models, resident, host, **flags)["candidates"]
