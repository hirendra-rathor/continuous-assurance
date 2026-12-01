export const NODE_SIZE = Object.freeze({
  width: 224,
  height: 66,
});
export const FACET_HEADER = 66;
export const INTERNAL_ROW_HEIGHT = 32;

export function truncate(value, maxLength) {
  const text = String(value || "");
  if (text.length <= maxLength) return text;
  return `${text.slice(0, Math.max(0, maxLength - 1)).trimEnd()}…`;
}
