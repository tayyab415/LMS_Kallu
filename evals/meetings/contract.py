"""What Zoom and Google publish about the calls Orbit makes, cut down to those calls.

Zoom publishes its Meetings API as an OpenAPI file and Google publishes the Meet API as a
discovery document. Both also publish where their OAuth tokens are issued. This script downloads
the four files and keeps the parts Orbit's adapters depend on in contract.json, which
tests/test_meetings_contract.py reads. No account and no credential is needed.

    python -m evals.meetings.contract            # rebuild contract.json from the files already fetched
    python -m evals.meetings.contract --fetch    # download the files first (about 1.3 MB)

The downloads go to .local/meeting-specs/, which Git ignores. Only names, types, limits and the
providers' own example values are kept: none of their prose.
"""
from __future__ import annotations

import argparse
from datetime import date
import hashlib
import json
from pathlib import Path
import re
import sys
from urllib import request

ROOT = Path(__file__).resolve().parents[2]
HOME = ROOT / ".local" / "meeting-specs"
OUT = Path(__file__).with_name("contract.json")
SOURCES = {
    "zoom-meetings.json": "https://developers.zoom.us/api/zoap/meetings/methods",
    "zoom-oauth.json": "https://zoom.us/.well-known/oauth-authorization-server",
    "google-meet.json": "https://meet.googleapis.com/$discovery/rest?version=v2",
    "google-oauth.json": "https://accounts.google.com/.well-known/openid-configuration",
}
# The calls the adapters make, by the names used in learning/meetings.py.
ZOOM = {"create": ("post", "/users/{userId}/meetings"), "remove": ("delete", "/meetings/{meetingId}"),
        "participants": ("get", "/past_meetings/{meetingId}/participants")}
GOOGLE = {"create": "spaces.create", "records": "conferenceRecords.list",
          "participants": "conferenceRecords.participants.list",
          "sessions": "conferenceRecords.participants.participantSessions.list"}
KEPT = ("type", "format", "enum", "minimum", "maximum", "maxLength", "minLength", "pattern", "default", "readOnly",
        "example", "$ref")


def fetch():
    HOME.mkdir(parents=True, exist_ok=True)
    for name, url in SOURCES.items():
        with request.urlopen(request.Request(url, headers={"User-Agent": "contract-check/1.0"}), timeout=60) as reply:
            raw = reply.read(8_000_000)
        json.loads(raw)  # a page that is not JSON is not the file
        (HOME / name).write_bytes(raw)
        print(f"{name}: {len(raw):,} bytes")


def shape(schema):
    """A schema's own type and limits, without its prose or its children.

    Google writes a name's format and an example into the description, so those two are lifted out.
    """
    kept = {k: schema[k] for k in KEPT if k in schema}
    words = schema.get("description", "")
    for key, found in (("named", re.search(r"Format: `([^`]+)`", words)), ("example", re.search(r"For example, `([^`]+)`", words))):
        if found and key not in kept:
            kept[key] = found[1]
    return kept


def fields(schema):
    """{name: shape} for an object's properties."""
    return {name: shape(prop) for name, prop in sorted(schema.get("properties", {}).items())}


def faults(text):
    """The error codes a Zoom reply's description lists."""
    return sorted({int(n) for n in re.findall(r"\*\*Error Code:\*\* `(\d+)`", text or "")})


def zoom(spec, oauth):
    calls = {}
    for name, (method, path) in ZOOM.items():
        op = spec["paths"][path][method]
        body = op.get("requestBody", {}).get("content", {})
        made = dict(method=method.upper(), path=path, id=op["operationId"],
                    scopes=sorted(op["x-extensions"]["x-granular-scopes"]),
                    parameters={p["name"]: dict(where=p["in"], required=bool(p.get("required")), **shape(p["schema"]))
                                for p in op.get("parameters", [])},
                    replies={code: faults(reply.get("description")) for code, reply in sorted(op["responses"].items())})
        if body:
            schema = body["application/json"]["schema"]
            made["sends"] = dict(types=sorted(body), required=schema.get("required", []), fields=fields(schema))
        good = next(code for code in sorted(op["responses"]) if code.startswith("2"))
        answer = op["responses"][good].get("content", {}).get("application/json", {}).get("schema")
        if answer:
            made["returns"] = fields(answer)
            rows = answer.get("properties", {}).get("participants", {}).get("items")
            if rows:
                made["row"] = fields(rows)
        calls[name] = made
    return dict(server=spec["servers"][0]["url"], version=spec["info"]["version"],
                security=spec["components"]["securitySchemes"], calls=calls,
                token=dict(endpoint=oauth["token_endpoint"], methods=oauth["token_endpoint_auth_methods_supported"],
                           grants=oauth["grant_types_supported"]))


