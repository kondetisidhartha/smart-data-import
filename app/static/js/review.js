// Step 3: questions to the visitor, the checked rows, and the numbers.

import { $, make, makeSelect } from "./dom.js";

let filter = "problem";
let current;

const FILTERS = {
  problem: ["Needs attention", (row) => row.status === "problem"],
  changed: ["Rewritten", (row) => row.status === "ready" && Object.values(row.values).some(isChanged)],
  out: ["Left out", (row) => row.status === "duplicate" || row.status === "left_out"],
  all: ["All rows", () => true],
};
const isChanged = ({ before, after, problem }) => !problem && before && before !== after;

export function showReview(state) {
  const isNew = current?.decisions !== state.decisions;
  current = state;
  if (isNew) filter = "problem";
  drawNumbers();
  drawQuestions();
  drawRows();
}

function drawNumbers() {
  const { counts, changes } = current.checked;
  const out = (counts.duplicate ?? 0) + (counts.left_out ?? 0);
  const number = (count, text) => make("p", {}, make("strong", {}, String(count ?? 0)), text);
  $("numbers").replaceChildren(
    number(counts.ready, "rows ready"),
    number(counts.problem, "need attention"),
    number(out, "left out"),
  );
  const parts = current.setup.fields.filter(({ name }) => changes[name]).map(({ name, label }) => `${label} ${changes[name]}`);
  $("changes").textContent = parts.length ? `Values rewritten: ${parts.join(", ")}.` : "";
  for (const button of document.querySelectorAll("[data-download]")) {
    button.disabled = button.dataset.download === "problems" ? !(counts.problem || out) : !counts.ready;
  }
}

function drawQuestions() {
  $("questions").replaceChildren(...[askDates(), askSpecialties()].filter(Boolean));
}

function askDates() {
  const { checked, decisions, onDecision } = current;
  const { is_unclear, order, proof } = checked.dates;
  if (!is_unclear && !decisions.date_order && !order) return null;
  const choice = (value, text) => {
    const input = make("input", { type: "radio", name: "order", value, checked: order === value });
    input.addEventListener("change", () => {
      decisions.date_order = value;
      onDecision();
    });
    return make("label", {}, input, ` ${text}`);
  };
  const reason = decisions.date_order
    ? "You decided this."
    : order
      ? `The date ${proof} only works this way, so the others are read the same way.`
      : proof
        ? `The file mixes both ways: ${proof}. How should the unclear dates be read?`
        : "No date in the file shows which way is right, so please decide.";
  return make(
    "div",
    { className: "question" },
    make("h3", {}, "What does 03/04/2025 mean in this file?"),
    make("p", {}, reason),
    make("p", {}, choice("day", "3 April (day first)"), choice("month", "March 4 (month first)")),
  );
}

function askSpecialties() {
  const { setup, checked, decisions, suggestions, onDecision } = current;
  const words = Object.entries(checked.unknown_specialties);
  if (!words.length) return null;
  const options = [["", "Not a specialty"], ...setup.specialties.map((name) => [name, name])];
  const chosen = {};
  const rows = words.map(([word, count]) => {
    const suggestion = suggestions[word];
    const isDecided = word in decisions.specialties;
    chosen[word] = decisions.specialties[word] ?? suggestion?.specialty ?? "";
    const source = isDecided ? "Approved" : { ai: "AI suggestion", spelling: "Similar spelling" }[suggestion?.source];
    return make(
      "tr",
      {},
      make("th", { scope: "row" }, `“${word}”`),
      make("td", { className: "muted" }, `${count} ${count === 1 ? "row" : "rows"}`),
      make("td", {}, makeSelect(options, chosen[word], `Specialty for ${word}`, (name) => (chosen[word] = name))),
      make("td", {}, make("span", { className: `badge ${isDecided ? "" : (suggestion?.source ?? "")}` }, source ?? "No suggestion")),
    );
  });
  const button = make("button", { type: "button", className: "button" }, "Approve these choices");
  button.addEventListener("click", () => {
    decisions.specialties = Object.fromEntries(Object.entries(chosen).filter(([, name]) => name));
    onDecision();
  });
  return make(
    "div",
    { className: "question" },
    make("h3", {}, "Are these specialties right?"),
    make("p", {}, "These words are not on the list. Nothing is changed before you approve it."),
    make("div", { className: "scroll" }, make("table", {}, make("tbody", {}, ...rows))),
    make("p", { className: "row" }, button),
  );
}

function drawRows() {
  const { setup, checked } = current;
  const count = (test) => checked.rows.filter(test).length;
  if (filter === "problem" && !count(FILTERS.problem[1])) filter = "all";
  $("filters").replaceChildren(
    ...Object.entries(FILTERS).map(([name, [label, test]]) => {
      const button = make("button", { type: "button", className: "filter" }, `${label} (${count(test)})`);
      button.setAttribute("aria-pressed", String(name === filter));
      button.addEventListener("click", () => {
        filter = name;
        drawRows();
        $("filters").querySelector('[aria-pressed="true"]').focus();
      });
      return button;
    }),
  );
  const focused = document.activeElement?.dataset.key;
  const head = ["Row", ...setup.fields.map(({ label }) => label), ""].map((text) => make("th", { scope: "col" }, text));
  $("rows").replaceChildren(
    make("thead", {}, make("tr", {}, ...head)),
    make("tbody", {}, ...checked.rows.filter(FILTERS[filter][1]).map(makeRow)),
  );
  if (focused) $("rows").querySelector(`[data-key="${focused}"]`)?.focus();
}

function makeRow(row) {
  const { setup, decisions, onDecision } = current;
  const isOut = row.status === "duplicate" || row.status === "left_out";
  const cells = setup.fields.map(({ name, label }) => makeCell(row, name, label, isOut));
  let action = null;
  if (row.status !== "duplicate") {
    const isLeftOut = row.status === "left_out";
    action = make("button", { type: "button", className: "plain" }, isLeftOut ? "Use again" : "Leave out");
    action.setAttribute("aria-label", `${action.textContent}: row ${row.number}`);
    action.addEventListener("click", () => {
      decisions.left_out = isLeftOut
        ? decisions.left_out.filter((number) => number !== row.number)
        : [...decisions.left_out, row.number];
      onDecision();
    });
  }
  return make("tr", {}, make("th", { scope: "row" }, String(row.number)), ...cells, make("td", {}, isOut ? `${row.note} ` : null, action));
}

function makeCell(row, name, label, isOut) {
  const { decisions, onDecision } = current;
  const { before, after, problem } = row.values[name];
  if (isOut) return make("td", { className: "muted" }, after || before);
  const isEdited = decisions.edits[row.number]?.[name] !== undefined;
  if (!problem && !isEdited) {
    if (!isChanged({ before, after, problem })) return make("td", {}, after);
    return make("td", { className: "changed" }, after, make("s", {}, before));
  }
  const input = make("input", { type: "text", value: before, maxLength: 500 });
  input.setAttribute("aria-label", `${label}, row ${row.number}`);
  input.dataset.key = `${row.number}-${name}`;
  input.addEventListener("change", () => {
    (decisions.edits[row.number] ??= {})[name] = input.value;
    onDecision();
  });
  if (!problem) input.style.borderColor = "var(--line)";
  return make("td", {}, input, problem ? make("span", { className: "why" }, problem) : null);
}
