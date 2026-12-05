const FX_OVERLAY_URL =
  "https://kafka2306.github.io/investor2/artifacts/api/v1/portfolio/fx-overlay.json";
const FX_OVERLAY_SCHEMA = "investor2.fx-overlay.v1";

const fxStyles = document.createElement("link");
fxStyles.rel = "stylesheet";
fxStyles.href = "./fx.css";
document.head.append(fxStyles);

const status = document.querySelector("#fx-status");
const measures = document.querySelector("#fx-measures");
const details = document.querySelector("#fx-details");
const dataNeeded = document.querySelector("#fx-data-needed");
const primaryAction = document.querySelector(".fx-decision .primary-link");
const secondaryAction = document.querySelector(".fx-decision .secondary-link");
const percent = new Intl.NumberFormat("ja-JP", {
  style: "percent",
  minimumFractionDigits: 1,
  maximumFractionDigits: 1,
});
const decimal = new Intl.NumberFormat("ja-JP", {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

function setText(selector, value) {
  const element = document.querySelector(selector);
  if (element) element.textContent = value;
}

function setDecisionActions(overlayStatus) {
  const hasMetrics = overlayStatus === "VERIFIED" || overlayStatus === "TEST_ONLY";
  measures.hidden = !hasMetrics;
  details.hidden = !hasMetrics;
  dataNeeded.hidden = overlayStatus !== "UNVERIFIED";
  primaryAction.hidden = !hasMetrics;
  secondaryAction.hidden = hasMetrics;
}

function optionalPercent(value) {
  return Number.isFinite(value) ? percent.format(value) : "—";
}

function optionalDecimal(value) {
  return Number.isFinite(value) ? decimal.format(value) : "—";
}

function clearCanonicalMetrics() {
  for (const selector of [
    "#fx-current-exposure",
    "#fx-current-exposure-detail",
    "#fx-incremental-exposure",
    "#fx-incremental-exposure-detail",
    "#fx-total-exposure",
    "#fx-hedge-ratio",
    "#fx-margin-requirement",
    "#fx-liquidation-headroom",
    "#fx-cagr",
    "#fx-volatility",
    "#fx-sharpe",
    "#fx-max-drawdown",
    "#fx-expected-shortfall",
    "#fx-turnover",
  ]) {
    setText(selector, "—");
  }
}

function validateOverlay(result) {
  if (!result || result.schema_version !== FX_OVERLAY_SCHEMA) {
    throw new Error("未対応の為替データ仕様");
  }
  if (!new Set(["VERIFIED", "TEST_ONLY", "UNVERIFIED"]).has(result.status)) {
    throw new Error("未対応のデータ状態");
  }
  if (result.status === "UNVERIFIED" && !result.reason) {
    throw new Error("未検証の算定結果には理由が必要です");
  }
}

function renderVerified(result) {
  const current = optionalPercent(result.currentUsdExposure);
  const incremental = optionalPercent(result.recommendedIncrementalUsdExposure);
  setText("#fx-current-exposure", current);
  setText("#fx-current-exposure-detail", current);
  setText("#fx-incremental-exposure", incremental);
  setText("#fx-incremental-exposure-detail", incremental);
  setText("#fx-total-exposure", optionalPercent(result.recommendedTotalUsdExposure));
  setText("#fx-hedge-ratio", optionalDecimal(result.hedgeRatio));
  setText("#fx-margin-requirement", optionalPercent(result.marginRequirementFraction));
  setText(
    "#fx-liquidation-headroom",
    optionalPercent(result.liquidationHeadroomFraction),
  );

  const oos = result.oos ?? {};
  setText("#fx-cagr", optionalPercent(oos.cagr));
  setText("#fx-volatility", optionalPercent(oos.annualizedVolatility));
  setText("#fx-sharpe", optionalDecimal(oos.sharpe));
  setText("#fx-max-drawdown", optionalPercent(oos.maxDrawdown));
  setText("#fx-expected-shortfall", optionalPercent(oos.expectedShortfall95));
  setText("#fx-turnover", optionalDecimal(oos.turnover));
  setText(
    "#fx-reason",
    result.status === "TEST_ONLY"
      ? "試験データによる算定結果。実データによる推奨値は未検証。"
      : "investor2の検証済み算定結果を表示しています。",
  );
}

function renderOverlay(result) {
  validateOverlay(result);
  setText("#fx-schema", result.schema_version);
  setText("#fx-overlay-status", result.status);
  setDecisionActions(result.status);
  clearCanonicalMetrics();

  if (result.status === "UNVERIFIED") {
    setText("#fx-reason", result.reason);
  } else {
    renderVerified(result);
  }

  status.textContent = `${result.status} · 出典：investor2（再計算なし）`;
}

async function initFx() {
  try {
    const response = await fetch(FX_OVERLAY_URL, { cache: "no-store" });
    if (!response.ok) throw new Error(`算定結果の取得エラー: ${response.status}`);
    renderOverlay(await response.json());
  } catch (error) {
    clearCanonicalMetrics();
    setText("#fx-overlay-status", "UNVERIFIED");
    setDecisionActions("FETCH_ERROR");
    setText("#fx-reason", `算定結果の読み込みエラー: ${error.message}`);
    status.textContent = "UNVERIFIED · 算定結果なし";
  }
}

initFx();
