import { test } from "node:test";
import * as assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { REPORT_TOPICS, TOPICS, feedLinks, forTopic, jsonFeed, newestFirst, rssFeed, topicBySlug, type FeedReport } from "../lib/report-feed";

const R = (href: string, publishedAt: string, extra: Partial<FeedReport> = {}): FeedReport => ({
  title: `Title of ${href}`, description: "A & B <c>", publishedAt, version: "Version 1", href, ...extra,
});
const sample = [
  R("/reports/nigeria-capital-evidence-2026", "2026-12-18", { pdf: "/reports/x.pdf" }),
  R("/reports/ngx-corporate-actions-2026", "2026-12-31"),
  R("/reports/african-energy-capital-flows-2026", "2026-12-17"),
];
const base = { base: "https://example.test/", siteTitle: "Deal Intelligence" };

test("newest report comes first whatever the listed order", () => {
  assert.deepEqual(newestFirst(sample).map((r) => r.publishedAt), ["2026-12-31", "2026-12-18", "2026-12-17"]);
});

test("a topic keeps only its reports", () => {
  assert.deepEqual(forTopic(sample, "markets").map((r) => r.href), ["/reports/ngx-corporate-actions-2026"]);
  assert.equal(forTopic(sample).length, 3);
  assert.equal(forTopic(sample, "health").length, 0);
});

test("RSS escapes text, orders by date and names the right feed", () => {
  const xml = rssFeed(sample, base);
  assert.ok(xml.includes("A &amp; B &lt;c&gt;"));
  assert.ok(xml.indexOf("ngx-corporate-actions") < xml.indexOf("nigeria-capital-evidence"));
  assert.ok(xml.includes('href="https://example.test/reports/feed.xml"'));
  assert.ok(xml.includes("<lastBuildDate>Thu, 31 Dec 2026 00:00:00 GMT</lastBuildDate>"));
  const topic = rssFeed(sample, { ...base, topic: topicBySlug("markets") });
  assert.ok(topic.includes("Markets research reports") && topic.includes("reports/feeds/markets/rss.xml"));
  assert.ok(!topic.includes("nigeria-capital-evidence"));
});

test("JSON Feed is valid 1.1 with absolute urls, dates, tags and the PDF", () => {
  const f = JSON.parse(jsonFeed(sample, base));
  assert.equal(f.version, "https://jsonfeed.org/version/1.1");
  assert.equal(f.feed_url, "https://example.test/reports/feed.json");
  assert.equal(f.items[0].id, "https://example.test/reports/ngx-corporate-actions-2026");
  assert.equal(f.items[0].date_published, "2026-12-31T00:00:00Z");
  assert.equal(f.items[0]._version, "Version 1");
  const cap = f.items.find((i: { url: string }) => i.url.endsWith("nigeria-capital-evidence-2026"));
  assert.deepEqual(cap.attachments, [{ url: "https://example.test/reports/x.pdf", mime_type: "application/pdf" }]);
  assert.deepEqual(cap.tags, ["nigeria", "financing"]);
});

test("no em or en dashes in feed text, and every topic has reports and a link pair", () => {
  for (const t of [undefined, ...TOPICS]) {
    const o = { ...base, topic: t };
    assert.ok(!/[\u2013\u2014]/.test(rssFeed(sample, o) + jsonFeed(sample, o)));
  }
  assert.equal(feedLinks().length, TOPICS.length + 1);
});

test("every published report is in at least one topic and every topic names a known report", () => {
  const src = readFileSync("lib/publications.ts", "utf8");
  const hrefs = [...src.matchAll(/^\s+href: "(\/reports\/[^"]+)"/gm)].map((m) => m[1]);
  assert.ok(hrefs.length >= 10);
  for (const h of hrefs) assert.ok((REPORT_TOPICS[h] ?? []).length > 0, `${h} has no topic`);
  for (const h of Object.keys(REPORT_TOPICS)) assert.ok(hrefs.includes(h), `${h} is not published`);
  for (const t of TOPICS) assert.ok(hrefs.some((h) => REPORT_TOPICS[h].includes(t.slug)), `${t.slug} has no reports`);
});
