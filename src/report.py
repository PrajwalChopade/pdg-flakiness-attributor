"""Stage 8 JSON and standalone HTML attribution reports."""

from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any

from .attribution import AttributionCandidate, AttributionResult, attribute_commits
from .test_analyzer import ComparisonResult, compare_commits


def _candidate_report(candidate: AttributionCandidate) -> dict[str, Any]:
    return {
        "rank": candidate.rank,
        "file_path": candidate.file_path,
        "start_line": candidate.start_line,
        "end_line": candidate.end_line,
        "source_text": candidate.source_text,
        "attribution_score": candidate.attribution_score,
        "confidence": candidate.confidence,
        "reasons": list(candidate.reasons),
        "nondeterminism_signals": list(candidate.nondeterminism_signals),
        "grouped_pdg_evidence": list(candidate.grouped_pdg_evidence),
        "pdg_evidence": list(candidate.pdg_evidence),
        "diff_hunk": candidate.diff_hunk,
    }


def build_report(
    comparison: ComparisonResult,
    attribution: AttributionResult,
    related_limit: int = 5,
) -> dict[str, Any]:
    """Build a compact report from existing Stage 2 and Stage 7 results."""
    candidates = list(attribution.candidates)
    primary = candidates[0] if candidates else None
    related = candidates[1 : 1 + max(0, related_limit)]
    causal_supported = comparison.transition == "STABLE_TO_FLAKY"
    causal_status = "SUPPORTED" if causal_supported else "NOT_ESTABLISHED"
    causal_reason = (
        "Observed execution supports a stable-to-flaky transition between the compared commits."
        if causal_supported
        else (
            f"The observed transition was {comparison.transition}; static suspicion does not establish "
            "that Commit B introduced flakiness."
        )
    )
    signal_summary: list[dict[str, Any]] = []
    if primary is not None:
        seen: set[str] = set()
        for signal in primary.nondeterminism_signals:
            category = signal.get("category")
            if category not in seen:
                seen.add(category)
                signal_summary.append({"category": category, "score": signal.get("score")})
    if primary is None:
        explanation = (
            "No suspicious source-code change was identified from the available evidence. "
            f"The observed transition was {comparison.transition}, which does not establish that Commit B introduced flakiness."
        )
    elif comparison.transition == "STABLE_TO_FLAKY":
        explanation = (
            "The most suspicious change is supported by Stage 7 attribution evidence "
            "and is associated with the observed stable-to-flaky transition."
        )
    else:
        explanation = (
            "A suspicious change was identified by the static evidence, but the observed "
            f"test transition was {comparison.transition}; this does not establish that Commit B introduced flakiness."
        )
    return {
        "report_version": "1.0",
        "test": {
            "name": comparison.test_target,
            "commit_a": comparison.commit_a.commit,
            "commit_b": comparison.commit_b.commit,
        },
        "transition": {
            "from": comparison.commit_a.status,
            "to": comparison.commit_b.status,
            "status": comparison.transition,
        },
        "causal_attribution": {
            "status": causal_status,
            "reason": causal_reason,
        },
        "static_suspicion_label": "Most Likely Source Change" if causal_supported else "Most Suspicious Source Change (Static Analysis)",
        "most_likely_cause": _candidate_report(primary) if primary is not None else None,
        "nondeterminism": signal_summary,
        "explanation": explanation,
        "related_suspicious_changes": [_candidate_report(candidate) for candidate in related],
        "attribution_candidates": [_candidate_report(candidate) for candidate in candidates],
    }


def generate_report(
    repo_path: str | Path,
    commit_a: str,
    commit_b: str,
    test_target: str,
    runs: int,
    timeout_seconds: float = 30.0,
    related_limit: int = 5,
) -> dict[str, Any]:
    """Run existing analyses and return the Stage 8 report dictionary."""
    comparison = compare_commits(repo_path, commit_a, commit_b, test_target, runs, timeout_seconds)
    attribution = attribute_commits(repo_path, commit_a, commit_b, top_k=max(related_limit + 1, 1))
    return build_report(comparison, attribution, related_limit)


def render_json_report(report: dict[str, Any]) -> str:
    """Render deterministic JSON report text."""
    return json.dumps(report, indent=2, sort_keys=False) + "\n"


def _escaped_json(value: Any) -> str:
    return html.escape(json.dumps(value, indent=2, sort_keys=True), quote=True)


