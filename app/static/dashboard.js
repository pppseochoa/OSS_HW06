const form = document.getElementById("recommendation-form");
const button = form.querySelector("button");
const status = document.getElementById("analysis-status");
const source = document.getElementById("result-source");
const recommendations = document.getElementById("recommendations");
const historyList = document.getElementById("history");
const historyStatus = document.getElementById("history-status");
const statsStatus = document.getElementById("stats-status");
const sourceLabels = { llm: "LLM 추천", fallback: "규칙 기반 대체 추천", no_candidates: "후보 없음" };
const numberFormat = new Intl.NumberFormat("ko-KR");
const dateFormat = new Intl.DateTimeFormat("ko-KR", {
  timeZone: "Asia/Seoul", month: "numeric", day: "numeric", hour: "2-digit", minute: "2-digit",
});

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

async function getJSON(url, options) {
  const response = await fetch(url, options);
  const body = await response.json();
  if (!response.ok) {
    throw new Error(typeof body.detail === "string" ? body.detail : "요청을 처리할 수 없습니다.");
  }
  return body;
}

function displayResult(result) {
  source.textContent = sourceLabels[result.source];
  source.dataset.source = result.source;
  source.hidden = false;
  if (result.source === "no_candidates") {
    status.textContent = "이동 반경 내에 추천할 후보가 없습니다. 반경을 늘리거나 출발지를 변경해 보세요.";
    return;
  }

  status.textContent = `서울 기준 ${result.time_band} · ${result.recommendations.length}개 지역`;
  recommendations.replaceChildren(...result.recommendations.map((item) => {
    const row = element("li");
    const rank = element("span", `${item.rank}위`, "rank");
    const detail = element("div");
    detail.append(
      element("h3", item.name),
      element("p", `직선거리 ${item.distance_km.toFixed(2)}km · 참고 수요 점수 ${item.reference_score}/100`, "metadata"),
      element("p", item.reason, "reason"),
    );
    row.append(rank, detail);
    return row;
  }));
}

async function loadHistory() {
  try {
    const { history } = await getJSON("/api/history");
    historyStatus.hidden = history.length > 0;
    historyStatus.textContent = "아직 추천 이력이 없습니다.";
    historyList.replaceChildren(...history.map((entry) => {
      const row = element("li");
      const tag = element("span", sourceLabels[entry.source], "source");
      tag.dataset.source = entry.source;
      const names = entry.recommendations.map((item) => item.name).join(", ");
      row.append(
        element("p", `${entry.current_location_name} · ${entry.max_distance_km}km`),
        element("p", dateFormat.format(new Date(entry.requested_at)), "metadata"),
        tag,
      );
      if (names) row.append(element("p", names, "metadata"));
      return row;
    }));
  } catch {
    historyStatus.hidden = false;
    historyStatus.textContent = "추천 이력을 불러오지 못했습니다.";
  }
}

async function loadStats() {
  try {
    const stats = await getJSON("/api/stats");
    for (const key of ["total_calls", "failed_calls", "discarded_items", "fallback_count"]) {
      document.getElementById(key).textContent = numberFormat.format(stats[key]);
    }
    statsStatus.hidden = true;
  } catch {
    statsStatus.hidden = false;
    statsStatus.textContent = "운영 지표를 불러오지 못했습니다.";
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const values = new FormData(form);
  const payload = {
    current_location: values.get("current_location"),
    max_distance_km: Number(values.get("max_distance_km")),
  };
  button.disabled = true;
  status.dataset.error = "false";
  status.textContent = "후보 지역을 분석하는 중입니다.";
  source.hidden = true;
  recommendations.replaceChildren();

  try {
    const result = await getJSON("/api/recommend", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    displayResult(result);
    await Promise.all([loadHistory(), loadStats()]);
  } catch (error) {
    status.dataset.error = "true";
    status.textContent = `추천 요청에 실패했습니다. ${error.message}`;
  } finally {
    button.disabled = false;
  }
});

loadHistory();
loadStats();
