import { readFileSync } from "node:fs";
import { renderMermaidSVG } from "beautiful-mermaid";

// The renderer normally emits a web font import and global CSS. The manual
// owns all typography and colors. Scope marker IDs to each inline diagram.
const diagrams = JSON.parse(readFileSync(0, "utf8")).map((source, i) => {
  if (!source.startsWith("flowchart ")) throw Error("Expected a flowchart");
  const svg = renderMermaidSVG(source, {transparent: true, font: "Arial", padding: 18})
    .replace(/<style>[\s\S]*?<\/style>/g, "")
    .replace(/ style="--bg:[^"]*"/, "")
    .replaceAll("arrowhead", "arrowhead-" + i)
    .replaceAll('rx="0" ry="0"', 'rx="7" ry="7"');
  if (/<(?:script|image|foreignObject|style)\b|\bon\w+=|href=|url\((?!#)|@import/i.test(svg)) {
    throw Error("Unsafe SVG content");
  }
  return svg;
});
process.stdout.write(JSON.stringify(diagrams));
