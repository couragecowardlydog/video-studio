def prepare(tpl):
    before, after = tpl.items
    totals = [item.get("total") for item in (before, after)]
    if any(total not in range(10, 151, 10) for total in totals) or totals[0] >= totals[1]:
        raise ValueError("seat grid needs increasing multiples of ten, up to 150 seats")

    columns = [item["value"] / (total / 10) for item, total in zip((before, after), totals)]
    if columns[0] not in range(1, 11) or columns[0] != columns[1]:
        raise ValueError("seat grid needs the same whole number of highlighted columns in both states")

    # Preserve the four-second choreography, scaling it down only for shorter beats.
    scale = min(1.0, tpl.duration / 4)
    return {
        "data": {
            "note": tpl.spec.get("note") or "Illustration — not actual Lok Sabha seats",
            "items": [{**before, "at": 0}, {**after, "at": scale}],
        },
        "assets": {},
        "settled": 2.5 * scale,
    }
