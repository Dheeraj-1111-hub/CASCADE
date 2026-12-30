"""Capture real Retina screenshots of the live CASCADE app via temporary headless Chrome CDP."""

from __future__ import annotations

import base64
import json
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

import websocket

CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
OUT_DIR = Path(r"c:\Users\Sai Dheeraj\OneDrive\Desktop\Main_Projects\CASCADE\docs\screenshots")
OUT_DIR.mkdir(parents=True, exist_ok=True)
PORT = 9237
URL = "http://127.0.0.1:8000"


class CDP:
    def __init__(self, ws_url: str) -> None:
        self.ws = websocket.create_connection(ws_url, timeout=30)
        self.seq = 0

    def call(self, method: str, params: dict | None = None) -> dict:
        self.seq += 1
        cid = self.seq
        self.ws.send(json.dumps({"id": cid, "method": method, "params": params or {}}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("id") == cid:
                if "error" in msg:
                    raise RuntimeError(f"CDP error on {method}: {msg['error']}")
                return msg.get("result", {})

    def eval(self, js: str):
        res = self.call("Runtime.evaluate", {"expression": js, "returnByValue": True, "awaitPromise": True})
        if "exceptionDetails" in res:
            raise RuntimeError(f"JS exception: {res['exceptionDetails']}")
        return res.get("result", {}).get("value")

    def screenshot(self, path: Path) -> None:
        res = self.call("Page.captureScreenshot", {"format": "png", "fromSurface": True})
        path.write_bytes(base64.b64decode(res["data"]))
        print(f"Saved screenshot: {path} ({path.stat().st_size:,} bytes)", flush=True)

    def close(self) -> None:
        self.ws.close()


def wait_for_text(cdp: CDP, snippet: str, timeout_s: float = 40.0) -> None:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        txt = cdp.eval("document.body ? document.body.innerText : ''") or ""
        if snippet in txt and "Analyzing supply chain" not in txt and "Finding the best recovery plan" not in txt:
            return
        time.sleep(0.5)
    raise TimeoutError(f"Timed out waiting for '{snippet}'")


def click_button_by_text(cdp: CDP, label: str) -> bool:
    js = f"""
    (() => {{
      const btns = Array.from(document.querySelectorAll('button'));
      const hit = btns.find(b => b.innerText && b.innerText.trim().includes({json.dumps(label)}));
      if (!hit) return false;
      hit.click();
      return true;
    }})()
    """
    return bool(cdp.eval(js))


def click_node_by_id(cdp: CDP, node_id: str) -> bool:
    js = f"""
    (() => {{
      const nodes = Array.from(document.querySelectorAll('.react-flow__node'));
      const hit = nodes.find(n => n.innerText && n.innerText.includes({json.dumps(node_id)}));
      if (!hit) return false;
      hit.dispatchEvent(new MouseEvent('click', {{ bubbles: true, cancelable: true, view: window }}));
      return true;
    }})()
    """
    return bool(cdp.eval(js))


def main() -> None:
    tmp_dir = tempfile.mkdtemp(prefix="cascade_cdp_")
    proc = subprocess.Popen(
        [
            CHROME,
            "--headless=new",
            "--disable-gpu",
            "--no-first-run",
            "--no-default-browser-check",
            f"--user-data-dir={tmp_dir}",
            f"--remote-debugging-port={PORT}",
            "--window-size=1440,860",
            URL,
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        # Wait for DevTools target
        ws_url = None
        for _ in range(30):
            try:
                targets = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json", timeout=3).read())
                page = next((t for t in targets if t.get("type") == "page"), None)
                if page and page.get("webSocketDebuggerUrl"):
                    ws_url = page["webSocketDebuggerUrl"]
                    break
            except Exception:
                time.sleep(0.4)
        if not ws_url:
            raise RuntimeError("Could not connect to headless Chrome DevTools port.")

        cdp = CDP(ws_url)
        cdp.call("Emulation.setDeviceMetricsOverride", {
            "width": 1440,
            "height": 860,
            "deviceScaleFactor": 2,
            "mobile": False,
        })
        cdp.call("Page.enable")
        cdp.call("Runtime.enable")
        cdp.call("Page.navigate", {"url": URL})

        # Wait for initial optimization to finish rendering
        wait_for_text(cdp, "Damage prevented", timeout_s=60)
        wait_for_text(cdp, "Without Fix", timeout_s=20)
        time.sleep(2.2)

        # Shot 1: Overview — Without Fix (red cascading failure!)
        assert click_button_by_text(cdp, "Without Fix"), "Could not find 'Without Fix' button"
        time.sleep(1.2)
        cdp.screenshot(OUT_DIR / "screen1_without_fix.png")

        # Shot 2: Overview — With CASCADE + Node Inspector open on S04
        assert click_button_by_text(cdp, "With CASCADE"), "Could not find 'With CASCADE' button"
        time.sleep(1.0)
        clicked_s04 = click_node_by_id(cdp, "S04")
        print("Clicked S04 node:", clicked_s04, flush=True)
        time.sleep(1.4)
        cdp.screenshot(OUT_DIR / "screen2_with_cascade.png")

        # Shot 3: Compare Plans tab (table + daily loss curve + loss histogram)
        assert click_button_by_text(cdp, "Compare Plans"), "Could not find 'Compare Plans' tab"
        time.sleep(1.5)
        cdp.screenshot(OUT_DIR / "screen3_compare_plans.png")

        # Shot 4: Proof & AI tab (budget sweep + multi-scenario table + GNN charts)
        assert click_button_by_text(cdp, "Proof & AI"), "Could not find 'Proof & AI' tab"
        time.sleep(1.5)
        cdp.screenshot(OUT_DIR / "screen4_proof_ai.png")

        cdp.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()


if __name__ == "__main__":
    main()
