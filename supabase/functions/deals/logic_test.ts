import { assertEquals } from "jsr:@std/assert";
import {
  behaviouralInterestScores,
  countIndependentStories,
  isInvestmentOpportunity,
  normaliseName,
  rerankWithBehaviouralInterest,
  searchDeals,
} from "./logic.ts";

Deno.test("normalises names consistently with the Python deal search", () => {
  assertEquals(normaliseName("Côte d'Ivoire Holdings"), "cote d ivoire");
  assertEquals(normaliseName("Acme Corporation Ltd."), "acme");
});

Deno.test("separates proposed investment solicitations from completed transactions", () => {
  assertEquals(isInvestmentOpportunity({ record_type: "investment_opportunity" }), true);
  assertEquals(isInvestmentOpportunity({ record_type: "transaction", headline: "Project seeking investors" }), false);
  assertEquals(isInvestmentOpportunity({ headline: "Project seeking investors for expansion" }), true);
  assertEquals(isInvestmentOpportunity({ headline: "Company raises $10m as it seeks fresh capital" }), false);
});

Deno.test("groups syndicated copies and near-identical source stories", () => {
  assertEquals(countIndependentStories([
    { title: "Acme raises $10 million in Nigeria", publisher: "Reuters" },
    { title: "Acme raises $10 million in Nigeria", publisher: "Business Daily" },
  ]), 1);
  assertEquals(countIndependentStories([
    { title: "Acme raises $10 million in Nigeria", publisher: "Reuters" },
    { title: "Different bank acquires a Kenyan lender", publisher: "Business Daily" },
  ]), 2);
});

Deno.test("builds behavioural scores only after independent audience thresholds", () => {
  const scores = behaviouralInterestScores({
    top_deals: [
      { deal_id: "eligible", impressions: 5, unique_impression_visitors: 3, unique_openers: 2, opens: 2 },
      { deal_id: "few-impressions", impressions: 4, unique_impression_visitors: 3, unique_openers: 2, opens: 2 },
      { deal_id: "few-visitors", impressions: 10, unique_impression_visitors: 2, unique_openers: 2, opens: 2 },
      { deal_id: "malformed", impressions: "five", unique_impression_visitors: 10, unique_openers: 3, opens: 2 },
    ],
  });
  assertEquals(Object.keys(scores), ["eligible"]);
  assertEquals(Math.abs(scores.eligible - 0.6521739130434783) < 1e-12, true);
});

Deno.test("behavioural ranking can only make a small tie-breaking adjustment", () => {
  const rows = Array.from({ length: 100 }, (_, index) => ({ id: String(index), rank: index }));
  const reranked = rerankWithBehaviouralInterest(rows, { "1": 1 });
  assertEquals(reranked[0].id, "1");
  assertEquals(reranked.length, rows.length);
});

Deno.test("search applies country, type, sector, investor, amount and text filters", () => {
  const rows = [
    {
      id: "1",
      record_type: "transaction",
      headline: "Acme raises $10m",
      target: "Acme Plc",
      buyer: "Investor A",
      seller: "Founder",
      investors: ["Investor B"],
      countries: ["NG"],
      deal_type: "equity_funding",
      sector: "Fintech",
      announced: "2026-11-01",
      amount_usd: 10_000_000,
      sources: [
        { title: "Acme raises $10 million in Nigeria", publisher: "Reuters" },
        { title: "Acme raises $10 million in Nigeria", publisher: "Business Daily" },
      ],
    },
    {
      id: "2",
      record_type: "transaction",
      headline: "Kenyan bank acquired",
      target: "Beta Bank",
      buyer: "Investor C",
      countries: ["KE"],
      deal_type: "acquisition",
      sector: "Banking",
      announced: "2026-10-01",
      amount_usd: 20_000_000,
      sources: [],
    },
    {
      id: "3",
      record_type: "investment_opportunity",
      headline: "Project seeking investors",
      target: "Gamma",
      countries: ["NG"],
      deal_type: "equity_funding",
      sector: "Fintech",
      announced: "2026-12-01",
      amount_usd: 8_000_000,
    },
  ];

  const result = searchDeals(rows, {
    q: "acme",
    country: "NG",
    type: "equity_funding",
    sector: "Fintech",
    investor: "Investor B",
    minUsd: 5_000_000,
    limit: 50,
    offset: 0,
    chronological: true,
  });

  assertEquals(result.total_in_database, 2);
  assertEquals(result.total_matching, 1);
  assertEquals(result.count, 1);
  assertEquals(result.deals[0].id, "1");
  assertEquals(result.deals[0].independent_stories, 1);
  assertEquals(result.deals[0].verification, "single source");
});

Deno.test("search paginates after sorting the full matching result set", () => {
  const rows = [
    { id: "old", record_type: "transaction", headline: "Old deal", announced: "2024-01-01" },
    { id: "new", record_type: "transaction", headline: "New deal", announced: "2026-01-01" },
  ];
  const result = searchDeals(rows, {
    limit: 1,
    offset: 1,
    chronological: true,
  });
  assertEquals(result.total_matching, 2);
  assertEquals(result.deals[0].id, "old");
});
