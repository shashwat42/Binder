import test from "node:test";
import assert from "node:assert/strict";
import { File } from "node:buffer";
import { validateFile } from "../../extension/files.js";
import { formatFor, MAX_FILE_BYTES } from "../../extension/formats.js";

function zip({ size = 12, compressed = 12, count = 1, offset = 0 } = {}) {
  const bytes = new Uint8Array(98), view = new DataView(bytes.buffer);
  view.setUint32(0, 0x04034b50, true);
  view.setUint32(30, 0x02014b50, true);
  view.setUint32(50, compressed, true); view.setUint32(54, size, true);
  view.setUint32(72, offset, true); view.setUint32(76, 0x06054b50, true);
  view.setUint16(84, count, true); view.setUint16(86, count, true);
  view.setUint32(88, 46, true); view.setUint32(92, 30, true);
  return new File([bytes], "document.docx");
}

test("routes supported names case-insensitively without MIME-based executable fallbacks", () => {
  assert.equal(formatFor("Quarter.XLSX").viewer, "xlsx");
  assert.equal(formatFor("report.docx.exe"), null);
  assert.equal(formatFor("archive.zip"), null);
  assert.equal(formatFor("deck.ppt"), null);
});
test("rejects an oversized input before reading bytes", async () => {
  await assert.rejects(validateFile({ name: "large.pdf", size: MAX_FILE_BYTES + 1, slice() { throw new Error("read"); } }), /64 MB/);
});
test("rejects empty and unsupported files", async () => {
  await assert.rejects(validateFile(new File([], "empty.txt")), /empty/);
  await assert.rejects(validateFile(new File(["data"], "app.exe")), /format/);
});
test("allows ordinary text and bounded ZIP metadata", async () => {
  assert.equal((await validateFile(new File(["local file"], "notes.txt"))).viewer, "text");
  assert.equal((await validateFile(zip())).viewer, "docx");
});
test("refuses declared ZIP expansion bombs, ZIP64 sentinels and excessive entries", async () => {
  await assert.rejects(validateFile(zip({ size: 64000000, compressed: 1 })), /archive preview limits/);
  await assert.rejects(validateFile(zip({ size: 0xffffffff })), /archive preview limits/);
  await assert.rejects(validateFile(zip({ count: 65535 })), /ZIP directory/);
});
test("refuses corrupt ZIP directories and out-of-bounds entry offsets", async () => {
  await assert.rejects(validateFile(new File(["PKbroken"], "bad.docx")), /invalid ZIP/);
  await assert.rejects(validateFile(zip({ offset: 30 })), /archive preview limits/);
});
