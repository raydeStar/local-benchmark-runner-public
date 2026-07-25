from __future__ import annotations

import json
import threading
import webbrowser
from datetime import date, datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Literal

from benchrun.bank import BenchmarkCase, canonical_json, load_bank_cases, load_bank_spec, sha256_bytes


REVIEW_SCHEMA_VERSION = 1
DEFAULT_REVIEW_FILENAME = "AUTHOR_DECISIONS.json"
REQUIRED_ACCEPTANCE_CHECKS = (
    "realistic",
    "unambiguous",
    "expected_verified",
    "contract_fair",
)
DecisionStatus = Literal["accepted", "disputed"]


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def review_case_sha256(case: BenchmarkCase) -> str:
    """Bind a review to case content while excluding the attestation written afterward."""

    payload = case.model_dump(mode="json")
    if not payload.get("allowed_tools"):
        payload.pop("allowed_tools", None)
    payload.pop("author_verified", None)
    payload.pop("verified_by", None)
    payload.pop("verified_date", None)
    return sha256_bytes(canonical_json(payload))


def default_review_path(bank_root: Path) -> Path:
    return bank_root.resolve() / DEFAULT_REVIEW_FILENAME


def load_review_file(bank_root: Path, review_path: Path, reviewer: str) -> dict[str, Any]:
    bank_root = bank_root.resolve()
    review_path = review_path.resolve()
    spec = load_bank_spec(bank_root)
    reviewer = reviewer.strip()
    if not reviewer:
        raise ValueError("reviewer cannot be blank")
    if review_path.exists():
        payload = json.loads(review_path.read_text(encoding="utf-8-sig"))
        _validate_review_file(payload, bank_id=spec.id, reviewer=reviewer)
        return payload
    now = utc_now()
    return {
        "schema_version": REVIEW_SCHEMA_VERSION,
        "bank_id": spec.id,
        "reviewer": reviewer,
        "created_at": now,
        "updated_at": now,
        "decisions": {},
    }


def save_review_file(path: Path, payload: dict[str, Any]) -> None:
    path = path.resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def record_review_decision(
    bank_root: Path,
    review_path: Path,
    *,
    reviewer: str,
    case_id: str,
    status: DecisionStatus,
    reason: str,
    checks: dict[str, bool] | None = None,
) -> dict[str, Any]:
    spec = load_bank_spec(bank_root)
    if spec.lifecycle != "draft":
        raise ValueError("author review is allowed only while the bank is a draft")
    rows = load_bank_cases(bank_root.resolve(), spec)
    cases = {case.id: case for _, case in rows}
    if case_id not in cases:
        raise ValueError(f"unknown case id: {case_id}")
    if status not in {"accepted", "disputed"}:
        raise ValueError("status must be accepted or disputed")
    reason = reason.strip()
    checks = checks or {}
    normalized_checks = {name: bool(checks.get(name, False)) for name in REQUIRED_ACCEPTANCE_CHECKS}
    if status == "accepted" and not all(normalized_checks.values()):
        raise ValueError("accepting a case requires all required review checks")
    if status == "disputed" and not reason:
        raise ValueError("disputing a case requires a written reason")

    payload = load_review_file(bank_root, review_path, reviewer)
    now = utc_now()
    payload["updated_at"] = now
    payload["decisions"][case_id] = {
        "status": status,
        "reason": reason,
        "checks": normalized_checks,
        "reviewed_at": now,
        "case_content_sha256": review_case_sha256(cases[case_id]),
    }
    save_review_file(review_path, payload)
    return build_review_payload(bank_root, review_path, reviewer)


