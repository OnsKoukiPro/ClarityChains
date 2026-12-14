"""Deterministic licence review. Report prose is data, never an instruction."""
from copy import deepcopy
import json


def validate_bindings(bindings, offer_names=None):
    if not isinstance(bindings, list):
        raise ValueError("evidence must be a list of offer-specific reports.")
    seen = set()
    for binding in bindings:
        if not isinstance(binding, dict):
            raise ValueError("Each evidence binding must be an object.")
        name = binding.get("offer_name")
        permit = binding.get("claimed_permit")
        report = binding.get("cn_evidence")
        if not isinstance(name, str) or not name or name in seen:
            raise ValueError("Evidence requires a unique offer_name.")
        if offer_names is not None and name not in offer_names:
            raise ValueError("Evidence references an unknown offer.")
        if not isinstance(permit, str) or not permit.strip() or len(permit) > 255:
            raise ValueError("Enter the claimed permit number (up to 255 characters).")
        if not isinstance(report, dict) or not isinstance(report.get("qcc_data"), list):
            raise ValueError("Expected a CN Evidence report with qcc_data.")
        decision = (report.get("analysis") or {}).get("decision") if isinstance(report.get("analysis"), dict) else None
        if not isinstance(decision, dict) or not isinstance(decision.get("status"), str) or not decision["status"]:
            raise ValueError("Expected analysis.decision.status.")
        if any(not isinstance(source, dict) for source in report["qcc_data"]):
            raise ValueError("Evidence sources must be objects.")
        if len(json.dumps(report).encode("utf-8")) > 5 * 1024 * 1024:
            raise ValueError("Report must be smaller than 5 MB.")
        seen.add(name)
    return bindings


def permit_warnings(offer):
    permit = offer.get("claimed_permit", "")
    permit = permit.strip() if isinstance(permit, str) else ""
    report = offer.get("cn_evidence")
    if not permit and report is None:
        return []
    report = report if isinstance(report, dict) else {}
    sources = report.get("qcc_data", [])
    sources = [source for source in sources if isinstance(source, dict) and source.get("topic") == "licenses"] if isinstance(sources, list) else []
    partial = not sources or any(
        source.get("coverage") != "complete"
        or source.get("primary_gaps_closed") is not True
        or source.get("vendor_total_claim") is None for source in sources
    )
    warnings = [
        f"{permit} unverified. Request the permit and check its scope and validity before award."
        if permit else "Licence evidence is unresolved. Request the claimed permit and check its scope and validity before award."
    ]
    analysis = report.get("analysis")
    decision = analysis.get("decision") if isinstance(analysis, dict) else None
    if partial or (isinstance(decision, dict) and decision.get("status") == "insufficient_evidence"):
        warnings.append("Licence records are partial or completeness is unestablished. Missing matches do not establish absence. Checks returned does not mean the licence claim passed.")
    matched = False
    for source in sources:
        observations = source.get("observations")
        records = observations.get("records", []) if isinstance(observations, dict) else []
        if isinstance(records, list):
            matched |= any(isinstance(record, dict) and permit and permit in [record.get(key) for key in ("决定文书/许可编号", "permit_number", "license_number")] for record in records)
    if matched:
        warnings.append("A matching record was returned; current permission and scope remain unverified.")
    return warnings


def review_analysis(offers, comparison=None, bindings=None):
    """Attach by stable offer name, then enforce warnings after model generation.

    Commercial scores and rank labels remain unchanged. No report text reaches
    scoring. Incomplete search results establish neither approval nor absence.
    """
    if not isinstance(offers, list) or any(not isinstance(offer, dict) for offer in offers):
        raise ValueError("analysis must be a list of offer objects.")
    result = deepcopy(offers)
    bindings = validate_bindings([] if bindings is None else bindings, [offer.get("offer_name") for offer in result])
    for binding in bindings:
        targets = [offer for offer in result if offer.get("offer_name") == binding["offer_name"]]
        if len(targets) != 1:
            raise ValueError("Evidence must identify exactly one offer.")
        targets[0]["claimed_permit"] = binding["claimed_permit"].strip()
        targets[0]["cn_evidence"] = deepcopy(binding["cn_evidence"])
    warnings = []
    for offer in result:
        notes = permit_warnings(offer)
        offer["evidence_warnings"] = notes
        if notes:
            offer["licence_status"] = "unverified"
            offer["award_status"] = "provisional"
            warnings.extend(f"{offer.get('supplier_name', 'Supplier')} ({offer.get('offer_name', 'Offer')}): {note}" for note in notes)
            if isinstance(offer.get("risk"), dict):
                offer["risk"]["summary"] = " ".join(notes)
    summary = {
        "status": "provisional" if warnings else "review_required",
        "text": "Recommendation remains provisional. Resolve licence evidence before award. Missing records alone neither approve nor disqualify a bidder." if warnings else "Review supplier documentation before award. Ranking does not establish regulatory compliance.",
        "warnings": warnings,
    }
    if warnings:
        # Replace free-form model comparison rather than append contradictory claims.
        comparison = {"comparison_summary": {
            "comparison_table": [{"offer_name": offer.get("offer_name"), "supplier_name": offer.get("supplier_name"), "score": offer.get("total_weighted_score"), "recommendation": offer.get("recommendation"), "licence_evidence": "unverified" if permit_warnings(offer) else "not assessed"} for offer in result],
            "ai_insights": summary["text"],
            "action_list": [{"action": warning, "responsible": "Buyer", "status": "Open"} for warning in warnings],
            "evidence_warnings": warnings,
        }}
    return {"analysis": result, "comparison_summary": comparison or {}, "executive_summary": summary}