def method(doc, dotted):
    *groups, name = dotted.split(".")
    at = doc
    for group in groups:
        at = at["resources"][group]
    return at["methods"][name]


def google(doc, oauth):
    calls, named = {}, set()
    for name, dotted in GOOGLE.items():
        m = method(doc, dotted)
        parameters = {}
        for key, p in m.get("parameters", {}).items():
            parameters[key] = dict(where=p["location"], required=bool(p.get("required")), **shape(p))
            most = re.search(r"The maximum value is (\d+)", p.get("description", ""))
            if most:
                parameters[key]["maximum"] = int(most[1])
            if key == "filter":
                # The fields a list may be filtered by: the bullet list that follows "filterable fields".
                listed = p.get("description", "").split("filterable fields:", 1)[-1].split("For example", 1)[0]
                parameters[key]["filterable"] = re.findall(r"`([a-z_.]+)`", listed)
                parameters[key]["forms"] = re.findall(r"`([^`]+)`", p.get("description", "").split("following filters:", 1)[-1])
        calls[name] = dict(id=dotted, method=m["httpMethod"], path=m["path"], flat=m["flatPath"], parameters=parameters,
                           scopes=sorted(m["scopes"]), sends=m.get("request", {}).get("$ref"), returns=m["response"]["$ref"])
        named |= {calls[name]["sends"], calls[name]["returns"]} - {None}
    # Every schema those calls name, and the ones they hold.
    schemas, waiting = {}, sorted(named)
    while waiting:
        name = waiting.pop()
        if name in schemas:
            continue
        schemas[name] = {}
        for key, prop in sorted(doc["schemas"][name].get("properties", {}).items()):
            schemas[name][key] = shape(prop)
            inner = prop.get("items", {})
            if inner:
                schemas[name][key]["items"] = shape(inner)
            waiting += [ref for ref in (prop.get("$ref"), inner.get("$ref")) if ref]
    return dict(root=doc["rootUrl"], version=doc["version"], revision=doc["revision"], calls=calls, schemas=schemas,
                space_methods=sorted(doc["resources"]["spaces"]["methods"]),
                token=dict(endpoint=oauth["token_endpoint"], methods=oauth["token_endpoint_auth_methods_supported"],
                           grants=oauth["grant_types_supported"]))


def mark(document):
    """SHA-256 of a document with its keys sorted. Google serves the same content in a new key order each time."""
    return hashlib.sha256(json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()


def build():
    missing = [name for name in SOURCES if not (HOME / name).exists()]
    if missing:
        sys.exit(f"Not fetched yet: {', '.join(missing)}. Run with --fetch.")
    raw = {name: (HOME / name).read_bytes() for name in SOURCES}
    read = {name: json.loads(data) for name, data in raw.items()}
    made = dict(
        read=date.today().isoformat(),
        sources={name: dict(url=SOURCES[name], sha256=mark(read[name]), bytes=len(data)) for name, data in raw.items()},
        zoom=zoom(read["zoom-meetings.json"], read["zoom-oauth.json"]),
        google=google(read["google-meet.json"], read["google-oauth.json"]))
    OUT.write_text(json.dumps(made, indent=1, ensure_ascii=False, sort_keys=True) + "\n")
    print(f"Wrote {OUT.relative_to(ROOT)}: {OUT.stat().st_size:,} bytes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--fetch", action="store_true", help="download the four files first")
    if parser.parse_args().fetch:
        fetch()
    build()
