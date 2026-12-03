"use strict";

const field = (id) => document.getElementById(id);
const integer = new Intl.NumberFormat("en-US");
const percent = (value) => value === null ? "—" : (100 * value).toFixed(1) + "%";
const number = (value) => value.toFixed(1);
const signed = (value) => value > 0 ? "+" + number(value) : number(value);

function tableRows(target, rows) {
  const output = document.createDocumentFragment();
  for (const values of rows) {
    const row = document.createElement("tr");
    for (const [index, value] of values.entries()) {
      const cell = document.createElement(index === 0 ? "th" : "td");
      if (index === 0) cell.scope = "row";
      cell.textContent = value;
      row.append(cell);
    }
    output.append(row);
  }
  field(target).replaceChildren(output);
}

function renderPolicy(study) {
  const capacity = Number(field("capacity").value);
  const [method, reserve] = field("policy").value.split(":");
  const chosen = method === "selected" ? study.selected_model : method;
  const replay = study.replay.find((row) => row.capacity === capacity && row.method === chosen && row.reserve === Number(reserve));
  const baseline = study.replay.find((row) => row.capacity === capacity && row.method === "chronological");
  if (!replay || !baseline) throw new Error("Aggregate scenario is missing");
  field("finds").textContent = integer.format(replay.finds);
  field("denominator").textContent = integer.format(replay.slots) + " selected visits across " + replay.weeks + " weeks";
  field("delta").textContent = signed(replay.delta_per_100);
  const [low, high] = replay.delta_ci95_block4;
  field("interval").textContent = method === "chronological" ? "Historical reference" : "95% block interval " + signed(low) + " to " + signed(high);
  field("gap").textContent = replay.zip_selection_gap === null ? "—" : number(replay.zip_selection_gap * 100) + " pp";
  field("gap-reference").textContent = baseline.zip_selection_gap === null ? "Historical gap unavailable" : number(baseline.zip_selection_gap * 100) + " pp in historical order";
  field("baseline-bar").style.width = baseline.yield_per_100 + "%";
  field("policy-bar").style.width = replay.yield_per_100 + "%";
  field("baseline-value").textContent = number(baseline.yield_per_100);
  field("policy-value").textContent = number(replay.yield_per_100);
  field("cold-start").textContent = "Among candidates with no usable history, " + percent(replay.no_history_selection_rate) + " were selected under this policy.";
  field("suppression").textContent = integer.format(replay.suppressed_group_rows) + " candidates were in ZIP groups below the reporting minimum. Failure capture also requires at least 20 observed failures in a ZIP.";
  tableRows("groups", replay.groups.map((group) => [
    group.zip, integer.format(group.n), percent(group.selection_rate), percent(group.failure_capture)
  ]));
}

function renderEvidence(study) {
  const modelNames = { prevalence_baseline: "Constant base rate", structured: "Structured fields", combined: "Structured + comments" };
  tableRows("model-results", Object.entries(study.metrics.test).map(([name, metrics]) => [
    modelNames[name], metrics.average_precision.toFixed(3), metrics.brier.toFixed(3)
  ]));
  field("ablation").textContent = "At 25% weekly capacity with zero reservation, adding text changed yield by " + signed(study.text_ablation_policy.delta_per_100) + " failures per 100 slots.";
  const chosen = study.selected_model;
  const metrics = study.metrics.test[chosen];
  field("calibration-note").textContent = modelNames[chosen] + " averaged " + percent(metrics.mean_prediction) + " predicted risk. The observed failure rate was " + percent(metrics.observed_rate) + ".";
  tableRows("calibration-results", study.reliability[chosen].map((row) => [
    percent(row.predicted), percent(row.observed), integer.format(row.n)
  ]));
}

async function main() {
  try {
    const embedded = document.getElementById("embedded-study");
    const response = embedded ? null : await fetch("study.json");
    if (response && !response.ok) throw new Error("Study could not be loaded");
    const study = embedded ? JSON.parse(embedded.textContent) : await response.json();
    if (study.schema_version !== 1) throw new Error("Unsupported aggregate schema");
    if (embedded) {
      const download = field("download-study");
      download.href = URL.createObjectURL(new Blob([embedded.textContent], { type: "application/json" }));
      download.download = "municipal-inspection-study.json";
    }
    renderPolicy(study);
    renderEvidence(study);
    field("controls").hidden = false;
    field("results").hidden = false;
    field("model-evidence").hidden = false;
    field("loading").hidden = true;
    field("capacity").addEventListener("change", () => renderPolicy(study));
    field("policy").addEventListener("change", () => renderPolicy(study));
  } catch {
    field("loading").textContent = "Interactive results are unavailable. Serve this directory over local HTTP, or open the aggregate results linked under Study design.";
  }
}

main();
