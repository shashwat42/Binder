// Browser routes use the same packaged renderers as the Android application.
const groups = [
  ["pdf", "PDF", "pdf", true, true],
  ["docx docm dotx dotm", "Word", "docx", true, true],
  ["xlsx xlsm xltx xltm xlsb xls ods csv tsv", "Spreadsheet", "xlsx", false, true],
  ["pptx pptm ppsx ppsm potx potm", "Presentation", "pptx", false, false],
  ["md markdown", "Markdown", "md", true, false],
  ["txt log json xml yaml yml css js ts py java kt kts c h cpp hpp sh sql srt", "Text", "text", true, false],
  ["doc odt rtf", "Document", "prose", true, true],
  ["epub", "Book", "epub", true, true],
];

export const MAX_FILE_BYTES = 64 * 1024 * 1024;
export const MAX_OPEN_FILES = 20;
export const ACCEPT = groups.flatMap(([extensions]) => extensions.split(" ").map(x => "." + x)).join(",");

export function formatFor(name) {
  const ext = name.slice(name.lastIndexOf(".") + 1).toLowerCase();
  const group = groups.find(([extensions]) => extensions.split(" ").includes(ext));
  if (!group) return null;
  return { ext, label: group[1], viewer: group[2], search: group[3], night: group[4] };
}

export function sizeLabel(bytes) {
  return bytes < 1024 * 1024 ? `${Math.max(1, Math.round(bytes / 1024))} KB` : `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}