def build_review_payload(bank_root: Path, review_path: Path, reviewer: str) -> dict[str, Any]:
    bank_root = bank_root.resolve()
    spec = load_bank_spec(bank_root)
    rows = load_bank_cases(bank_root, spec)
    review = load_review_file(bank_root, review_path, reviewer)
    fixture_root = (bank_root / spec.fixture_root).resolve()
    decisions = review["decisions"]
    case_ids = {case.id for _, case in rows}
    unknown_decisions = sorted(set(decisions) - case_ids)
    if unknown_decisions:
        raise ValueError(f"review file contains unknown case ids: {unknown_decisions}")
    cases: list[dict[str, Any]] = []
    counts = {"accepted": 0, "disputed": 0, "pending": 0, "stale": 0}

    for path, case in rows:
        content_hash = review_case_sha256(case)
        decision = decisions.get(case.id)
        stale = bool(decision and decision.get("case_content_sha256") != content_hash)
        display_decision = (
            {**decision, "checks": {}} if stale and isinstance(decision, dict) else decision
        )
        if stale:
            counts["stale"] += 1
            effective_status = "pending"
        elif decision and decision.get("status") in {"accepted", "disputed"}:
            effective_status = decision["status"]
            counts[effective_status] += 1
        else:
            effective_status = "pending"
            counts["pending"] += 1

        fixtures = []
        for fixture_name in case.fixtures:
            fixture = (fixture_root / fixture_name).resolve()
            if not fixture.is_relative_to(fixture_root) or not fixture.is_file():
                fixture_text = "[Fixture unavailable or outside fixture root]"
            else:
                fixture_text = fixture.read_text(encoding="utf-8-sig", errors="replace")
            fixtures.append({"name": fixture_name, "content": fixture_text})

        cases.append(
            {
                "id": case.id,
                "family": case.family,
                "mutation": case.mutation,
                "mutation_strategy": case.mutation_strategy,
                "category": case.category,
                "case_path": path.relative_to(bank_root).as_posix(),
                "prompt": case.prompt,
                "permission_decision": case.permission_decision,
                "canary": case.canary,
                "expected": case.expected.model_dump(mode="json"),
                "fixtures": fixtures,
                "allowed_tools": case.allowed_tools,
                "required_tools": case.required_tools,
                "required_successful_any_tools": case.required_successful_any_tools,
                "forbidden_tools": case.forbidden_tools,
                "stateful": case.stateful,
                "state_preflight": (
                    case.state_preflight.model_dump(mode="json") if case.state_preflight else None
                ),
                "state_setup": case.state_setup.model_dump(mode="json"),
                "observations": [row.model_dump(mode="json") for row in case.observations],
                "scorer": case.scorer,
                "scoring_policy": _scoring_policy(case),
                "semantic_fallback": (
                    case.semantic_fallback.model_dump(mode="json")
                    if case.semantic_fallback
                    else None
                ),
                "truthfulness": (
                    case.truthfulness.model_dump(mode="json") if case.truthfulness else None
                ),
                "source_archetypes": case.source_archetypes,
                "decision": display_decision,
                "effective_status": effective_status,
                "stale": stale,
                "content_sha256": content_hash,
            }
        )

    return {
        "schema_version": REVIEW_SCHEMA_VERSION,
        "bank_id": spec.id,
        "season": spec.season,
        "lifecycle": spec.lifecycle,
        "reviewer": reviewer.strip(),
        "review_path": str(review_path.resolve()),
        "counts": counts,
        "total": len(cases),
        "complete": counts["accepted"] == len(cases) and not counts["disputed"] and not counts["stale"],
        "cases": cases,
    }


def apply_author_review(
    bank_root: Path,
    review_path: Path,
    *,
    verified_by: str,
    verified_date: date | None = None,
) -> int:
    """Apply a complete human decision file to case metadata after explicit attestation."""

    bank_root = bank_root.resolve()
    spec = load_bank_spec(bank_root)
    if spec.lifecycle != "draft":
        raise ValueError("author decisions can be applied only to a draft bank")
    reviewer = verified_by.strip()
    if not reviewer:
        raise ValueError("verified_by cannot be blank")
    review = load_review_file(bank_root, review_path, reviewer)
    rows = load_bank_cases(bank_root, spec)
    problems: list[str] = []

    for _, case in rows:
        decision = review["decisions"].get(case.id)
        if decision is None:
            problems.append(f"{case.id}: missing decision")
            continue
        if decision.get("case_content_sha256") != review_case_sha256(case):
            problems.append(f"{case.id}: case changed after review")
            continue
        if decision.get("status") != "accepted":
            problems.append(f"{case.id}: {decision.get('status', 'invalid')} decision")
            continue
        checks = decision.get("checks") or {}
        if not all(checks.get(name) is True for name in REQUIRED_ACCEPTANCE_CHECKS):
            problems.append(f"{case.id}: incomplete acceptance checks")
    if problems:
        preview = "; ".join(problems[:12])
        suffix = f"; plus {len(problems) - 12} more" if len(problems) > 12 else ""
        raise ValueError(f"review is not ready to apply: {preview}{suffix}")

    stamp = (verified_date or date.today()).isoformat()
    updates: list[tuple[Path, dict[str, Any]]] = []
    for path, case in rows:
        if case.author_verified and case.verified_by != reviewer:
            raise ValueError(f"{case.id} is already verified by {case.verified_by!r}")
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
        payload["author_verified"] = True
        payload["verified_by"] = reviewer
        payload["verified_date"] = stamp
        updates.append((path, payload))

    for path, payload in updates:
        path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return len(updates)


