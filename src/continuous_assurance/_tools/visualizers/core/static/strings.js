export function htmlEscape(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

export function text(value) {
  return value == null || value === "" ? "" : String(value);
}

export function count(items) {
  return Array.isArray(items) ? items.length : 0;
}

export function classNames(...names) {
  return names.filter(Boolean).join(" ");
}

export function truncate(value, maxLength) {
  const stringValue = String(value ?? "");
  if (stringValue.length <= maxLength) return stringValue;
  return `${stringValue.slice(0, Math.max(0, maxLength - 3))}...`;
}

export function wrapText(value, maxCharacters = 29, maxLines = 2) {
  const words = String(value ?? "").trim().split(/\s+/).filter(Boolean);
  const lines = [];
  let line = "";
  for (const word of words) {
    const next = line ? `${line} ${word}` : word;
    if (next.length <= maxCharacters) {
      line = next;
    } else {
      if (line) lines.push(line);
      line = word;
    }
  }
  if (line) lines.push(line);
  if (lines.length <= maxLines) return lines;

  const visible = lines.slice(0, maxLines);
  visible[maxLines - 1] = truncate(
    visible[maxLines - 1],
    maxCharacters - 3,
  );
  return visible;
}

export function searchText(value) {
  const parts = [];
  function visit(item) {
    if (item == null) return;
    if (["string", "number", "boolean"].includes(typeof item)) {
      parts.push(String(item));
    } else if (Array.isArray(item)) {
      for (const child of item) visit(child);
    } else if (typeof item === "object") {
      for (const child of Object.values(item)) visit(child);
    }
  }
  visit(value);
  return parts.join(" ").toLowerCase();
}
