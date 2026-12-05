import csv
import json
import os
from pathlib import Path
import shutil
import tempfile
import time
from urllib.error import URLError
from urllib.parse import parse_qs, urlparse
from urllib.request import Request, urlopen

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait

URL = os.environ.get("FINBI_PUBLIC_URL", "https://kafka2306.github.io/finBI/")
PUBLIC_DESIGN_TOKENS_URL = f"{URL.rstrip('/')}/kafka-design/kafka-tokens.css"
CANONICAL_FX_URL = (
    "https://kafka2306.github.io/investor2/artifacts/api/v1/portfolio/fx-overlay.json"
)


def fetch_canonical_fx():
    request = Request(
        f"{CANONICAL_FX_URL}?e2e={time.time_ns()}",
        headers={"Cache-Control": "no-cache"},
    )
    with urlopen(request, timeout=30) as response:
        artifact = json.load(response)
    assert artifact["schema_version"] == "investor2.fx-overlay.v1", artifact
    assert artifact["status"] in {"VERIFIED", "TEST_ONLY", "UNVERIFIED"}, artifact
    if artifact["status"] == "UNVERIFIED":
        assert set(artifact) == {"schema_version", "status", "reason"}, artifact
        assert artifact["reason"].strip(), artifact
    return artifact


def wait_public_design_tokens(timeout=90):
    deadline = time.monotonic() + timeout
    last_error = None
    while time.monotonic() < deadline:
        try:
            request = Request(
                f"{PUBLIC_DESIGN_TOKENS_URL}?e2e={time.time_ns()}",
                headers={"Cache-Control": "no-cache"},
            )
            with urlopen(request, timeout=20) as response:
                css = response.read().decode("utf-8")
            if "--k-color-canvas: #F7F5EF" in css and '[data-theme="dark"]' in css:
                return css
            last_error = AssertionError("canonical design token content is incomplete")
        except (OSError, URLError) as error:
            last_error = error
        time.sleep(2)
    raise AssertionError(
        f"production design tokens are not readable at {PUBLIC_DESIGN_TOKENS_URL}: {last_error}"
    )


def wait_text(driver, selector, predicate, timeout=90):
    def _ready(_driver):
        text = _driver.find_element(By.CSS_SELECTOR, selector).text
        return text if predicate(text) else False

    return WebDriverWait(driver, timeout).until(_ready)


def emulate_color_scheme(driver, value):
    driver.execute_cdp_cmd(
        "Emulation.setEmulatedMedia",
        {"features": [{"name": "prefers-color-scheme", "value": value}]},
    )


def assert_system_theme(driver, theme, canvas, foreground, timeout=30):
    def _ready(_driver):
        return _driver.execute_script(
            """
            const root = document.documentElement;
            const style = getComputedStyle(root);
            return [
              root.dataset.theme,
              style.getPropertyValue('--k-color-canvas').trim(),
              style.getPropertyValue('--k-color-foreground').trim(),
              root.style.colorScheme,
            ];
            """
        )

    def _matches(_driver):
        values = _ready(_driver)
        ready = values[0] == theme and values[1] and values[2] and values[3] == theme
        return values if ready else False

    values = WebDriverWait(driver, timeout).until(_matches)
    assert values == [theme, canvas, foreground, theme], values


def assert_decision_first_layout(driver, width, height):
    layout = driver.execute_script(
        """
        const rect = (selector) => {
          const node = document.querySelector(selector);
          const box = node.getBoundingClientRect();
          return {top: box.top + window.scrollY, bottom: box.bottom + window.scrollY};
        };
        return {
          screening: rect('.screening-entry'),
          screenAction: rect('.screening-entry .screening-link'),
          fxStatus: rect('#fx-overlay-status'),
          comparison: rect('#compare'),
          rates: rect('#rates-desk'),
          curve: rect('#curve-brief-heading'),
          utility: rect('.utility-drawer'),
          viewport: window.innerHeight,
        };
        """
    )

    viewport = layout["viewport"]
    assert layout["screening"]["top"] < viewport, layout
    assert layout["screenAction"]["bottom"] < viewport, layout
    assert layout["screening"]["bottom"] < layout["rates"]["top"], layout
    assert layout["comparison"]["top"] < layout["curve"]["top"], layout
    if width < 900:
        assert layout["rates"]["top"] < layout["fxStatus"]["top"], layout
    assert layout["utility"]["top"] > layout["rates"]["top"], layout


def click_chart_date(driver, date, timeout=30):
    selector = f"rect.chart-hit[data-date='{date}']"
    scroll_then_click(driver, selector, timeout=timeout)


