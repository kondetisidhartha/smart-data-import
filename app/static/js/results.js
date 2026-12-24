// Shows the newest results of evals/run.py in the explanation.

import { $, make } from "./dom.js";

const response = await fetch("/static/results.json").catch(() => null);
if (response?.ok) {
  const line = (tag, texts) => make("tr", {}, ...texts.map((text) => make(tag, {}, String(text))));
  const results = await response.json();
  $("results-table").append(
    make("thead", {}, line("th", ["", "Columns right", "Missed", "Wrong", "Words right", "Wrong"])),
    make(
      "tbody",
      {},
      ...results.map(({ model, columns, right, missed, wrong, specialties }) =>
        line("td", [model, `${right} of ${columns}`, missed, wrong, `${specialties.right} of ${specialties.words}`, specialties.wrong]),
      ),
    ),
  );
  $("results").hidden = false;
}
