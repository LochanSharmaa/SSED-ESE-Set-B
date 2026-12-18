"""Capture the running app and monitoring UIs on the disposable CI cluster."""
import json
from pathlib import Path
from urllib.parse import urlencode
from playwright.sync_api import sync_playwright

out = Path("evidence")
out.mkdir(exist_ok=True)
password = dict(line.split("=", 1) for line in Path("credentials.env").read_text().splitlines())["GRAFANA_PASSWORD"]

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page(viewport={"width": 1600, "height": 1100})

    def capture(name):
        page.wait_for_timeout(3000)
        page.screenshot(path=str(out / (name + ".png")), full_page=True)

    page.goto("http://localhost:8081")
    page.get_by_text("Place demo order").first.click()
    page.get_by_text("Demo order received", exact=False).wait_for()
    capture("order")
    page.goto("http://localhost:8080/actuator/prometheus")
    page.screenshot(path=str(out / "metrics.png"))
    page.goto("http://localhost:9090/targets")
    capture("targets")
    for i, panel in enumerate(json.loads(Path("grafana/dashboard.json").read_text())["panels"][:3]):
        query = panel["targets"][0]["expr"]
        params = urlencode({"g0.expr": query, "g0.tab": "0", "g0.range_input": "5m"})
        page.goto("http://localhost:9090/query?" + params)
        capture(f"query-{i+1}")

    base = "http://localhost:3000"
    login = page.request.post(base + "/login", data={"user": "admin", "password": password})
    assert login.ok
    page.goto(base + "/d/food-performance/food?from=now-5m&to=now")
    page.get_by_text("HTTP requests per second", exact=True).first.wait_for()
    capture("dashboard")
    page.goto(base + "/alerting/list")
    capture("alert-rules")
    import subprocess
    import time
    import threading
    from urllib.request import urlopen

    def change_delay(value):
        cmd = ["kubectl", "-n", "food-ordering"]
        subprocess.run(cmd + ["set", "env", "deployment/backend", "DEMO_DELAY_MS" + value], check=True)
        subprocess.run(cmd + ["rollout", "status", "deployment/backend", "--timeout=150s"], check=True)

    stop = threading.Event()
    def traffic():
        while not stop.is_set():
            try:
                urlopen("http://localhost:8081/api/menu", timeout=6).read()
            except OSError:
                time.sleep(1)

    try:
        change_delay("=1500")
        threading.Thread(target=traffic, daemon=True).start()
        for attempt in range(24):
            time.sleep(15)
            response = page.request.get(base + "/api/prometheus/grafana/api/v1/rules")
            if not response.ok:
                continue
            groups = response.json()["data"]["groups"]
            states = [r["state"] for g in groups for r in g["rules"] if r.get("name") == "Food API p95 above one second"]
            print("Latency alert", states, flush=True)
            if "pending" in states or "firing" in states:
                page.reload()
                capture("alert-" + states[0])
                (out / "alert-state.json").write_text(json.dumps(groups, indent=2))
            if "firing" in states:
                break
        else:
            raise RuntimeError("No firing state within the test window")
    finally:
        stop.set()
        change_delay("-")
        browser.close()
