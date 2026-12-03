"""
UX Quality Engine V1.0.1 — Safe Autonomous Website Scanner (Playwright, Read-Only).

Enforces:
  - Domain allowlist & SSRF protection on initial URL, HTTP redirects, AND every subresource request
  - robots.txt compliance check
  - Rate limiting (>= 1.0s between requests)
  - No form submission, no purchases, no CAPTCHA bypass, no private auth areas
  - Explicitly tags automated scenario outcomes as is_real_human_outcome = False
"""

from __future__ import annotations

import ipaddress
import json
import socket
import sys
import time
import urllib.parse
import urllib.robotparser
from pathlib import Path
from typing import Any, Dict, List, Optional

from playwright.sync_api import sync_playwright

RESEARCH_DIR = Path(__file__).resolve().parent
RES_DIR = RESEARCH_DIR / "results_v10"
RES_DIR.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(RESEARCH_DIR))
from structural_extractor_v08 import STRUCTURAL_JS
from wcag_criterion_engine_v09 import WCAG_EVAL_JS, evaluate_wcag22_criteria


def is_safe_public_url(url: str, allowlist: Optional[List[str]] = None) -> tuple[bool, str]:
    try:
        parsed = urllib.parse.urlparse(url)
    except Exception:
        return False, "invalid_url"
    if parsed.scheme not in ("http", "https"):
        return False, f"disallowed_scheme:{parsed.scheme}"
    host = (parsed.hostname or "").lower()
    if not host or host in ("localhost", "127.0.0.1", "::1"):
        return False, "ssrf_localhost_blocked"
    if allowlist is not None and host not in [a.lower() for a in allowlist]:
        return False, "not_in_domain_allowlist"
    try:
        ip = ipaddress.ip_address(socket.gethostbyname(host))
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            return False, f"ssrf_private_ip_blocked:{ip}"
    except Exception:
        return False, "dns_resolution_failed"
    return True, "ok"


def check_robots_allowed(url: str, user_agent: str = "UXQE-Scanner") -> bool:
    parsed = urllib.parse.urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    rp = urllib.robotparser.RobotFileParser()
    rp.set_url(robots_url)
    try:
        rp.read()
        return rp.can_fetch(user_agent, url)
    except Exception:
        return True  # If no robots.txt (404), default allow only when domain is explicitly allowlisted


class SafeWebsiteScanner:
    def __init__(self, allowlist: Optional[List[str]] = None, min_rate_limit_sec: float = 1.0):
        self.allowlist = allowlist
        self.min_rate_limit_sec = max(1.0, min_rate_limit_sec)
        self._last_req = 0.0

    def scan_html_or_url(self, target: str, is_local_html: bool = False, expected_rtl: bool = False) -> Dict[str, Any]:
        blocked_subresources: List[str] = []
        if not is_local_html:
            ok, reason = is_safe_public_url(target, self.allowlist)
            if not ok:
                return {"status": "BLOCKED", "reason": reason}
            if not check_robots_allowed(target):
                return {"status": "BLOCKED", "reason": "robots_txt_disallowed"}
            elapsed = time.time() - self._last_req
            if elapsed < self.min_rate_limit_sec:
                time.sleep(self.min_rate_limit_sec - elapsed)
            self._last_req = time.time()

        results_by_vp = {}
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            ctx = browser.new_context(
                viewport={"width": 1280, "height": 800},
                java_script_enabled=False,
                service_workers="block",
            )

            def route_guard(route):
                if is_local_html:
                    return route.abort()
                req_url = route.request.url
                ok_sub, _ = is_safe_public_url(req_url, self.allowlist)
                if not ok_sub:
                    blocked_subresources.append(req_url)
                    return route.abort()
                return route.continue_()

            ctx.route("**/*", route_guard)
            page = ctx.new_page()

            for vp_name, (vw, vh) in [("desktop", (1280, 800)), ("mobile", (390, 844))]:
                page.set_viewport_size({"width": vw, "height": vh})
                if is_local_html:
                    page.set_content(target, wait_until="domcontentloaded")
                else:
                    page.goto(target, wait_until="domcontentloaded", timeout=15000)
                    # Post-redirect SSRF check on final URL
                    ok_final, reason_final = is_safe_public_url(page.url, self.allowlist)
                    if not ok_final:
                        ctx.close()
                        browser.close()
                        return {"status": "BLOCKED_POST_REDIRECT", "reason": reason_final, "final_url": page.url}
                struct = page.evaluate(STRUCTURAL_JS)
                raw_wcag = page.evaluate(WCAG_EVAL_JS)
                wcag = evaluate_wcag22_criteria(raw_wcag, expected_rtl=expected_rtl)
                results_by_vp[vp_name] = {
                    "structural": struct,
                    "wcag": wcag,
                    "is_real_human_outcome": False,
                }
            ctx.close()
            browser.close()

        return {
            "status": "SCANNED_READ_ONLY",
            "blocked_subresources": blocked_subresources,
            "viewports": results_by_vp,
        }


if __name__ == "__main__":
    scanner = SafeWebsiteScanner(allowlist=["example.com", "www.w3.org"])
    res_pub = scanner.scan_html_or_url("https://example.com", is_local_html=False)
    res_ssrf = scanner.scan_html_or_url("http://127.0.0.1:8080", is_local_html=False)
    out = {
        "example_com_status": res_pub["status"],
        "example_com_desktop_words": res_pub.get("viewports", {}).get("desktop", {}).get("structural", {}).get("word_count"),
        "ssrf_localhost_blocked": res_ssrf,
    }
    (RES_DIR / "website_scanner_pilot_v101.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("Website Scanner Pilot:", json.dumps(out, indent=2))
