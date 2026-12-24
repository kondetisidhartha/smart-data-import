// Small helpers. Everything from a file is added as text, never as HTML.

export const $ = (id) => document.getElementById(id);

export function make(tag, properties = {}, ...children) {
  const element = Object.assign(document.createElement(tag), properties);
  element.append(...children.filter((child) => child !== null));
  return element;
}

export function makeSelect(options, value, label, onChange) {
  const select = make("select", {}, ...options.map(([key, text]) => make("option", { value: key }, text)));
  select.value = value;
  select.setAttribute("aria-label", label);
  select.addEventListener("change", () => onChange(select.value));
  return select;
}

export function showMessage(element, text, isBad = false) {
  element.textContent = text;
  element.hidden = !text;
  element.classList.toggle("bad", isBad);
}
