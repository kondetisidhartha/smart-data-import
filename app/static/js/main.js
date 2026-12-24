// The three steps: choose a file, match the columns, review and download.

import { checkTable, download, getSample, getSetup, matchColumns, readFile, suggestSpecialties } from "./api.js";
import { $, make, showMessage } from "./dom.js";
import { showMatches } from "./matches.js";
import { showReview } from "./review.js";

let setup;
let fileName = "";
let table; // { columns, rows: [{ number, cells }] }
let matches = []; // One field name or "ignore" for every column
let decisions;
let suggestions = {}; // Word -> { specialty, source }
let lastRun = 0; // Answers to older requests are not shown any more.

const isStale = (run) => run !== lastRun;

async function start(getFile) {
  const run = ++lastRun;
  $("match").hidden = $("review").hidden = true;
  showMessage($("file-message"), "Reading the file…");
  try {
    const file = await getFile();
    const { notes, ...content } = await readFile(file);
    if (isStale(run)) return;
    table = content;
    fileName = file.name.replace(/\.[^.]+$/, "");
    const summary = `${file.name}: ${table.rows.length} rows, ${table.columns.length} columns.`;
    showMessage($("file-message"), `${summary} Matching the columns…`);
    const found = await matchColumns(table);
    if (isStale(run)) return;
    matches = found.matches.map(({ target }) => target);
    showMessage($("file-message"), [summary, ...notes].join(" "));
    showMessage(
      $("match-message"),
      found.is_ai_available ? "" : "The AI is not available right now. Please match the other columns yourself.",
    );
    $("match").hidden = false;
    showMatches({ setup, table, matches, sources: found.matches.map(({ source }) => source), onChange: hideReview });
    $("match").scrollIntoView();
  } catch (error) {
    if (!isStale(run)) showMessage($("file-message"), error.message, true);
  }
}

function hideReview() {
  lastRun++;
  $("review").hidden = true;
}

async function startReview() {
  const chosen = Object.entries(matches).filter(([, target]) => target !== "ignore");
  decisions = { matches: Object.fromEntries(chosen), date_order: null, specialties: {}, edits: {}, left_out: [] };
  suggestions = {};
  const checked = await check();
  if (!checked) return;
  $("review").scrollIntoView();
  await addSuggestions(checked);
}

async function check() {
  const run = ++lastRun;
  $("check").disabled = true;
  showMessage($("review-message"), "");
  try {
    const checked = await checkTable(table, decisions);
    if (isStale(run)) return null;
    $("review").hidden = false;
    show(checked);
    return checked;
  } catch (error) {
    if (!isStale(run)) showMessage($("review").hidden ? $("match-message") : $("review-message"), error.message, true);
    return null;
  } finally {
    $("check").disabled = false;
  }
}

function show(checked) {
  showReview({ setup, checked, decisions, suggestions, onDecision: check });
}

// The words are only sent after a person has confirmed that this column holds specialties.
async function addSuggestions(checked) {
  const words = Object.keys(checked.unknown_specialties).filter((word) => word.length <= 60).slice(0, 40);
  if (!words.length) return;
  const run = lastRun;
  showMessage($("review-message"), "Looking for the right specialties…");
  try {
    const answer = await suggestSpecialties(words);
    if (isStale(run)) return;
    suggestions = Object.fromEntries(answer.suggestions.map(({ word, ...rest }) => [word, rest]));
    showMessage($("review-message"), answer.is_ai_available ? "" : "The AI is not available, so please choose yourself.");
    show(checked);
  } catch (error) {
    if (!isStale(run)) showMessage($("review-message"), error.message, true);
  }
}

async function save(kind) {
  showMessage($("review-message"), "");
  try {
    const file = await download(kind, table, decisions);
    const link = make("a", {
      href: URL.createObjectURL(file),
      download: kind === "problems" ? `${fileName}-problems.csv` : `${fileName}-clean.${kind}`,
    });
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 60_000);
  } catch (error) {
    showMessage($("review-message"), error.message, true);
  }
}

$("file").addEventListener("change", () => {
  const [file] = $("file").files;
  if (file) start(() => file);
  $("file").value = "";
});
for (const name of ["dragover", "dragleave", "drop"]) {
  $("drop").addEventListener(name, (event) => {
    event.preventDefault();
    $("drop").classList.toggle("over", name === "dragover");
    if (name === "drop" && event.dataTransfer.files[0]) start(() => event.dataTransfer.files[0]);
  });
}
$("check").addEventListener("click", startReview);
for (const button of document.querySelectorAll("[data-download]")) {
  button.addEventListener("click", () => save(button.dataset.download));
}

try {
  setup = await getSetup();
  $("samples").append(
    ...setup.samples.map(({ file, title, about }) => {
      const button = make("button", { type: "button", className: "sample" }, make("strong", {}, title), make("small", {}, about));
      button.addEventListener("click", () => start(() => getSample(file)));
      return button;
    }),
  );
} catch (error) {
  showMessage($("file-message"), error.message, true);
}