def scroll_then_click(driver, selector, timeout=20):
    """Perform a genuine pointer click after scrolling a control into view.

    The screener's filters may be below the viewport. Selenium's implicit
    scrolling can race the page's smooth-scroll rule. Do not dispatch a
    synthetic JS click: that would hide controls obstructed in production.
    """
    element = driver.find_element(By.CSS_SELECTOR, selector)
    driver.execute_script(
        "arguments[0].scrollIntoView({behavior:'instant', block:'center', inline:'nearest'})",
        element,
    )

    def genuinely_clickable(_driver):
        return _driver.execute_script(
            """
            const el = arguments[0], r = el.getBoundingClientRect();
            const x = r.left + r.width / 2, y = r.top + r.height / 2;
            const above = document.elementFromPoint(x, y);
            return r.width > 0 && r.height > 0 &&
                   x >= 0 && x < innerWidth && y >= 0 && y < innerHeight &&
                   (above === el || el.contains(above));
            """,
            element,
        )

    WebDriverWait(driver, timeout).until(genuinely_clickable)
    element.click()


def assert_period_query(driver, expected_start, expected_end):
    query = parse_qs(urlparse(driver.current_url).query)
    assert query.get("start") == [expected_start], query
    assert query.get("end") == [expected_end], query


def assert_fx_view(driver, canonical):
    expected_status = canonical["status"]
    wait_text(
        driver,
        "#fx-status",
        lambda value: expected_status in value,
    )
    assert (
        driver.find_element(By.CSS_SELECTOR, "#fx-schema").text
        == canonical["schema_version"]
    )
    assert (
        driver.find_element(By.CSS_SELECTOR, "#fx-overlay-status").text
        == expected_status
    )

    primary_action = driver.find_element(By.CSS_SELECTOR, ".fx-decision .primary-link")
    secondary_action = driver.find_element(
        By.CSS_SELECTOR, ".fx-decision .secondary-link"
    )

    if expected_status == "UNVERIFIED":
        assert not primary_action.is_displayed()
        assert secondary_action.is_displayed()
        assert secondary_action.get_attribute("href").endswith("#rates-desk")
        assert not driver.find_element(By.CSS_SELECTOR, "#fx-measures").is_displayed()
        assert not driver.find_element(By.CSS_SELECTOR, "#fx-details").is_displayed()
        needed = driver.find_element(By.CSS_SELECTOR, "#fx-data-needed")
        assert needed.is_displayed()
        assert len(needed.find_elements(By.TAG_NAME, "a")) == 2
        assert (
            driver.find_element(By.CSS_SELECTOR, "#fx-reason").text
            == canonical["reason"]
        )
    else:
        assert primary_action.is_displayed()
        assert primary_action.get_attribute("href").endswith("#fx-details")
        assert driver.find_element(By.CSS_SELECTOR, "#fx-measures").is_displayed()
        assert driver.find_element(By.CSS_SELECTOR, "#fx-current-exposure").text != "—"

    links = [
        element.get_attribute("href")
        for element in driver.find_elements(By.CSS_SELECTOR, "#fx-desk .source-row a")
    ]
    assert any("fx_overlay_contract.md" in href for href in links), links
    assert any("/issues/251" in href for href in links), links
    assert any("/issues/252" in href for href in links), links


