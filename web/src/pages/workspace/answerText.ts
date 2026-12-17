const ROW = /^\s*[•*-]?\s*([^|\n]{1,60}?)\s*\|\s*([^|\n]+?)\s*$/;

function tidy(value: string): string {
  return value.replace(/\(\s+/g, '(').replace(/\s+\)/g, ')').replace(/\s{2,}/g, ' ').trim();
}

export function formatAnswerText(text: string): string {
  return text
    .split('\n')
    .map((line) => {
      if (/^\s*\|/.test(line) || /^[\s|:-]+$/.test(line)) return line;
      const match = ROW.exec(line);
      if (!match) return line;
      const label = tidy(match[1]);
      const value = tidy(match[2]);
      if (!label || !value || /^-+$/.test(label)) return line;
      return `${label}: ${value}`;
    })
    .join('\n');
}
