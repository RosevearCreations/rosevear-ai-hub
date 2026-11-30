"""Build 400: conservative read-only identity review of admitted registry snapshots."""

from collections import Counter


def identity_review400(current, previous, registered, *, fresh):
    """No label, COM port, queue or PnP instance is a physical-equipment claim."""
    kinds = {"serial", "printer_queue", "usb_interface", "camera_interface"}
    latest = {(d["kind"], d["device_id"]): d for d in current if d["kind"] in kinds}
    older = {(d["kind"], d["device_id"]): d for d in previous if d["kind"] in kinds}
    labels = Counter(d["label"].strip().casefold() for d in latest.values())
    ports = Counter(
        d["port_name"] for d in latest.values() if d.get("port_name")
    )
    rows = []
    for key in sorted(latest.keys() | older.keys()):
        active = latest.get(key)
        prior = older.get(key)
        item = active or prior
        assert item is not None
        candidates = [
            eq["equipmentId"]
            for eq in registered
            if not eq["disabled"]
            and item["label"].strip().casefold()
            in {eq["name"].strip().casefold(), eq["model"].strip().casefold()}
        ]
        ambiguous = (
            labels[item["label"].strip().casefold()] > 1
            or ports[item.get("port_name")] > 1
            or len(candidates) > 1
        )
        if not fresh:
            state = "STALE_OR_UNKNOWN"
        elif active is None:
            state = "NOT_IN_LATEST_REGISTRY"
        elif ambiguous:
            state = "AMBIGUOUS_REVIEW"
        elif prior and active.get("port_name") != prior.get("port_name"):
            state = "PORT_CHANGED_REVIEW"
        elif prior:
            state = "REPEATED_ENUMERATION"
        else:
            state = "NEW_INTERFACE_REVIEW"
        rows.append(
            {
                "kind": key[0],
                "interfaceId": key[1],
                "label": item["label"],
                "state": state,
                "currentPort": active.get("port_name") if active else None,
                "previousPort": prior.get("port_name") if prior else None,
                "candidateEquipmentIds": candidates if fresh and active else [],
                "physicalIdentityVerified": False,
                "connectedVerified": False,
            }
        )
    return {
        "interfaces": rows,
        "registeredEquipment": registered,
        "automaticAssociations": 0,
        "registryAbsenceProvesDisconnected": False,
        "physicalIdentityVerified": False,
    }