def assert_statements_view(driver):
    driver.get(f"{URL.rstrip('/')}/statements.html")
    markdown = """Sample\uff5c2026 Q3\uff5c連結\uff5cUS GAAP\uff5c百万ドル

| 項目 | 2026-01-01〜09-30 | 2025-01-01〜09-30 |
| :--- | ---: | ---: |
| 売上高 <!-- fin:role=revenue --> | 100 | 90 |
| 営業費用 <!-- fin:role=component --> | -70 | -60 |
| &emsp;うち人件費 <!-- fin:role=detail --> | -20 | -10 |
| 営業利益 <!-- fin:role=subtotal --> | 30 | 30 |
| 純利益 <!-- fin:role=profit --> | 25 | 20 |

| 項目 | 2026-09-30 | 2025-12-31 |
| :--- | ---: | ---: |
| 資産合計 <!-- fin:role=assets --> | 100 | 90 |
| 負債合計 <!-- fin:role=liabilities --> | 120 | 80 |
| 資本合計 <!-- fin:role=equity --> | -20 | 10 |

| 項目 | 2026-01-01〜09-30 | 2025-01-01〜09-30 |
| :--- | ---: | ---: |
| 期首現金等 <!-- fin:role=opening --> | 10 | 5 |
| 営業CF <!-- fin:role=operating --> | +20 | +10 |
| 投資CF <!-- fin:role=investing --> | -5 | -3 |
| 財務CF <!-- fin:role=financing --> | +1 | -2 |
| 期末現金等 <!-- fin:role=closing --> | 25 | 10 |
"""
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", suffix=".md"
    ) as fixture:
        fixture.write(markdown)
        fixture.flush()
        driver.find_element(By.CSS_SELECTOR, "#statement-file").send_keys(fixture.name)
        wait_text(driver, "#statement-status", lambda v: v == "3図")
        charts = driver.find_elements(By.CSS_SELECTOR, ".statement-chart")
        assert len(charts) == 3
        for chart in charts:
            driver.execute_script(
                "arguments[0].scrollIntoView({behavior:'instant',block:'center'})",
                chart,
            )
            WebDriverWait(driver, 30).until(
                lambda _, chart=chart: chart.find_elements(By.CSS_SELECTOR, ".main-svg")
            )
        figures = driver.execute_script(
            """
            return Array.from(document.querySelectorAll('.statement-chart'), el => ({
                traces: el.data.map(t => ({type: t.type, y: t.y, text: t.text})),
                mode: el.layout.barmode,
                paths: el.querySelectorAll('.main-svg .point path').length
            }));
            """
        )
        assert all(figure["paths"] > 0 for figure in figures), figures
        assert figures[0]["traces"][0]["type"] == "waterfall", figures
        assert figures[0]["traces"][0]["text"] == ["100", "-70", "-5", "25"], figures
        assert figures[1]["mode"] == "relative", figures
        assert figures[1]["traces"][2]["y"] == [10, -20], figures
        assert figures[2]["traces"][0]["text"] == ["10", "20", "-5", "1", "-1", "25"], (
            figures
        )
        assert not driver.execute_script(
            "return document.documentElement.scrollWidth > "
            "document.documentElement.clientWidth;"
        )
        print("Financial statements: three charts rendered successfully", flush=True)


