import { test } from "node:test";
import * as assert from "node:assert/strict";
import { displayNameProblem, newPasswordGaps, passwordProblems, passwordStrength, usernameProblem } from "../lib/password-policy";
import { safeNext } from "../lib/safe-next";
import { MEMBERS_ONLY_RESEARCH, membersOnlyPath } from "../lib/members-only";

test("a strong password passes every rule", () => {
  assert.deepEqual(passwordProblems("Kettle-Harbour-91!", { email: "ada@example.com", username: "ada_l" }), []);
  assert.ok(passwordStrength("Kettle-Harbour-91!").score >= 3);
});

test("each password rule is enforced", () => {
  const ctx = { email: "henry@example.com", username: "deal_watcher" };
  assert.ok(passwordProblems("Short1!", ctx).some((p) => p.includes("12 characters")));
  assert.ok(passwordProblems("alllowercase123!", ctx).some((p) => p.includes("capital")));
  assert.ok(passwordProblems("ALLUPPERCASE123!", ctx).some((p) => p.includes("lowercase")));
  assert.ok(passwordProblems("NoNumbersHere!!", ctx).some((p) => p.includes("number")));
  assert.ok(passwordProblems("NoSymbolsHere123", ctx).some((p) => p.includes("symbol")));
  assert.ok(passwordProblems("Aaaaa-Harbour-91!", ctx).some((p) => p.includes("repeated")));
  assert.ok(passwordProblems("Henry-Harbour-91!", ctx).some((p) => p.includes("username or email")));
  assert.ok(passwordProblems("My-Deal_Watcher-9!", ctx).some((p) => p.includes("username or email")));
  assert.ok(passwordProblems("Password-Harbour-1!", ctx).some((p) => p.includes("common")));
  assert.deepEqual(passwordProblems("x".repeat(129)), ["Use at most 128 characters."]);
});

test("username and nickname rules", () => {
  assert.equal(usernameProblem("deal_watcher7"), null);
  assert.equal(usernameProblem("Deal_Watcher7"), null);          // normalised to lowercase
  assert.ok(usernameProblem("ab"));
  assert.ok(usernameProblem("_leading"));
  assert.ok(usernameProblem("trailing_"));
  assert.ok(usernameProblem("has space"));
  assert.ok(usernameProblem("a".repeat(21)));
  assert.equal(displayNameProblem("Ada Lovelace"), null);
  assert.ok(displayNameProblem("   "));
  assert.ok(displayNameProblem("<script>"));
});

test("return paths stay on this site", () => {
  assert.equal(safeNext("/markets?x=1"), "/markets?x=1");
  assert.equal(safeNext("/deals/abc"), "/deals/abc");
  assert.equal(safeNext("/account/security"), "/account/security");
  for (const bad of ["https://evil.example", "//evil.example", "/\\evil.example", "/api/data/me", "javascript:alert(1)", "", null]) {
    assert.equal(safeNext(bad), "/", String(bad));
  }
});

test("new-password gaps name what is missing, in order", () => {
  assert.deepEqual(newPasswordGaps("", ""), ["a new password"]);
  assert.match(newPasswordGaps("Kettle-Nairobi-91!", "Kettle-Nairobi-91!")[0], /lagos, kenya/);
  assert.deepEqual(newPasswordGaps("Kettle-Harbour-91!", "Kettle-Harbour-91?"), ["the same password retyped"]);
  assert.deepEqual(newPasswordGaps("Kettle-Harbour-91!", "Kettle-Harbour-91!"), []);
});

test("a members-only research page is gated on its page address and its data address, and nothing else", () => {
  const [id] = [...MEMBERS_ONLY_RESEARCH];
  assert.equal(membersOnlyPath(`/shared/research/${id}`), "page");
  assert.equal(membersOnlyPath(`/shared/research/${id.toUpperCase()}/`), "page");
  assert.equal(membersOnlyPath(`/api/data/shared-research/${id}`), "data");
  assert.equal(membersOnlyPath("/shared/research/00000000-0000-4000-8000-000000000000"), null);   // an ordinary shared page
  assert.equal(membersOnlyPath(`/shared/research/${id}/opengraph-image`), null);
  assert.equal(membersOnlyPath("/api/data/shared-research/00000000-0000-4000-8000-000000000000"), null);
});
