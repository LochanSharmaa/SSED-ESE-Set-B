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
    browser.close()