"""Synthetic equipment reconciliation, no physical device access."""

from rosevear_ai_hub.workshop_identity400 import identity_review400


def interface(kind, identity, label, port=None):
    return {"kind": kind, "device_id": identity, "label": label, "port_name": port}


def test_identical_labels_and_port_movement_never_assign_physical_identity():
    old = [
        interface("usb_interface", "usb-a", "Ender", "COM4"),
        interface("usb_interface", "usb-b", "Ender", "COM5"),
    ]
    current = [
        interface("usb_interface", "usb-a", "Ender", "COM8"),
        interface("usb_interface", "usb-b", "Ender", "COM5"),
    ]
    registered = [
        {"equipmentId": 1, "name": "Ender 5 Pro", "model": "Ender", "disabled": False},
        {"equipmentId": 2, "name": "Ender 3 V2", "model": "Ender", "disabled": False},
    ]
    report = identity_review400(current, old, registered, fresh=True)
    assert all(row["state"] == "AMBIGUOUS_REVIEW" for row in report["interfaces"])
    assert report["interfaces"][0]["candidateEquipmentIds"] == [1, 2]
    assert report["automaticAssociations"] == 0
    assert not any(row["physicalIdentityVerified"] for row in report["interfaces"])


def test_stale_missing_and_unique_move_are_not_physical_disconnect():
    previous = [
        interface("usb_interface", "usb-a", "Ortur", "COM4"),
        interface("printer_queue", "Epson A", "Epson A"),
    ]
    current = [interface("usb_interface", "usb-a", "Ortur", "COM8")]
    report = identity_review400(current, previous, [], fresh=True)
    states = {row["interfaceId"]: row["state"] for row in report["interfaces"]}
    assert states == {"usb-a": "PORT_CHANGED_REVIEW", "Epson A": "NOT_IN_LATEST_REGISTRY"}
    assert not report["registryAbsenceProvesDisconnected"]
    stale = identity_review400(current, previous, [], fresh=False)
    assert all(row["state"] == "STALE_OR_UNKNOWN" for row in stale["interfaces"])
    assert not any(row["connectedVerified"] for row in stale["interfaces"])


def test_manual_assets_and_non_interface_notes_remain_separate():
    registered = [
        {"equipmentId": 1, "name": "RapidFire Pro", "model": "", "disabled": False},
        {"equipmentId": 2, "name": "CNC 3018", "model": "", "disabled": True},
    ]
    report = identity_review400(
        [interface("manual_note", "kiln", "RapidFire Pro")], [], registered, fresh=True
    )
    assert report["interfaces"] == []
    assert report["registeredEquipment"] == registered
