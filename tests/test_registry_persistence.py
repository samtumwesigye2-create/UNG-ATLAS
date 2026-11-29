from capability_registry import CapabilityRegistry


def test_registry_persists_across_instances(tmp_path):
    db_path = str(tmp_path / "atlas-registry.sqlite3")
    first = CapabilityRegistry(db_path=db_path)
    first.register(
        "NEXUS", "UNG-NEXUS", "https://nexus.example",
        ["message-routing", "interoperability"], kind="internal", active=True
    )

    restarted = CapabilityRegistry(db_path=db_path)
    record = restarted.get("UNG-NEXUS")
    assert record is not None
    assert record.base_url == "https://nexus.example"
    assert record.capabilities == {"message-routing", "interoperability"}
    assert [r.system_id for r in restarted.discover("message-routing")] == ["UNG-NEXUS"]
