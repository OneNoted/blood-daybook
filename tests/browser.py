from datetime import datetime
from html import escape, unescape
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import re
import shutil
import subprocess

from reference import ROOT, invoke, query


def instrument(page, source, checks):
    guard = '<script>window.errors=[];addEventListener("error",event=>errors.push(event.message))</script>'
    html = source.read_text().replace("<body>", "<body>" + guard).replace("</body>", "<script>" + checks + "</script></body>")
    page.write_text(html)


def run(browser, work, page, width):
    if width < 500:
        source = escape(page.read_text(), quote=True)
        page = work / "narrow.html"
        page.write_text(f'<!doctype html><meta charset="utf-8"><iframe width="{width}" height="1050" srcdoc="{source}"></iframe>')
    result = subprocess.run([
        browser, "--headless", "--no-first-run", "--no-default-browser-check", "--disable-background-networking",
        "--disable-sync", "--disable-component-update", "--disable-gpu", "--no-proxy-server",
        f"--user-data-dir={work / 'profile'}", f"--window-size={width},1050", "--dump-dom",
        "--virtual-time-budget=3000", page.as_uri()
    ], capture_output=True, timeout=30)
    marker = re.search(r'<pre id="check-result">(.*?)</pre>', result.stdout.decode())
    assert result.returncode == 0 and marker, (result.stderr[-500:], result.stdout[-300:])
    record = json.loads(unescape(marker[1]))
    assert "error" not in record, record
    assert record["width"] == width, (width, record["width"])
    return record


def import_hold(work, record, first, end):
    text = record["hold"]
    assert text.endswith("\r\n") and "\n" not in text.replace("\r\n", "")
    assert all(len(line.encode()) <= 75 for line in text.splitlines())
    hold = work / "hold.ics"
    hold.write_bytes(text.encode())
    event, = query("agenda", first, end, hold)["events"]
    assert event["summary"] == "Meeting hold" and event["status"] == "TENTATIVE"
    assert event["busy"] and not event["all_day"]
    a, b = [datetime.fromisoformat(event[key].replace("Z", "+00:00")).timestamp() for key in ["start_utc", "end_utc"]]
    assert (a, b - a) == (record["start"], record["duration"])


def main():
    browser = shutil.which("chromium") or shutil.which("chromium-browser") or shutil.which("google-chrome")
    if not browser:
        raise RuntimeError("Install Chromium to run the optional browser checks")
    count = exports = 0
    checks = (ROOT / "tests/browser.js").read_text()
    with TemporaryDirectory() as temp:
        work = Path(temp)
        team = work / "local.team"
        team.write_text("""team UTC A & B </script><script>window.inserted=1</script><img src=x> 雪
member printer required UTC 雪 Reading desk
hours MO 08:00-14:00
member operator required UTC Evening desk
hours MO 15:00-20:00
""")
        examples = [
            ("2026-03-02", "2026-03-30", None, [], [320, 390, 790, 820, 1024, 1366]),
            ("2026-11-01", "2026-11-02", "examples/overnight.team", ["--durations", "30,60", "--step", 30], [390, 1280]),
            ("2026-10-05", "2026-10-06", team, [], [390, 1280]),
        ]
        for first, end, path, extra, widths in examples:
            source = ROOT / "build/daybook.html"
            if path:
                source = work / "export.html"
                invoke("planner", first, end, path, *extra, "--html", source, "--replace")
            page = work / "test.html"
            instrument(page, source, checks)
            for width in widths:
                record = run(browser, work, page, width)
                count += record["checks"]
                if "hold" in record:
                    import_hold(work, record, first, end)
                    exports += 1
        print(f"Offline planner: {count} browser checks, {exports} tentative calendar round trips")


if __name__ == "__main__":
    main()
