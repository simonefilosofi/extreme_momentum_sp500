"""Shared Jev choice request, with retries and no credential-bearing redirects."""
from __future__ import annotations

import json
import time
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    # Never forward the API credential to a redirect target.
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def ask_jev(b: dict, state: str | dict, question: str, criteria: dict, key: str) -> dict:
    state = ({k: (v.replace("\ufffd", "-") if isinstance(v, str) else v) for k, v in state.items()} if isinstance(state, dict)
             else state.replace("\ufffd", "-"))
    payload = {"model": b["model"], "state": state,
               "questions": {"regime": {"type": "choice", "instructions": question,
                                        "criteria": criteria}}}
    request = Request(b["api_url"], data=json.dumps(payload).encode("utf-8"),
                      headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    opener = build_opener(NoRedirect())
    for attempt in range(3):
        try:
            with opener.open(request, timeout=120) as response:
                return json.load(response)
        except HTTPError as exc:
            if exc.code in (401, 403):
                raise RuntimeError(f"Jev authentication failed (HTTP {exc.code}); check {b['api_key_env']}") from None
            if attempt == 2 or not (exc.code == 429 or 500 <= exc.code < 600):
                raise RuntimeError(f"Jev request failed (HTTP {exc.code}); saved labels are retained") from None
            print(f"Jev HTTP {exc.code}; retrying in {attempt + 1}s", flush=True)
            time.sleep(attempt + 1)
        except (URLError, TimeoutError):
            raise RuntimeError("Jev connection failed; saved labels are retained") from None
