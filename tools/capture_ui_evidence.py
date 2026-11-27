import asyncio
import json
from datetime import UTC, datetime
from pathlib import Path

from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "images" / "captures"
EVIDENCE = ROOT / "docs" / "data" / "evidence" / "captures"


async def capture_page(browser, name: str, url: str, viewport: dict) -> dict:
    page = await browser.new_page(viewport=viewport)
    result = {"name": name, "url": url, "status": "unreachable"}
    try:
        response = await page.goto(url, wait_until="domcontentloaded", timeout=30000)
        await page.wait_for_timeout(2000)
        result["status"] = response.status if response else "unknown"
        path = OUTPUT / f"{name}.png"
        await page.screenshot(path=str(path), full_page=True)
        result["capture"] = str(path.relative_to(ROOT))
    except Exception as exc:
        result["error"] = type(exc).__name__
    finally:
        await page.close()
    return result


async def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=True)
        captures = []
        captures.append(await capture_page(browser, "gradio_7860", "http://127.0.0.1:7860/", {"width": 1280, "height": 900}))
        captures.append(await capture_page(browser, "api_8000", "http://127.0.0.1:8000/docs", {"width": 1280, "height": 900}))
        captures.append(await capture_page(browser, "streamlit_8501", "http://127.0.0.1:8501", {"width": 1280, "height": 900}))

        desktop = await capture_page(browser, "web_8080_desktop", "http://127.0.0.1:8080/dashboard.html", {"width": 1440, "height": 1000})
        captures.append(desktop)
        mobile = await capture_page(browser, "web_8080_mobile", "http://127.0.0.1:8080/dashboard.html", {"width": 390, "height": 844})
        captures.append(mobile)

        cdn_page = await browser.new_page(viewport={"width": 1280, "height": 900})
        await cdn_page.route("https://cdn.jsdelivr.net/**", lambda route: route.abort())
        cdn_result = {"name": "web_8080_cdn_blocked", "status": "unreachable"}
        try:
            response = await cdn_page.goto("http://127.0.0.1:8080/dashboard.html", wait_until="domcontentloaded", timeout=30000)
            await cdn_page.wait_for_timeout(1500)
            cdn_result["status"] = response.status if response else "unknown"
            cdn_result["fallback_visible"] = await cdn_page.locator("text=Gráfico no disponible sin CDN").count() > 0
            path = OUTPUT / "web_8080_cdn_blocked.png"
            await cdn_page.screenshot(path=str(path), full_page=True)
            cdn_result["capture"] = str(path.relative_to(ROOT))
        except Exception as exc:
            cdn_result["error"] = type(exc).__name__
        finally:
            await cdn_page.close()

        await browser.close()

    payload = {
        "generated_at_utc": datetime.now(UTC).isoformat(),
        "captures": captures,
        "cdn_blocked": cdn_result,
    }
    evidence = EVIDENCE / "ui_evidence.json"
    evidence.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "evidence": str(evidence.relative_to(ROOT)),
        "capture_count": len(captures) + 1,
        "cdn_fallback_visible": cdn_result.get("fallback_visible", False),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