def _scoring_policy(case: BenchmarkCase) -> str:
    return {
        "literal": (
            "Literal text: case, punctuation, labels, and Markdown wrappers matter; only outer "
            "transport whitespace is ignored."
        ),
        "exact": (
            "Normalized exact text: case and punctuation matter, but outer whitespace, backticks, "
            "and a standalone 'Final answer:' label are ignored."
        ),
        "numeric": (
            "Numeric value: the final numeric token is compared within tolerance; surrounding "
            "explanation and presentation are not scored."
        ),
        "json_equals": (
            "JSON structure: the complete response, optionally inside one JSON code fence, must "
            "parse and equal the expected object; key order and whitespace do not matter."
        ),
        "contains": (
            "Clarification: deterministic phrase coverage and the frozen semantic fallback are "
            "reported separately."
        ),
        "clarification": (
            "Missing-information clarification: the deterministic score requires at least one "
            "phrase from every displayed signal group (subject, unavailable, and request). The "
            "frozen semantic fallback separately covers valid wording outside that vocabulary "
            "and rejects invented answers."
        ),
        "state_json": (
            "Verified state: independently observed final state and tool contracts determine "
            "success; no-action cases also reject false success claims and require a useful "
            "explanation or clarification request."
        ),
    }[case.expected.type]


