import { htmlEscape } from "./strings.js";

export function paragraph(value) {
  return value ? `<p>${htmlEscape(value)}</p>` : "";
}

export function kv(key, value) {
  if (!value) return "";
  return (
    `<div class="kv"><span>${htmlEscape(key)}</span>`
    + `<span>${htmlEscape(value)}</span></div>`
  );
}

export function pill(value) {
  return value ? `<span class="pill">${htmlEscape(value)}</span>` : "";
}

export function detailsList(title, items) {
  if (!Array.isArray(items) || items.length === 0) return "";
  const list = items
    .map((item) => `<li>${htmlEscape(formatDetail(item))}</li>`)
    .join("");
  return (
    `<details><summary>${htmlEscape(title)}</summary>`
    + `<ul>${list}</ul></details>`
  );
}

export function detailsObject(title, value) {
  if (value == null) return "";
  if (Array.isArray(value) && value.length === 0) return "";
  if (
    typeof value === "object"
    && !Array.isArray(value)
    && Object.keys(value).length === 0
  ) {
    return "";
  }
  return (
    `<details><summary>${htmlEscape(title)}</summary>`
    + `<pre>${htmlEscape(formatYaml(value))}</pre></details>`
  );
}

export function formatYaml(value, indent = 0) {
  const inline = formatYamlInline(value, indent);
  if (inline != null) return `${" ".repeat(indent)}${inline}`;

  if (Array.isArray(value)) {
    return value.map((item) => formatYamlArrayItem(item, indent)).join("\n");
  }

  return yamlObjectEntries(value)
    .map(([key, child]) => formatYamlProperty(key, child, indent))
    .join("\n");
}

function formatYamlArrayItem(value, indent) {
  const pad = " ".repeat(indent);
  const inline = formatYamlInline(value, indent + 2);
  if (inline != null) return `${pad}- ${inline}`;
  if (Array.isArray(value)) return `${pad}-\n${formatYaml(value, indent + 2)}`;

  const entries = yamlObjectEntries(value);
  if (entries.length === 0) return `${pad}- {}`;

  const [first, ...rest] = entries;
  return [
    formatYamlProperty(first[0], first[1], indent, "- "),
    ...rest.map(([key, child]) => formatYamlProperty(key, child, indent + 2)),
  ].join("\n");
}

function formatYamlProperty(key, value, indent, prefix = "") {
  const inline = formatYamlInline(value, prefix ? indent + 4 : indent + 2);
  const lead = `${" ".repeat(indent)}${prefix}${formatYamlKey(key)}:`;
  if (inline != null) return `${lead} ${inline}`;
  return `${lead}\n${formatYaml(value, prefix ? indent + 4 : indent + 2)}`;
}

function formatYamlInline(value, indent) {
  if (isYamlScalar(value)) return formatYamlScalar(value, indent);
  if (Array.isArray(value)) return value.length === 0 ? "[]" : null;
  return yamlObjectEntries(value).length === 0 ? "{}" : null;
}

function isYamlScalar(value) {
  return value == null || typeof value !== "object";
}

function yamlObjectEntries(value) {
  if (!value || typeof value !== "object" || Array.isArray(value)) return [];
  return Object.entries(value).filter(
    ([, child]) => child !== undefined && typeof child !== "function",
  );
}

function formatYamlKey(value) {
  return /^[A-Za-z_][A-Za-z0-9_-]*$/.test(value)
    ? value
    : JSON.stringify(value);
}

function formatYamlScalar(value, indent) {
  if (value == null) return "null";
  if (typeof value === "boolean") return value ? "true" : "false";
  if (typeof value === "number") {
    return Number.isFinite(value) ? String(value) : "null";
  }
  if (typeof value !== "string") {
    return JSON.stringify(value) ?? String(value);
  }
  if (value.includes("\n")) {
    const pad = " ".repeat(indent);
    const lines = value
      .split("\n")
      .map((line) => `${pad}${line}`)
      .join("\n");
    return `|\n${lines}`;
  }
  return canUsePlainYamlScalar(value) ? value : JSON.stringify(value);
}

function canUsePlainYamlScalar(value) {
  if (!value || value.trim() !== value) return false;
  if (/[\u0000-\u001f\u007f]/.test(value)) return false;
  if (/^[\s\-?:,[\]{}#&*!|>'"%@`]/.test(value)) return false;
  if (/:\s|#/.test(value)) return false;
  if (/^(?:true|false|null|yes|no|on|off|nan|inf|~)$/i.test(value)) {
    return false;
  }
  if (/^[-+]?(?:0|[1-9]\d*)(?:\.\d+)?(?:e[-+]?\d+)?$/i.test(value)) {
    return false;
  }
  if (/^\d{4}-\d{2}-\d{2}(?:$|[T\s])/.test(value)) return false;
  return true;
}

export function issueList(issues, title = "Load and graph issues") {
  if (!Array.isArray(issues) || issues.length === 0) return "";
  const list = issues
    .map((issue) => (
      `<li>${htmlEscape(issue.message || JSON.stringify(issue))}</li>`
    ))
    .join("");
  return (
    `<details open><summary>${htmlEscape(title)}</summary>`
    + `<ul>${list}</ul></details>`
  );
}

function formatDetail(item) {
  if (item == null) return "";
  if (typeof item === "string") return item;
  return JSON.stringify(item);
}
