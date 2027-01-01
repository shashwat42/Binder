import { MAX_FILE_BYTES, formatFor } from "./formats.js";

// Inspect only bounded ZIP metadata; never expand an archive in the privileged shell.
export async function validateFile(file) {
  const format = formatFor(file.name);
  if (!format) throw new Error("This format is not in the browser preview yet. Try a PDF, document, spreadsheet, presentation or book.");
  if (!file.size) throw new Error("This file is empty.");
  if (file.size > MAX_FILE_BYTES) throw new Error("This file exceeds the 64 MB local preview limit.");
  const signature = new Uint8Array(await file.slice(0, 4).arrayBuffer());
  if (signature[0] !== 0x50 || signature[1] !== 0x4b) return format;
  const tailStart = Math.max(0, file.size - 65557);
  const tail = new DataView(await file.slice(tailStart).arrayBuffer());
  let end = -1;
  for (let at = tail.byteLength - 22; at >= 0; at--) {
    if (tail.getUint32(at, true) === 0x06054b50 && at + 22 + tail.getUint16(at + 20, true) === tail.byteLength) { end = at; break; }
  }
  if (end < 0) throw new Error("This document has an invalid ZIP directory.");
  const count = tail.getUint16(end + 10, true);
  const bytes = tail.getUint32(end + 12, true);
  const start = tail.getUint32(end + 16, true);
  if (tail.getUint16(end + 4, true) || tail.getUint16(end + 6, true) || tail.getUint16(end + 8, true) !== count || count > 10000 || bytes > 4 * 1024 * 1024 || start + bytes > tailStart + end) {
    throw new Error("This document uses an oversized or unsupported ZIP directory.");
  }
  const directory = new DataView(await file.slice(start, start + bytes).arrayBuffer());
  let at = 0, expanded = 0;
  for (let n = 0; n < count; n++) {
    if (at + 46 > bytes || directory.getUint32(at, true) !== 0x02014b50) throw new Error("This document has a damaged ZIP directory.");
    const compressed = directory.getUint32(at + 20, true);
    const size = directory.getUint32(at + 24, true);
    const offset = directory.getUint32(at + 42, true);
    expanded += size;
    if (size > 64 * 1024 * 1024 || expanded > 256 * 1024 * 1024 || offset >= start || (size > 1024 * 1024 && size > Math.max(1, compressed) * 1000)) {
      throw new Error("This document exceeds the safe archive preview limits.");
    }
    at += 46 + directory.getUint16(at + 28, true) + directory.getUint16(at + 30, true) + directory.getUint16(at + 32, true);
    if (at > bytes) throw new Error("This document has a damaged ZIP directory.");
  }
  if (at !== bytes) throw new Error("This document has unsupported ZIP metadata.");
  return format;
}