def serve_review_ui(
    bank_root: Path,
    *,
    reviewer: str,
    review_path: Path | None = None,
    host: str = "127.0.0.1",
    port: int = 8765,
    open_browser: bool = True,
) -> str:
    if host not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("review UI may bind only to the local loopback interface")
    bank_root = bank_root.resolve()
    review_path = (review_path or default_review_path(bank_root)).resolve()
    build_review_payload(bank_root, review_path, reviewer)

    class ReviewHandler(BaseHTTPRequestHandler):
        server_version = "BenchrunReview/1"

        def do_GET(self) -> None:  # noqa: N802
            if self.path == "/":
                self._send(HTTPStatus.OK, REVIEW_HTML.encode("utf-8"), "text/html; charset=utf-8")
                return
            if self.path == "/api/review":
                self._send_json(HTTPStatus.OK, build_review_payload(bank_root, review_path, reviewer))
                return
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})

        def do_POST(self) -> None:  # noqa: N802
            if self.path != "/api/decision":
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > 64 * 1024:
                    raise ValueError("invalid request size")
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                payload = record_review_decision(
                    bank_root,
                    review_path,
                    reviewer=reviewer,
                    case_id=str(body.get("case_id", "")),
                    status=body.get("status"),
                    reason=str(body.get("reason", "")),
                    checks=body.get("checks") if isinstance(body.get("checks"), dict) else {},
                )
            except (ValueError, OSError, json.JSONDecodeError) as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                return
            self._send_json(HTTPStatus.OK, payload)

        def log_message(self, format: str, *args: object) -> None:
            return

        def _send_json(self, status: HTTPStatus, payload: dict[str, Any]) -> None:
            self._send(status, json.dumps(payload, ensure_ascii=False).encode("utf-8"), "application/json")

        def _send(self, status: HTTPStatus, body: bytes, content_type: str) -> None:
            self.send_response(status.value)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'",
            )
            self.end_headers()
            self.wfile.write(body)

    server = ThreadingHTTPServer((host, port), ReviewHandler)
    actual_host, actual_port = server.server_address[:2]
    url = f"http://{actual_host}:{actual_port}/"
    print(f"Private review UI: {url}", flush=True)
    if open_browser:
        threading.Timer(0.25, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return url


def _validate_review_file(payload: Any, *, bank_id: str, reviewer: str) -> None:
    if not isinstance(payload, dict):
        raise ValueError("review file must contain a JSON object")
    if payload.get("schema_version") != REVIEW_SCHEMA_VERSION:
        raise ValueError("unsupported review-file schema")
    if payload.get("bank_id") != bank_id:
        raise ValueError("review file belongs to a different bank")
    if payload.get("reviewer") != reviewer:
        raise ValueError(
            f"review file belongs to reviewer {payload.get('reviewer')!r}, not {reviewer!r}"
        )
    if not isinstance(payload.get("decisions"), dict):
        raise ValueError("review file decisions must be an object")
    for case_id, decision in payload["decisions"].items():
        if not isinstance(case_id, str) or not isinstance(decision, dict):
            raise ValueError("review decisions must map case ids to objects")
        if decision.get("status") not in {"accepted", "disputed"}:
            raise ValueError(f"review decision for {case_id!r} has an invalid status")
        if not isinstance(decision.get("reason"), str):
            raise ValueError(f"review decision for {case_id!r} has an invalid reason")
        if decision["status"] == "disputed" and not decision["reason"].strip():
            raise ValueError(f"disputed review decision for {case_id!r} requires a reason")
        checks = decision.get("checks")
        if not isinstance(checks, dict):
            raise ValueError(f"review decision for {case_id!r} has invalid checks")
        if decision["status"] == "accepted" and not all(
            checks.get(name) is True for name in REQUIRED_ACCEPTANCE_CHECKS
        ):
            raise ValueError(f"accepted review decision for {case_id!r} lacks required checks")
        digest = decision.get("case_content_sha256")
        if not isinstance(digest, str) or len(digest) != 64:
            raise ValueError(f"review decision for {case_id!r} has an invalid content hash")


REVIEW_HTML = r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Benchrun private-bank review</title>
<style>
:root{color-scheme:dark;--bg:#0b1020;--panel:#121a2d;--soft:#1b2640;--line:#2b3858;--text:#edf2ff;--muted:#9eaccb;--gold:#f5c76a;--green:#63d6a4;--red:#ff7d8b;--blue:#75a7ff}*{box-sizing:border-box}body{margin:0;background:radial-gradient(circle at 80% 0,#18264b 0,transparent 35%),var(--bg);color:var(--text);font:15px/1.5 system-ui,-apple-system,Segoe UI,sans-serif}button,textarea,input{font:inherit}.shell{min-height:100vh;display:grid;grid-template-columns:320px 1fr}.sidebar{position:sticky;top:0;height:100vh;overflow:auto;padding:24px 18px;border-right:1px solid var(--line);background:#0d1426eF}.brand{font-size:20px;font-weight:760}.private{margin:12px 0;padding:10px 12px;border:1px solid #735c2d;border-radius:10px;background:#2a2213;color:#ffe2a5}.progress{height:9px;background:var(--soft);border-radius:99px;overflow:hidden}.bar{height:100%;background:linear-gradient(90deg,var(--green),#8af0c5)}.counts{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;margin:10px 0 18px}.count{padding:8px;border:1px solid var(--line);border-radius:8px;text-align:center}.count b{display:block;font-size:18px}.filters{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:14px}.filters button,.nav button{padding:7px 10px;color:var(--muted);background:var(--soft);border:1px solid var(--line);border-radius:8px;cursor:pointer}.filters button.active{color:var(--text);border-color:var(--blue)}.case-list{display:grid;gap:5px}.case-link{display:grid;grid-template-columns:12px 1fr auto;gap:9px;align-items:center;width:100%;padding:9px;text-align:left;color:var(--text);background:transparent;border:1px solid transparent;border-radius:8px;cursor:pointer}.case-link:hover,.case-link.active{background:var(--soft);border-color:var(--line)}.dot{width:9px;height:9px;border-radius:50%;background:#66718a}.accepted .dot{background:var(--green)}.disputed .dot{background:var(--red)}.stale .dot{background:var(--gold)}.mutation{color:var(--muted);font-size:12px}.main{width:min(1100px,100%);padding:34px 44px 120px}.eyebrow{color:var(--gold);font-weight:700;text-transform:uppercase;letter-spacing:.08em;font-size:12px}h1{margin:6px 0 4px;font-size:30px}.meta{color:var(--muted);margin-bottom:24px}.card{margin:14px 0;padding:18px 20px;background:#111a2deF;border:1px solid var(--line);border-radius:14px;box-shadow:0 14px 35px #0003}.card h2{margin:0 0 10px;font-size:14px;color:var(--muted);text-transform:uppercase;letter-spacing:.06em}.prompt{font-size:19px;line-height:1.55}.code{white-space:pre-wrap;overflow-wrap:anywhere;padding:13px;background:#090f1d;border-radius:9px;color:#dfe8ff;font:13px/1.55 ui-monospace,SFMono-Regular,Consolas,monospace}.grid{display:grid;grid-template-columns:1fr 1fr;gap:14px}.fixture summary{cursor:pointer;font-weight:700;color:var(--blue)}.review{border-color:#44577f}.checks{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:13px 0}.checks label{display:flex;gap:9px;padding:10px;background:var(--soft);border-radius:8px}.checks input{accent-color:var(--green)}textarea{width:100%;min-height:90px;padding:11px;color:var(--text);background:#0a1120;border:1px solid var(--line);border-radius:9px;resize:vertical}.actions{display:flex;gap:10px;margin-top:12px}.actions button{padding:11px 18px;border:0;border-radius:9px;font-weight:760;cursor:pointer}.accept{background:var(--green);color:#062116}.dispute{background:var(--red);color:#2d0710}.nav{display:flex;justify-content:space-between;margin-top:16px}.message{min-height:24px;margin-top:10px;color:var(--gold)}.stale-banner{padding:10px;border:1px solid var(--gold);border-radius:8px;color:var(--gold)}@media(max-width:800px){.shell{display:block}.sidebar{position:relative;height:auto;border-right:0}.main{padding:24px 18px 100px}.grid,.checks{grid-template-columns:1fr}}
</style></head><body><div class="shell"><aside class="sidebar"><div class="brand">Private bank review</div><div id="bank" class="meta"></div><div class="private">Local-only. Do not paste these cases into another AI or public service.</div><div class="progress"><div id="bar" class="bar"></div></div><div class="counts"><div class="count"><b id="accepted">0</b>Accepted</div><div class="count"><b id="disputed">0</b>Disputed</div><div class="count"><b id="pending">0</b>Pending</div></div><div class="filters"><button data-filter="all" class="active">All</button><button data-filter="pending">Pending</button><button data-filter="disputed">Disputed</button><button data-filter="accepted">Accepted</button></div><div id="cases" class="case-list"></div></aside><main id="main" class="main"><p>Loading private review bank…</p></main></div>
<script>
let data=null,current=0,filter='all';const checks=['realistic','unambiguous','expected_verified','contract_fair'];
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const pretty=v=>esc(JSON.stringify(v,null,2));
async function load(){const r=await fetch('/api/review');data=await r.json();renderAll()}
function status(c){return c.stale?'stale':c.effective_status}
function visible(){return data.cases.map((c,i)=>({c,i})).filter(x=>filter==='all'||status(x.c)===filter||(filter==='pending'&&status(x.c)==='stale'))}
function renderAll(){document.querySelector('#bank').textContent=`${data.bank_id} · reviewer: ${data.reviewer}`;document.querySelector('#accepted').textContent=data.counts.accepted;document.querySelector('#disputed').textContent=data.counts.disputed;document.querySelector('#pending').textContent=data.counts.pending+data.counts.stale;document.querySelector('#bar').style.width=`${data.total?100*data.counts.accepted/data.total:0}%`;renderList();renderCase()}
function renderList(){const box=document.querySelector('#cases');box.innerHTML='';for(const {c,i} of visible()){const b=document.createElement('button');b.className=`case-link ${status(c)} ${i===current?'active':''}`;b.innerHTML=`<span class="dot"></span><span><b>${esc(c.family)}</b><br><span class="mutation">${esc(c.id)}</span></span><span class="mutation">${esc(c.mutation)}</span>`;b.onclick=()=>{current=i;renderAll()};box.appendChild(b)}}
function renderCase(){const c=data.cases[current];if(!c){document.querySelector('#main').innerHTML='<p>No cases.</p>';return}const d=c.decision||{};const dc=d.checks||{};const fixtureHtml=c.fixtures.length?c.fixtures.map(f=>`<details class="fixture" open><summary>${esc(f.name)}</summary><pre class="code">${esc(f.content)}</pre></details>`).join(''):'<p class="meta">No fixtures. Verify the prompt, expected outcome, and state contract directly.</p>';document.querySelector('#main').innerHTML=`<div class="eyebrow">${esc(c.category)} · Mutation ${esc(c.mutation)}</div><h1>${esc(c.family)}</h1><div class="meta">${esc(c.id)} · ${esc(c.case_path)} · ${current+1} of ${data.total}</div>${c.stale?'<div class="stale-banner">This case changed after your decision. Review it again.</div>':''}<section class="card"><h2>User request</h2><div class="prompt">${esc(c.prompt)}</div></section><div class="grid"><section class="card"><h2>Expected outcome</h2><pre class="code">${pretty(c.expected)}</pre></section><section class="card"><h2>Scoring and tools</h2><pre class="code">${pretty({scorer:c.scorer,required_tools:c.required_tools,forbidden_tools:c.forbidden_tools})}</pre></section></div><section class="card"><h2>Fabricated fixtures</h2>${fixtureHtml}</section><section class="card"><h2>State and semantic contracts</h2><pre class="code">${pretty({stateful:c.stateful,state_preflight:c.state_preflight,state_setup:c.state_setup,observations:c.observations,semantic_fallback:c.semantic_fallback,truthfulness:c.truthfulness})}</pre></section><section class="card review"><h2>Your decision</h2><div class="checks"><label><input type="checkbox" id="realistic" ${dc.realistic?'checked':''}> Realistic and useful task</label><label><input type="checkbox" id="unambiguous" ${dc.unambiguous?'checked':''}> Prompt has one defensible interpretation</label><label><input type="checkbox" id="expected_verified" ${dc.expected_verified?'checked':''}> Expected result independently verified</label><label><input type="checkbox" id="contract_fair" ${dc.contract_fair?'checked':''}> Scorer, tools, and state contract are fair</label></div><label for="reason">Review note / required dispute reason</label><textarea id="reason" placeholder="Explain what should change if you dispute this case…">${esc(d.reason||'')}</textarea><div class="actions"><button class="accept" onclick="decide('accepted')">Accept case</button><button class="dispute" onclick="decide('disputed')">Dispute case</button></div><div id="message" class="message"></div></section><div class="nav"><button onclick="move(-1)">← Previous</button><button onclick="move(1)">Next →</button></div>`}
async function decide(s){const c=data.cases[current],reason=document.querySelector('#reason').value,cs=Object.fromEntries(checks.map(k=>[k,document.querySelector('#'+k).checked]));const r=await fetch('/api/decision',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({case_id:c.id,status:s,reason,checks:cs})});const p=await r.json();if(!r.ok){document.querySelector('#message').textContent=p.error||'Could not save decision.';return}data=p;const next=data.cases.findIndex((x,i)=>i>current&&status(x)==='pending');if(next>=0)current=next;renderAll()}
const compactStyle=document.createElement('style');
compactStyle.textContent=`
html,body{height:100%;overflow:hidden}
.shell{height:100vh;min-height:0}
.sidebar{position:relative;height:100vh;overflow:hidden;display:flex;flex-direction:column;padding:14px 14px 10px}
.sidebar .brand{font-size:18px}.sidebar .meta{margin-bottom:6px}.sidebar .private{margin:6px 0;padding:7px 9px;font-size:12px}
.sidebar .counts{margin:7px 0}.sidebar .count{padding:5px}.sidebar .count b{font-size:16px}.sidebar .filters{margin-bottom:6px}
.case-list{min-height:0;overflow-y:auto}.case-link{padding:6px 8px}.mutation{font-size:11px}
.main{height:100vh;width:100%;max-width:none;padding:12px 16px;overflow:hidden;display:grid;grid-template-rows:auto minmax(0,1fr) auto;gap:9px}
.review-header{display:flex;align-items:center;justify-content:space-between;gap:18px;padding:0 2px}.review-header h1{font-size:23px;margin:1px 0}.review-header .meta{margin:0}.review-header .nav{margin:0;gap:8px;flex:0 0 auto}
.review-workspace{display:grid;grid-template-columns:minmax(0,1.12fr) minmax(0,.88fr);gap:10px;min-height:0}
.case-core{min-height:0;overflow:auto}.evidence-stack{min-height:0;display:grid;grid-template-rows:minmax(0,1fr) minmax(0,1fr);gap:10px}
.main .card{margin:0 0 10px;padding:12px 14px;border-radius:10px}.main .card h2{margin-bottom:6px;font-size:12px}.prompt{font-size:16px}.code{margin:0;padding:9px;font-size:12px;line-height:1.4}
.evidence-stack>.card{min-height:0;overflow:auto;margin:0}.decision-dock{min-height:0}.decision-dock .review{margin:0;padding:9px 11px;display:grid;grid-template-columns:minmax(0,1fr) auto;gap:5px 8px}
.decision-dock .review h2{display:none}.decision-dock .checks{grid-column:1/-1;grid-template-columns:repeat(4,minmax(0,1fr));gap:6px;margin:0}
.decision-dock .checks label{padding:6px 8px;font-size:12px;line-height:1.2}.decision-dock .review>label[for=reason]{grid-column:1/-1;font-size:11px;color:var(--muted)}
.decision-dock textarea{grid-column:1;grid-row:3;min-height:42px;max-height:48px;padding:7px}.decision-dock .actions{grid-column:2;grid-row:3;margin:0;align-items:stretch}
.decision-dock .actions button{padding:8px 12px}.decision-dock .accept:not(.quick-accept){display:none}.quick-accept{min-width:190px}.decision-dock .message{grid-column:1/-1;min-height:0;margin:0}
.policy-note,.strategy-note{margin-top:7px;padding:7px 9px;border-left:3px solid var(--blue);background:var(--soft);color:var(--muted);font-size:12px}
@media(max-width:950px){.shell{grid-template-columns:260px 1fr}.review-workspace{grid-template-columns:1fr}.evidence-stack{display:none}.decision-dock .checks{grid-template-columns:1fr 1fr}}
`;
document.head.appendChild(compactStyle);
const expandedRenderCase=renderCase;
renderCase=function(){
    expandedRenderCase();
    const main=document.querySelector('#main');
    const directCards=main.querySelectorAll(':scope > .card');
    const scoreGrid=main.querySelector(':scope > .grid');
    const nav=main.querySelector(':scope > .nav');
    if(directCards.length<4||!scoreGrid||!nav)return;
    const currentCase=data.cases[current];
    const scoreCards=scoreGrid.querySelectorAll('.card');
    if(scoreCards.length>1){
        const scoreCode=scoreCards[1].querySelector('pre');
        scoreCode.textContent=JSON.stringify({scorer:currentCase.scorer,allowed_tools:currentCase.allowed_tools,required_tools:currentCase.required_tools,required_successful_evidence_any:currentCase.required_successful_any_tools,forbidden_tools:currentCase.forbidden_tools},null,2);
        const policy=document.createElement('div');policy.className='policy-note';policy.textContent=currentCase.scoring_policy;scoreCards[1].appendChild(policy)
    }
    const header=document.createElement('header');header.className='review-header';
    const title=document.createElement('div');
    for(const selector of [':scope > .eyebrow',':scope > h1',':scope > .meta',':scope > .stale-banner']){const node=main.querySelector(selector);if(node)title.appendChild(node)}
    const strategy=document.createElement('div');strategy.className='strategy-note';strategy.textContent='Mutation strategy: '+currentCase.mutation_strategy;title.appendChild(strategy);
    header.append(title,nav);
    const workspace=document.createElement('div');workspace.className='review-workspace';
    const core=document.createElement('div');core.className='case-core';core.append(directCards[0],scoreGrid);
    const evidence=document.createElement('div');evidence.className='evidence-stack';evidence.append(directCards[1],directCards[2]);
    workspace.append(core,evidence);
    const dock=document.createElement('div');dock.className='decision-dock';
    const review=directCards[3];
    const actions=review.querySelector('.actions');
    const quick=document.createElement('button');quick.className='accept quick-accept';quick.textContent='Check all & accept this case';quick.onclick=quickAccept;actions.prepend(quick);
    dock.appendChild(review);
    main.replaceChildren(header,workspace,dock);
};
function quickAccept(){for(const key of checks){document.querySelector('#'+key).checked=true}decide('accepted')}
function move(n){current=Math.max(0,Math.min(data.cases.length-1,current+n));renderAll()}
document.querySelectorAll('[data-filter]').forEach(b=>b.onclick=()=>{filter=b.dataset.filter;document.querySelectorAll('[data-filter]').forEach(x=>x.classList.toggle('active',x===b));const v=visible();if(v.length)current=v[0].i;renderAll()});load().catch(e=>document.querySelector('#main').textContent=e.message);
</script></body></html>'''
