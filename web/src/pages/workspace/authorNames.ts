export interface SplitName {
  family: string;
  given?: string;
}

export function splitAuthorName(raw: string): SplitName {
  const name = raw.trim().replace(/\s+/g, " ");
  if (name.includes(",")) {
    const [family, ...rest] = name.split(",");
    const given = rest.join(",").trim();
    return given ? { family: family.trim(), given } : { family: family.trim() };
  }
  const idx = name.lastIndexOf(" ");
  if (idx === -1) return { family: name };
  return { family: name.slice(idx + 1), given: name.slice(0, idx) };
}