def run_viewport(width, height, canonical):
    options = webdriver.ChromeOptions()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument(f"--window-size={width},{height}")
    downloads = Path(tempfile.mkdtemp(prefix="finbi-public-io-"))
    options.add_experimental_option(
        "prefs",
        {
            "download.default_directory": str(downloads),
            "download.prompt_for_download": False,
            "download.directory_upgrade": True,
        },
    )
    driver = webdriver.Chrome(options=options)
    driver.execute_cdp_cmd(
        "Page.setDownloadBehavior",
        {"behavior": "allow", "downloadPath": str(downloads)},
    )
    try:
        emulate_color_scheme(driver, "dark")
        driver.get(URL)
        assert_system_theme(driver, "dark", "#0B0F17", "#F1F5F9")
        emulate_color_scheme(driver, "light")
        assert_system_theme(driver, "light", "#F7F5EF", "#17233F")

        assert_fx_view(driver, canonical)
        assert_decision_first_layout(driver, width, height)
        wait_text(driver, "#status", lambda value: "比較完了" in value)
        wait_text(
            driver,
            "#curve-brief-status",
            lambda value: "2026-10-20 → 2026-11-17" in value,
        )

        metadata = driver.find_element(By.CSS_SELECTOR, "#metadata").text
        assert "2026-07-20 → 2026-11-17" in metadata, metadata
        assert "2026-11-19T11:36:39Z" in metadata, metadata

        source = driver.find_element(By.CSS_SELECTOR, "#source-link").get_attribute(
            "href"
        )
        assert source and "fred.stlouisfed.org" in source, source
        for selector, series in (
            ("#curve-long-source", "DGS10"),
            ("#curve-short-source", "DGS2"),
        ):
            href = driver.find_element(By.CSS_SELECTOR, selector).get_attribute("href")
            assert href and f"/{series}" in href, href

        curve_headline = driver.find_element(
            By.CSS_SELECTOR, "#curve-brief-headline"
        ).text
        curve_detail = driver.find_element(By.CSS_SELECTOR, "#curve-brief-detail").text
        assert "33.0 bp → 30.0 bp" in curve_headline, curve_headline
        assert "フラット化" in curve_headline, curve_headline
        assert "10年債 -2.0 bp" in curve_detail, curve_detail
        assert "2年債 +1.0 bp" in curve_detail, curve_detail
        assert_period_query(driver, "2026-10-20", "2026-11-17")

        driver.find_element(By.CSS_SELECTOR, "#quick-picks button").click()
        wait_text(
            driver,
            "#curve-brief-status",
            lambda value: "2026-11-10 → 2026-11-17" in value,
        )
        assert_period_query(driver, "2026-11-10", "2026-11-17")

        click_chart_date(driver, "2026-07-20")
        wait_text(driver, "#status", lambda value: "次に終了日" in value)
        click_chart_date(driver, "2026-07-23")

        wait_text(driver, "#status", lambda value: "比較完了" in value)
        wait_text(
            driver,
            "#curve-brief-status",
            lambda value: "2026-07-20 → 2026-07-23" in value,
        )
        headline = driver.find_element(By.CSS_SELECTOR, "#headline").text
        story = driver.find_element(By.CSS_SELECTOR, "#story").text
        assert "+11.00 bp" in headline, headline
        assert "4.60%" in story and "4.71%" in story, story
        assert "+0.11 percentage point" in story, story

        start_value = driver.find_element(By.CSS_SELECTOR, "#start").get_attribute(
            "value"
        )
        end_value = driver.find_element(By.CSS_SELECTOR, "#end").get_attribute("value")
        assert start_value == "2026-07-20", start_value
        assert end_value == "2026-07-23", end_value
        assert_period_query(driver, "2026-07-20", "2026-07-23")

        shared_url = f"{URL}?start=2026-07-21&end=2026-07-22"
        driver.get(shared_url)
        assert_system_theme(driver, "light", "#F7F5EF", "#17233F")
        assert_fx_view(driver, canonical)
        wait_text(driver, "#status", lambda value: "比較完了" in value)
        wait_text(
            driver,
            "#curve-brief-status",
            lambda value: "2026-07-21 → 2026-07-22" in value,
        )
        restored_start = driver.find_element(By.CSS_SELECTOR, "#start").get_attribute(
            "value"
        )
        restored_end = driver.find_element(By.CSS_SELECTOR, "#end").get_attribute(
            "value"
        )
        assert restored_start == "2026-07-21", restored_start
        assert restored_end == "2026-07-22", restored_end
        assert_period_query(driver, "2026-07-21", "2026-07-22")

        overflow = driver.execute_script(
            "return document.documentElement.scrollWidth > document.documentElement.clientWidth;"
        )
        assert not overflow, f"horizontal overflow at {width}x{height}"

        # Public ETF screen: real CSV input -> filter -> comparison, no private data.
        driver.get(f"{URL.rstrip('/')}/screener.html")
        WebDriverWait(driver, 20).until(
            lambda d: d.find_element(By.CSS_SELECTOR, "#data-file").is_enabled()
        )
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", suffix=".csv", delete=False
        ) as fixture:
            fixture.write(
                "分野,ティッカー,商品名,参考規模(百万USD),経費率(%),"
                "1か月騰落率(%),形態,基準日,出典URL\n"
                "半導体,SMH,Semiconductor fund,1000,0.35,-18,L,"
                "2026-11-20,https://example.com/smh\n"
                "公益,XLU,Utilities fund,2000,0.08,3,L,"
                "2026-11-20,https://example.com/xlu\n"
                "半導体,SOXL,Leveraged fund,900,0.75,-50,L3X,"
                "2026-11-20,https://example.com/soxl\n"
            )
            path = fixture.name
        try:
            driver.find_element(By.CSS_SELECTOR, "#data-file").send_keys(path)
            wait_text(driver, "#source-count", lambda v: v == "3")
            wait_text(driver, "#metric-count", lambda v: v == "3")
            scroll_then_click(driver, "#long-only")
            wait_text(driver, "#metric-count", lambda v: v == "2")
            scroll_then_click(driver, '[data-preset="semis"]')
            wait_text(driver, "#metric-count", lambda v: v == "1")
            scroll_then_click(driver, "#table-body input[type=checkbox]")
            WebDriverWait(driver, 10).until(
                lambda d: len(d.find_elements(By.CSS_SELECTOR, ".compare-tile")) == 1
            )
            assert driver.find_element(By.CSS_SELECTOR, "#export").is_enabled()
            # Verify actual output bytes, not merely the enabled state of a button.
            scroll_then_click(driver, "#export")
            exported = downloads / "finbi-etf-filtered-2026-11-20.csv"
            WebDriverWait(driver, 20).until(
                lambda _: exported.is_file() and exported.stat().st_size > 50
            )
            with exported.open(encoding="utf-8-sig", newline="") as result:
                exported_rows = list(csv.DictReader(result))
            assert len(exported_rows) == 1, exported_rows
            assert exported_rows[0]["ティッカー"] == "SMH", exported_rows
            assert exported_rows[0]["基準日"] == "2026-11-20", exported_rows
            assert exported_rows[0]["分野"] == "半導体", exported_rows
            overflow = driver.execute_script(
                "return document.documentElement.scrollWidth > document.documentElement.clientWidth;"
            )
            assert not overflow, f"screener horizontal overflow at {width}x{height}"
        finally:
            os.unlink(path)
        assert_statements_view(driver)
    finally:
        driver.quit()
        shutil.rmtree(downloads, ignore_errors=True)


def main():
    wait_public_design_tokens()
    canonical = fetch_canonical_fx()
    for width, height in ((1280, 900), (390, 844)):
        run_viewport(width, height, canonical)
        time.sleep(1)


if __name__ == "__main__":
    main()