def render_html_report(report: dict[str, Any]) -> str:
    """Render a standalone HTML report with escaped repository-derived content."""
    test = report["test"]
    transition = report["transition"]
    causal_attribution = report.get(
        "causal_attribution",
        {
            "status": "SUPPORTED" if transition.get("status") == "STABLE_TO_FLAKY" else "NOT_ESTABLISHED",
            "reason": "Causal status was derived from the observed transition.",
        },
    )
    primary = report["most_likely_cause"]
    if primary is None:
        primary_html = "<p>No suspicious source-code change was identified.</p>"
    else:
        primary_html = f"""
        <div class="primary">
          <p><strong>File:</strong> {html.escape(str(primary['file_path']))}</p>
          <p><strong>Lines:</strong> {primary['start_line']}-{primary['end_line']}</p>
          <p><strong>Score:</strong> {primary['attribution_score']:.6f} <strong>{html.escape(primary['confidence'])}</strong></p>
          <pre>{html.escape(primary['source_text'])}</pre>
        </div>"""
    related_rows = "".join(
        f"<tr><td>{candidate['rank']}</td><td>{html.escape(str(candidate['file_path']))}:{candidate['start_line']}</td>"
        f"<td>{html.escape(candidate['source_text'])}</td><td>{candidate['attribution_score']:.6f}</td><td>{html.escape(candidate['confidence'])}</td></tr>"
        for candidate in report["related_suspicious_changes"]
    ) or "<tr><td colspan=\"5\">None</td></tr>"
    signal_rows = "".join(
        f"<li><strong>{html.escape(str(signal['category']))}</strong>: {signal['score']}</li>"
        for signal in report["nondeterminism"]
    ) or "<li>None</li>"
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Flakiness Attribution Report</title>
<style>
body {{ margin: 0; background: #f4f6f8; color: #17212b; font: 16px/1.5 system-ui, sans-serif; }}
main {{ max-width: 1100px; margin: 0 auto; padding: 32px 20px 56px; }}
section {{ background: white; border: 1px solid #d9e0e6; border-radius: 6px; margin: 18px 0; padding: 20px; }}
h1 {{ margin-top: 0; }} h2 {{ color: #254b63; }}
pre {{ overflow: auto; padding: 14px; background: #17212b; color: #e8f0f4; border-radius: 4px; }}
table {{ width: 100%; border-collapse: collapse; }} th, td {{ text-align: left; border-bottom: 1px solid #d9e0e6; padding: 9px; vertical-align: top; }}
.transition {{ font-size: 1.2rem; font-weight: 700; color: #166534; }}
</style></head><body><main>
<h1>Flakiness Attribution Report</h1>
<section><h2>Test</h2><p><strong>{html.escape(str(test['name']))}</strong></p>
<p>Commit A: <code>{html.escape(str(test['commit_a']))}</code><br>Commit B: <code>{html.escape(str(test['commit_b']))}</code></p>
<p class="transition">{html.escape(str(transition['from']))} &rarr; {html.escape(str(transition['to']))}</p>
<p>Status: {html.escape(str(transition['status']))}</p></section>
<section><h2>{html.escape(str(report.get('static_suspicion_label', 'Most Likely Source Change')))}</h2>{primary_html}</section>
<section><h2>Causal Attribution</h2><p><strong>{html.escape(str(causal_attribution['status']))}</strong></p><p>{html.escape(str(causal_attribution['reason']))}</p></section>
<section><h2>Why This Change Is Suspicious</h2><p>{html.escape(str(report['explanation']))}</p></section>
<section><h2>Nondeterminism Evidence</h2><ul>{signal_rows}</ul></section>
<section><h2>Related Suspicious Changes</h2><table><thead><tr><th>Rank</th><th>Location</th><th>Source</th><th>Score</th><th>Confidence</th></tr></thead><tbody>{related_rows}</tbody></table></section>
<section><h2>PDG and Diff Evidence</h2><details><summary>Grouped PDG evidence</summary><pre>{_escaped_json(primary.get('grouped_pdg_evidence', []) if primary else [])}</pre></details>
<details><summary>Relevant Git diff hunk</summary><pre>{_escaped_json(primary.get('diff_hunk', {}) if primary else {})}</pre></details>
<details><summary>Detailed report JSON</summary><pre>{_escaped_json(report)}</pre></details></section>
</main></body></html>
"""


def write_reports(report: dict[str, Any], output: str | Path, report_format: str) -> list[Path]:
    """Write JSON, HTML, or both reports using an output stem or directory path."""
    requested = Path(output)
    if requested.suffix.lower() in {".json", ".html"}:
        stem = requested.with_suffix("")
    else:
        stem = requested / "flakiness-attribution"
    stem.parent.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    if report_format in {"json", "both"}:
        path = stem.with_suffix(".json")
        path.write_text(render_json_report(report), encoding="utf-8")
        paths.append(path)
    if report_format in {"html", "both"}:
        path = stem.with_suffix(".html")
        path.write_text(render_html_report(report), encoding="utf-8")
        paths.append(path)
    return paths