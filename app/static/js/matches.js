// Step 2: which column belongs to which field?

import { $, make, makeSelect } from "./dom.js";

const SOURCES = {
  name: "Known name",
  values: "Proven by values",
  ai: "AI suggestion",
  none: "No match",
  person: "Your choice",
};
const NAME_PARTS = ["first_name", "last_name"];

const isConflict = (a, b) =>
  a === b || (a === "full_name" && NAME_PARTS.includes(b)) || (b === "full_name" && NAME_PARTS.includes(a));

export function showMatches({ setup, table, matches, sources, onChange }) {
  const options = [["ignore", "Do not import"], ...Object.entries(setup.targets)];

  function choose(column, target) {
    matches.forEach((other, index) => {
      if (index !== column && target !== "ignore" && isConflict(target, other)) {
        matches[index] = "ignore";
        sources[index] = "person";
      }
    });
    matches[column] = target;
    sources[column] = "person";
    onChange();
    draw(column);
  }

  function draw(focused = null) {
    const rows = table.columns.map((name, index) => {
      const examples = [...new Set(table.rows.map(({ cells }) => cells[index]).filter(Boolean))].slice(0, 3);
      const select = makeSelect(options, matches[index], `Field for ${name}`, (target) => choose(index, target));
      const badge = make("span", { className: `badge ${sources[index]}` }, SOURCES[sources[index]]);
      return make(
        "tr",
        {},
        make("th", { scope: "row" }, name),
        make("td", { className: "muted" }, examples.join(", ") || "Empty"),
        make("td", {}, select),
        make("td", {}, badge),
      );
    });
    $("columns").replaceChildren(...rows);
    if (focused !== null) rows[focused].querySelector("select").focus();

    const isGiven = (name) => matches.includes(name) || (NAME_PARTS.includes(name) && matches.includes("full_name"));
    const missing = setup.fields.filter(({ name, is_required }) => is_required && !isGiven(name));
    $("missing").textContent = missing.length
      ? `Still needed: ${missing.map(({ label }) => label).join(", ")}. Without it, every row has a problem.`
      : "All required fields have a column.";
    $("missing").classList.toggle("bad", missing.length > 0);
  }

  draw();
}
