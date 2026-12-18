"use client";

import { ErrorNote } from "../../../../components/app/ui";
import { useEffect, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { Container } from "../../../../components/primitives";
import { ApiError } from "../../../../lib/api";
import { AFRICAN_COUNTRIES, INVESTOR_HOME_COUNTRIES } from "../../../../lib/countries";
import { DEAL_TYPES, SECTORS, post } from "../../../../lib/market";

type Created = { id: string; title: string; transaction_count: number; period_start: string; period_end: string };
/** A country from a link's ?country= (an ISO code or a name) as its ISO code, or "" for all of Africa. */
function countryCode(value: string | null): string {
  const v = (value || "").trim().toLowerCase();
  const hit = AFRICAN_COUNTRIES.find(([code, name]) => code.toLowerCase() === v || name.toLowerCase() === v);
  return hit ? hit[0] : "";
}
const label = (value: string) => value.replace(/_/g, " ").replace(/\b\w/g, (m) => m.toUpperCase());

export default function NewMarketBriefPage() {
  const router = useRouter();
  const [lookback, setLookback] = useState("30");
  const [country, setCountry] = useState("");
  const [sector, setSector] = useState("");
  const [investorCountry, setInvestorCountry] = useState("");
  const [dealType, setDealType] = useState("");
  const [audience, setAudience] = useState("Investment banking analyst");
  const [researchQuestion, setResearchQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [parentBriefId, setParentBriefId] = useState("");

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    if (params.has("lookback_days")) setLookback(params.get("lookback_days") || "30");
    if (params.has("country")) setCountry(countryCode(params.get("country")));
    if (params.has("sector")) setSector(params.get("sector") || "");
    if (params.has("investor_country")) {
      const v = (params.get("investor_country") || "").toUpperCase();
      if ([...INVESTOR_HOME_COUNTRIES, ...AFRICAN_COUNTRIES].some(([code]) => code === v)) setInvestorCountry(v);
    }
    if (params.has("deal_type")) setDealType(params.get("deal_type") || "");
    if (params.has("audience")) setAudience(params.get("audience") || "Investment banking analyst");
    if (params.has("question")) setResearchQuestion(params.get("question") || "");
    if (params.has("parent_brief_id")) setParentBriefId(params.get("parent_brief_id") || "");
  }, []);

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (loading) return;
    setLoading(true);
    setError(null);
    try {
      const result = await post<Created>("/api/market-briefs", {
        lookback_days: Number(lookback),
        ...(country ? { country } : {}),
        ...(sector ? { sector } : {}),
        ...(investorCountry ? { investor_country: investorCountry } : {}),
        ...(dealType ? { deal_type: dealType } : {}),
        audience,
        ...(researchQuestion.trim() ? { research_question: researchQuestion.trim() } : {}),
        ...(parentBriefId ? { parent_brief_id: parentBriefId } : {}),
      });
      router.push("/market-briefs/" + encodeURIComponent(result.id));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not generate the market brief. Please try again.");
      setLoading(false);
    }
  }

  return (
    <Container className="max-w-3xl py-10 lg:py-14">
      <Link href="/briefs" className="text-sm text-[color:var(--muted)] hover:text-[color:var(--text)]">← All briefs</Link>
      <p className="eyebrow mt-8">New market brief</p>
      <h1 className="h2 mt-3 text-[2rem] sm:text-[2.5rem]">{parentBriefId ? "Update market intelligence" : "Deals & M&A intelligence"}</h1>
      {parentBriefId && <p className="mt-2 text-sm text-[color:var(--muted)]">A new version will be saved and linked to the previous brief. The original report will remain unchanged.</p>}
      <p className="mt-3 max-w-2xl text-[0.9375rem] leading-relaxed text-[color:var(--muted)]">
        Get a sourced report on deal activity in any African country or sector, or by investors from a given country, ready for a
        pitch, an investment committee or a client newsletter, in minutes. It combines our deal records with live web research, cites every fact, and keeps what was
        reported apart from what it means. For a single company, use a company brief.
      </p>

      {loading ? (
        <div className="panel mt-8 p-5" role="status" aria-live="polite">
          <p className="font-medium">Building your market brief…</p>
          <p className="mt-2 text-sm text-[color:var(--muted)]">Filtering stored transactions, searching live news and web sources, synthesizing evidence with the configured LLM, checking citations, and assembling comparable activity.</p>
        </div>
      ) : (
        <form onSubmit={submit} className="panel mt-8 space-y-5 p-5 sm:p-6">
          <label className="block">
            <span className="mb-1.5 block text-sm text-[color:var(--muted)]">Geography</span>
            <select value={country} onChange={(e) => setCountry(e.target.value)} className="field" aria-label="Geography">
              <option value="">All of Africa</option>
              {AFRICAN_COUNTRIES.map(([code, name]) => <option key={code} value={code}>{name}</option>)}
            </select>
            <span className="mt-1.5 block text-xs text-[color:var(--dim)]">All 54 African countries are covered. Pick one to narrow the brief, or keep All of Africa.</span>
          </label>
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="block">
              <span className="mb-1.5 block text-sm text-[color:var(--muted)]">Period</span>
              <select value={lookback} onChange={(e) => setLookback(e.target.value)} className="field">
                <option value="30">Last 30 days</option>
                <option value="90">Last 90 days</option>
                <option value="180">Last 180 days</option>
                <option value="365">Last 12 months</option>
              </select>
            </label>
            <label className="block">
              <span className="mb-1.5 block text-sm text-[color:var(--muted)]">Audience</span>
              <select value={audience} onChange={(e) => setAudience(e.target.value)} className="field">
                <option>Investment banking analyst</option>
                <option>Private equity investor</option>
                <option>Venture capital investor</option>
                <option>Corporate strategy team</option>
                <option>Market research analyst</option>
                <option>Retail investor (plain language)</option>
              </select>
            </label>
            <label className="block">
              <span className="mb-1.5 block text-sm text-[color:var(--muted)]">Sector</span>
              <select value={sector} onChange={(e) => setSector(e.target.value)} className="field">
                <option value="">All sectors</option>
                {SECTORS.map((s) => <option key={s} value={s}>{label(s)}</option>)}
              </select>
            </label>
            <label className="block">
              <span className="mb-1.5 block text-sm text-[color:var(--muted)]">Investors from</span>
              <select value={investorCountry} onChange={(e) => setInvestorCountry(e.target.value)} className="field" aria-label="Investors from">
                <option value="">Anywhere</option>
                <optgroup label="Outside Africa">
                  {INVESTOR_HOME_COUNTRIES.map(([code, name]) => <option key={code} value={code}>{name}</option>)}
                </optgroup>
                <optgroup label="In Africa">
                  {AFRICAN_COUNTRIES.map(([code, name]) => <option key={code} value={code}>{name}</option>)}
                </optgroup>
              </select>
              <span className="mt-1.5 block text-xs text-[color:var(--dim)]">Only deals with an investor, lender or buyer based there, such as US funds in Kenya.</span>
            </label>
            <label className="block">
              <span className="mb-1.5 block text-sm text-[color:var(--muted)]">Transaction type</span>
              <select value={dealType} onChange={(e) => setDealType(e.target.value)} className="field">
                <option value="">All transaction types</option>
                {DEAL_TYPES.map((t) => <option key={t} value={t}>{label(t)}</option>)}
              </select>
            </label>
          </div>
          <label className="block">
            <span className="mb-1.5 block text-sm text-[color:var(--muted)]">Research focus (optional)</span>
            <textarea
              value={researchQuestion}
              onChange={(e) => setResearchQuestion(e.target.value)}
              maxLength={500}
              rows={4}
              placeholder="e.g. Which recent fintech transactions suggest consolidation, who are the active buyers, and what should an investment banking analyst investigate next?"
              className="field min-h-24 w-full resize-y"
            />
            <span className="mt-1.5 block text-xs text-[color:var(--dim)]">The LLM uses this to guide hybrid research across stored deals and live web/news results. Specific questions usually produce more useful briefs.</span>
          </label>
          <div className="rounded-lg border hairline p-4">
            <p className="text-sm font-medium">What the report includes</p>
            <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-[color:var(--muted)]">
              <li>Transaction counts and disclosed values, with sample limitations stated</li>
              <li>Key transactions, source links and single-source/corroborated labels</li>
              <li>Descriptive activity patterns and comparable transactions</li>
              <li>LLM-written analysis informed by hybrid database and live web/news search</li>
              <li>Numbered evidence with clickable source links and citation checks</li>
              <li>Methodology, period and data-coverage caveats</li>
            </ul>
          </div>
          {error && <ErrorNote message={error} />}
          <button type="submit" className="btn btn-primary w-full sm:w-auto">Generate market brief</button>
        </form>
      )}
    </Container>
  );
}
