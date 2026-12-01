import { test } from "node:test";
import * as assert from "node:assert/strict";
import { answerBlocks, briefKind, briefSummary, briefTitle, inlineParts } from "../lib/shared-research";

test("titles: a company query reads as the company, a market-event prompt as the event", () => {
  assert.equal(briefTitle("niteon"), "Niteon");
  const ev = 'Investigate this recent market event: "City county fined Sh20m for dumping waste at Kenya Power offices". Summarize what happened.';
  assert.equal(briefTitle(ev), "City county fined Sh20m for dumping waste at Kenya Power offices");
  assert.equal(briefKind(ev), "Market event brief");
  assert.equal(briefKind("Niteon"), "Research brief");
});

test("short uncited lines become headings; cited sentences stay paragraphs; bullets become lists", () => {
  const blocks = answerBlocks("Niteon is a B2B marketplace [12].\n\nGrants and Awards\n\nIt won a grant [9].\n\n- one [1]\n- two [2]\n\n## What Remains Unconfirmed");
  assert.deepEqual(blocks.map((b) => b.kind), ["paragraph", "heading", "paragraph", "list", "heading"]);
  assert.equal((blocks[4] as { text: string }).text, "What Remains Unconfirmed");
});

test("runs of citation markers are grouped", () => {
  const parts = inlineParts("Founded in 2022 [12][13] [15]. Raised **$5M** [9].");
  const cites = parts.filter((p) => p.kind === "cite").map((p) => (p as { refs: number[] }).refs);
  assert.deepEqual(cites, [[12, 13, 15], [9]]);
  assert.ok(parts.some((p) => p.kind === "bold" && p.text === "$5M"));
});

test("link-preview summary is the first sentence without markers", () => {
  assert.equal(briefSummary("Niteon is a B2B marketplace [12] [13]. It raised money [9]."), "Niteon is a B2B marketplace.");
});
