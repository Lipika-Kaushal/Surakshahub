#!/usr/bin/env python3
"""Load the sample policy wordings in scripts/sample_wordings/ into assistant-service (local dev).

Each file is named after a catalog product code (HLTH-OPTIMA.md -> product "HLTH-OPTIMA"). A plan
that already has a document is skipped, so re-running is safe. Uses only the public gateway API:
  POST /api/v1/auth/login, GET /api/v1/catalog/products,
  GET/POST /api/v1/assistant/documents, POST /api/v1/assistant/ask

Usage (backend running, e.g. via scripts/run_local.py):
  python scripts/seed_assistant_docs.py            # upload, then run a few sample questions
  python scripts/seed_assistant_docs.py --no-ask   # upload only

The wordings are SAMPLES written for development; they are not real insurer terms.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import httpx

WORDINGS = Path(__file__).resolve().parent / "sample_wordings"
SAMPLE_QUESTIONS = [
    ("HLTH-OPTIMA", "Is cataract surgery covered, and is there a waiting period?"),
    ("HLTH-OPTIMA", "Is physiotherapy covered?"),
    ("LIFE-TERM-PLUS", "What happens if I miss a premium payment?"),
    ("MOTOR-CAR-COMP", "Is engine damage from a flooded road covered?"),
    ("TRVL-GLOBAL", "Does this plan cover trip cancellation?"),
    ("HLTH-OPTIMA", "Does it cover hair transplant in space?"),
    ("HLTH-OPTIMA", "How much will this plan cost me?"),
    ("HLTH-OPTIMA", "What would be the premium? I am 35, non-smoker, 5 lakh cover for 1 year."),
]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--gateway", default=os.environ.get("GATEWAY_URL", "http://127.0.0.1:8080"))
    parser.add_argument(
        "--email", default=os.environ.get("ADMIN_BOOTSTRAP_EMAIL", "admin@surakshahub.example.com")
    )
    parser.add_argument(
        "--password", default=os.environ.get("ADMIN_BOOTSTRAP_PASSWORD", "LocalAdmin123")
    )
    parser.add_argument("--no-ask", action="store_true", help="skip the sample questions")
    args = parser.parse_args()

    http = httpx.Client(base_url=args.gateway, timeout=60)
    login = http.post("/api/v1/auth/login", json={"email": args.email, "password": args.password})
    if login.status_code != 200:
        print(f"FAIL admin login: {login.status_code} {login.text[:200]}")
        return 1
    auth = {"Authorization": f"Bearer {login.json()['access_token']}"}

    products = {p["code"]: p for p in http.get("/api/v1/catalog/products").json()["items"]}
    ids: dict[str, str] = {}
    for path in sorted(WORDINGS.glob("*.md")):
        code = path.stem
        product = products.get(code)
        if product is None:
            print(f"skip {code:16} no catalog product with this code")
            continue
        ids[code] = product["id"]
        existing = http.get(
            "/api/v1/assistant/documents", params={"product_id": product["id"]}, headers=auth
        ).json()
        if existing["total"]:
            print(f"skip {code:16} already has {existing['total']} document version(s)")
            continue
        text = path.read_text(encoding="utf-8")
        title = text.splitlines()[0].lstrip("# ").strip()
        resp = http.post(
            "/api/v1/assistant/documents",
            json={"product_id": product["id"], "title": title, "content": text},
            headers=auth,
        )
        if resp.status_code != 201:
            print(f"FAIL {code:16} upload {resp.status_code} {resp.text[:300]}")
            return 1
        doc = resp.json()
        print(f"ok   {code:16} v{doc['version']}, {doc['clause_count']} clauses indexed")

    if args.no_ask:
        return 0
    print()
    for code, question in SAMPLE_QUESTIONS:
        if code not in ids:
            continue
        resp = http.post(
            "/api/v1/assistant/ask",
            json={"question": question, "product_ids": [ids[code]]},
            headers=auth,
        )
        body = resp.json()
        print(f"Q [{code}] {question}")
        if resp.status_code != 200:
            print(f"  -> HTTP {resp.status_code}: {body}")
            continue
        print(f"  -> {body['status']}")
        for part in body["parts"][:3]:
            refs = ", ".join(c["label"] for c in part["citations"])
            print(f"     - {part['text'][:160]}  [{refs}]")
        if body["quote"]:
            q = body["quote"]
            print(f"     calculator quote {q['quote_id']}: total payable {q['total_payable']}")
        elif not body["parts"] and body["answer"] != body["support_message"]:
            print(f"     {body['answer'][:200]}")
        if body["missing_details"]:
            print(f"     needs: {', '.join(body['missing_details'])}")
        if body["support_message"]:
            print(f"     {body['support_message']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
