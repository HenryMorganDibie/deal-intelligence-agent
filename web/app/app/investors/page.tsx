"use client";

import Link from "next/link";
import { useEffect, useState, type FormEvent } from "react";
import { Container } from "../../../components/primitives";
import { ErrorNote, Loading, Pagination, Table, Td, usd, words } from "../../../components/app/ui";
import { ApiError } from "../../../lib/api";
import { SECTORS, get, type InvestorRow } from "../../../lib/market";

type Fund = { id: string; fund_or_manager: string; stage: string; amount_usd: number | null; lps: string[]; announced: string | null; headline: string };
const ROLES = ["", "investor", "lender", "acquirer", "seller", "lp", "gp"];
const KINDS = ["", "dfi", "multilateral", "private_equity", "private_credit", "venture_capital", "growth", "impact",
  "sovereign", "pension", "bank", "foundation", "corporate_venture", "accelerator", "investment_firm", "corporate"];
const STAGES = ["", "pre-seed", "seed", "series a", "series b", "series c", "series d", "growth", "bridge"];
type Tab = "investors" | "funds";
type InvestorFilters = {
  q: string; role: string; kind: string; sector: string; country: string; stage: string; dealType: string;
  since: string; until: string; minUsd: string; maxUsd: string; leadOnly: boolean;
};
type SavedScreen = { id: string; name: string; filters: InvestorFilters; source?: "browser" | "account" };
const SCREEN_KEY = "deal-intel:investor-screens";
const EMPTY_FILTERS: InvestorFilters = {
  q: "", role: "", kind: "", sector: "", country: "", stage: "", dealType: "",
  since: "", until: "", minUsd: "", maxUsd: "", leadOnly: false,
};
const TABS: [Tab, string][] = [["investors", "Investors"], ["funds", "Fund raises"]];
const MIN_SIZES: [string, string][] = [["", "Any round size"], ["1000000", "$1m+"], ["5000000", "$5m+"], ["20000000", "$20m+"],
  ["100000000", "$100m+"]];
const DEAL_TYPES = ["", "equity_funding", "debt_financing", "acquisition", "merger", "exit", "fund_raise", "ipo"];

function filtersFromUrl(params: URLSearchParams): InvestorFilters {
  return {
    q: params.get("q") ?? "", role: params.get("role") ?? "", kind: params.get("kind") ?? "",
    sector: params.get("sector") ?? "", country: params.get("country") ?? "", stage: params.get("stage") ?? "",
    dealType: params.get("deal_type") ?? "", since: params.get("since") ?? "", until: params.get("until") ?? "",
    minUsd: params.get("min_usd") ?? "", maxUsd: params.get("max_usd") ?? "",
    leadOnly: params.get("lead_only") === "true",
  };
}

export default function InvestorsPage() {
  // The open tab follows the address (#funds), so a link can open it directly.
  const [tab, setTab] = useState<Tab>("investors");
  const pick = (id: Tab) => {
    setTab(id);
    try { window.history.replaceState(null, "", `#${id}`); } catch { /* ignore */ }
  };
  useEffect(() => {
    const follow = () => {
      const h = window.location.hash.replace("#", "");
      if (TABS.some(([id]) => id === h)) setTab(h as Tab);
    };
    follow();
    window.addEventListener("hashchange", follow);
    return () => window.removeEventListener("hashchange", follow);
  }, []);
  const [role, setRole] = useState("");
  const [kind, setKind] = useState("");
  const [query, setQuery] = useState("");
  const [sector, setSector] = useState("");
  const [country, setCountry] = useState("");
  const [stage, setStage] = useState("");
  const [dealType, setDealType] = useState("");
  const [since, setSince] = useState("");
  const [until, setUntil] = useState("");
  const [minUsd, setMinUsd] = useState("");
  const [maxUsd, setMaxUsd] = useState("");
  const [leadOnly, setLeadOnly] = useState(false);
  const [dealsInScope, setDealsInScope] = useState<number | null>(null);
  const [dealsWithSources, setDealsWithSources] = useState(0);
  const [rows, setRows] = useState<InvestorRow[] | null>(null);
  const [funds, setFunds] = useState<Fund[] | null>(null);
  const [investorTotal, setInvestorTotal] = useState(0);
  const [investorOffset, setInvestorOffset] = useState(0);
  const [investorLimit, setInvestorLimit] = useState(50);
  const [fundTotal, setFundTotal] = useState(0);
  const [fundOffset, setFundOffset] = useState(0);
  const [fundLimit, setFundLimit] = useState(50);
  const [error, setError] = useState<string | null>(null);
  const [fundsError, setFundsError] = useState<string | null>(null);
  const [filtersReady, setFiltersReady] = useState(false);
  const [savedScreens, setSavedScreens] = useState<SavedScreen[]>([]);
  const [screenStorage, setScreenStorage] = useState<"loading" | "browser" | "account" | "unavailable">("loading");
  const [screenName, setScreenName] = useState("");
  const [screenError, setScreenError] = useState<string | null>(null);
  const [selected, setSelected] = useState<string[]>([]);

  const currentFilters = (): InvestorFilters => ({
    q: query, role, kind, sector, country, stage, dealType, since, until, minUsd, maxUsd, leadOnly,
  });
  const applyFilters = (f: InvestorFilters) => {
    setQuery(f.q); setRole(f.role); setKind(f.kind); setSector(f.sector); setCountry(f.country);
    setStage(f.stage); setDealType(f.dealType); setSince(f.since); setUntil(f.until);
    setMinUsd(f.minUsd); setMaxUsd(f.maxUsd); setLeadOnly(f.leadOnly); setInvestorOffset(0);
  };
  const persistScreens = (next: SavedScreen[]) => {
    try {
      window.localStorage.setItem(SCREEN_KEY, JSON.stringify(next.filter((s) => s.source !== "account")
        .map(({ source: _source, ...screen }) => screen)));
      setSavedScreens(next);
      setScreenError(null);
    } catch {
      setScreenError("This browser could not save the screen. Check its local storage settings.");
    }
  };
  const saveScreen = (event: FormEvent) => {
    event.preventDefault();
    const name = screenName.trim();
    if (!name) {
      setScreenError("Give this screen a name before saving.");
      return;
    }
    const next = [...savedScreens.filter((s) => s.source === "account" || s.name.toLowerCase() !== name.toLowerCase()),
      { id: `${Date.now()}`, name, filters: currentFilters(), source: "browser" as const }];
    persistScreens(next);
    setScreenName("");
  };

  const saveAccountScreen = async () => {
    const name = screenName.trim();
    if (!name) {
      setScreenError("Give this screen a name before saving.");
      return;
    }
    setScreenError(null);
    try {
      const existing = savedScreens.find((screen) => screen.source === "account" && screen.name.toLowerCase() === name.toLowerCase());
      const response = await fetch("/api/investor-screens", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id: existing?.id, name, filters: currentFilters() }),
      });
      const body = await response.json().catch(() => null);
      if (!response.ok) throw new Error(typeof body?.error === "string" ? body.error : "The screen could not be synced to your account.");
      const saved = body as { id: string; name: string; filters: InvestorFilters };
      setSavedScreens((current) => [
        ...current.filter((screen) => screen.source !== "account" || screen.id !== saved.id),
        { ...saved, source: "account" },
      ]);
      setScreenName("");
    } catch (err) {
      setScreenError(err instanceof Error ? err.message : "The screen could not be synced to your account.");
    }
  };

  const removeScreen = async (name: string) => {
    const target = savedScreens.find((screen) => screen.name.toLowerCase() === name.toLowerCase());
    if (!target) return;
    if (target.source !== "account") {
      persistScreens(savedScreens.filter((screen) => screen.id !== target.id));
      return;
    }
    try {
      const response = await fetch("/api/investor-screens", {
        method: "DELETE",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ id: target.id }),
      });
      const body = await response.json().catch(() => null);
      if (!response.ok) throw new Error(typeof body?.error === "string" ? body.error : "The saved screen could not be removed.");
      setSavedScreens((current) => current.filter((screen) => screen.id !== target.id));
      setScreenError(null);
    } catch (err) {
      setScreenError(err instanceof Error ? err.message : "The saved screen could not be removed.");
    }
  };

  useEffect(() => {
    const f = filtersFromUrl(new URLSearchParams(window.location.search));
    setQuery(f.q); setRole(f.role); setKind(f.kind); setSector(f.sector); setCountry(f.country);
    setStage(f.stage); setDealType(f.dealType); setSince(f.since); setUntil(f.until);
    setMinUsd(f.minUsd); setMaxUsd(f.maxUsd); setLeadOnly(f.leadOnly);
    setFiltersReady(true);
    let active = true;
    let localScreens: SavedScreen[] = [];
    try {
      const saved = JSON.parse(window.localStorage.getItem(SCREEN_KEY) ?? "[]") as SavedScreen[];
      if (Array.isArray(saved)) {
        localScreens = saved.filter((s) => typeof s?.id === "string" && typeof s?.name === "string" && s?.filters)
          .map((screen) => ({ ...screen, source: "browser" }));
      }
      setSavedScreens(localScreens);
    } catch {
      setScreenError("Saved screens could not be read from this browser.");
    }
    fetch("/api/investor-screens", { cache: "no-store" })
      .then(async (response) => {
        if (!active) return;
        if (response.status === 401) {
          setScreenStorage("browser");
          return;
        }
        if (!response.ok) throw new Error("Private saved screens could not be loaded.");
        const accountScreens = await response.json() as Omit<SavedScreen, "source">[];
        if (!active) return;
        setSavedScreens([...accountScreens.map((screen) => ({ ...screen, source: "account" as const })), ...localScreens]);
        setScreenStorage("account");
      })
      .catch(() => {
        if (!active) return;
        setScreenStorage("unavailable");
        setScreenError("Private saved screens could not be synced. Browser-saved screens remain available.");
      });
    return () => { active = false; };
  }, []);

  useEffect(() => {
    if (!filtersReady) return;
    const url = new URL(window.location.href);
    const f = currentFilters();
    const params: [string, string][] = [
      ["q", f.q.trim()], ["role", f.role], ["kind", f.kind], ["sector", f.sector], ["country", f.country.trim()],
      ["stage", f.stage], ["deal_type", f.dealType], ["since", f.since], ["until", f.until],
      ["min_usd", f.minUsd], ["max_usd", f.maxUsd], ["lead_only", f.leadOnly ? "true" : ""],
    ];
    for (const [key, value] of params) {
      if (value) url.searchParams.set(key, value);
      else url.searchParams.delete(key);
    }
    window.history.replaceState(null, "", url.toString());
  }, [filtersReady, query, role, kind, sector, country, stage, dealType, since, until, minUsd, maxUsd, leadOnly]);

  useEffect(() => {
    if (!filtersReady || tab !== "investors") return;
    let active = true;
    const load = () => {
      setError(null);
      get<{ investors: InvestorRow[]; total_matching: number; deals_in_scope: number; deals_with_sources: number }>("/api/investors", {
        q: query.trim() || undefined, role, kind, sector: sector || undefined, country: country.trim() || undefined,
        stage: stage || undefined, type: dealType || undefined, since: since || undefined, until: until || undefined,
        min_usd: minUsd || undefined, max_usd: maxUsd || undefined, lead_only: leadOnly ? "true" : undefined,
        limit: investorLimit, offset: investorOffset,
      })
        .then((r) => { if (active) {
          setRows(r.investors); setInvestorTotal(r.total_matching); setDealsInScope(r.deals_in_scope);
          setDealsWithSources(r.deals_with_sources ?? 0);
        } })
        .catch((err) => {
          if (!active) return;
          setError(err instanceof ApiError ? err.message : "Could not load investors.");
        });
    };
    setRows(null);
    load();
    const interval = window.setInterval(load, 5 * 60 * 1000);
    window.addEventListener("focus", load);
    return () => {
      active = false;
      window.clearInterval(interval);
      window.removeEventListener("focus", load);
    };
  }, [filtersReady, tab, query, role, kind, sector, country, stage, dealType, since, until, minUsd, maxUsd,
    leadOnly, investorOffset, investorLimit]);

  useEffect(() => {
    if (tab !== "funds") return;
    let active = true;
    const load = () => {
      setFundsError(null);
      get<{ funds: Fund[]; total_matching: number }>("/api/funds", { limit: fundLimit, offset: fundOffset })
        .then((r) => { if (active) { setFunds(r.funds); setFundTotal(r.total_matching); } })
        .catch((err) => {
          if (!active) return;
          setFundsError(err instanceof ApiError ? err.message : "Could not load fund raises.");
        });
    };
    load();
    const interval = window.setInterval(load, 5 * 60 * 1000);
    window.addEventListener("focus", load);
    return () => {
      active = false;
      window.clearInterval(interval);
      window.removeEventListener("focus", load);
    };
  }, [tab, fundOffset, fundLimit]);

  return (
    <Container className="py-10 lg:py-14">
      <header className="mb-6">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h1 className="h2 text-[1.75rem] sm:text-[2rem]">Investors</h1>
            <p className="mt-1.5 max-w-3xl text-[0.875rem] text-[color:var(--muted)]">
              {tab === "investors"
                ? "Everyone on the other side of a deal: investors, lenders, acquirers, sellers, LPs and fund managers."
                : "Funds raised and closed by managers investing in Africa, with their anchors and LPs where named."}
            </p>
          </div>
          {tab === "investors" && (
            <div className="flex flex-wrap gap-2">
              <Link href="/investors/fit" className="btn btn-ghost h-9 px-3 text-sm">Find investor fit</Link>
              <Link href="/investors/programmes" className="btn btn-ghost h-9 px-3 text-sm">Grants and programmes</Link>
            </div>
          )}
        </div>
      </header>

      <div role="tablist" aria-label="Investors" className="-mx-1 mb-6 flex gap-6 overflow-x-auto border-b hairline px-1">
        {TABS.map(([id, label]) => (
          <button key={id} type="button" role="tab" aria-selected={tab === id} onClick={() => pick(id)}
                  className={`-mb-px shrink-0 border-b-2 pb-2.5 text-[0.9375rem] transition-colors ${
                    tab === id ? "border-[color:var(--text)] text-[color:var(--text)]" : "border-transparent text-[color:var(--muted)] hover:text-[color:var(--text)]"}`}>
            {label}
            {id === "investors" && rows !== null && <span className="ml-1.5 text-[0.8125rem] text-[color:var(--dim)]">{investorTotal.toLocaleString()}</span>}
            {id === "funds" && funds !== null && <span className="ml-1.5 text-[0.8125rem] text-[color:var(--dim)]">{fundTotal.toLocaleString()}</span>}
          </button>
        ))}
      </div>

      {tab === "investors" && (<>
      <div className="flex flex-wrap gap-3">
        <input value={query} onChange={(e) => { setQuery(e.target.value); setInvestorOffset(0); }}
          placeholder="Search investor name or alias" className="field w-auto" aria-label="Search investor name or alias" />
        <select value={role} onChange={(e) => { setRole(e.target.value); setInvestorOffset(0); }} className="field w-auto" aria-label="Role">
          {ROLES.map((r) => (
            <option key={r} value={r}>
              {r ? `Role: ${r.toUpperCase().length <= 2 ? r.toUpperCase() : words(r)}` : "All roles"}
            </option>
          ))}
        </select>
        <select value={kind} onChange={(e) => { setKind(e.target.value); setInvestorOffset(0); }} className="field w-auto" aria-label="Investor type">
          {KINDS.map((k) => (
            <option key={k} value={k}>
              {k ? words(k) : "All investor types"}
            </option>
          ))}
        </select>
        <select value={sector} onChange={(e) => { setSector(e.target.value); setInvestorOffset(0); }} className="field w-auto" aria-label="Sector">
          <option value="">All sectors</option>
          {SECTORS.map((x) => <option key={x} value={x}>{words(x)}</option>)}
        </select>
        <input value={country} onChange={(e) => { setCountry(e.target.value); setInvestorOffset(0); }} placeholder="Country (e.g. Kenya)"
          className="field w-auto" aria-label="Country" />
        <select value={dealType} onChange={(e) => { setDealType(e.target.value); setInvestorOffset(0); }} className="field w-auto" aria-label="Deal type">
          {DEAL_TYPES.map((x) => <option key={x} value={x}>{x ? words(x) : "All deal types"}</option>)}
        </select>
        <select value={stage} onChange={(e) => { setStage(e.target.value); setInvestorOffset(0); }} className="field w-auto" aria-label="Round stage">
          {STAGES.map((x) => <option key={x} value={x}>{x ? words(x) : "Any stage"}</option>)}
        </select>
        <select value={minUsd} onChange={(e) => { setMinUsd(e.target.value); setInvestorOffset(0); }} className="field w-auto" aria-label="Round size">
          {MIN_SIZES.map(([v, label]) => <option key={v} value={v}>{label}</option>)}
        </select>
        <select value={maxUsd} onChange={(e) => { setMaxUsd(e.target.value); setInvestorOffset(0); }} className="field w-auto" aria-label="Maximum round size">
          {[["", "No maximum"], ["5000000", "Up to $5m"], ["20000000", "Up to $20m"], ["100000000", "Up to $100m"]].map(([v, label]) =>
            <option key={v} value={v}>{label}</option>)}
        </select>
        <input type="date" value={since} onChange={(e) => { setSince(e.target.value); setInvestorOffset(0); }} className="field w-auto"
          aria-label="Deals since" title="Only deals announced on or after this date" />
        <input type="date" value={until} onChange={(e) => { setUntil(e.target.value); setInvestorOffset(0); }} className="field w-auto"
          aria-label="Deals until" title="Only deals announced on or before this date" />
        <label className="flex items-center gap-2 text-[0.875rem] text-[color:var(--muted)]">
          <input type="checkbox" checked={leadOnly} onChange={(e) => { setLeadOnly(e.target.checked); setInvestorOffset(0); }} />
          Led a round
        </label>
      </div>
      <div className="mt-4 flex flex-wrap items-end gap-3">
        <form onSubmit={saveScreen} className="flex flex-wrap items-end gap-2">
          <label className="text-[0.75rem] text-[color:var(--muted)]">
            Screen name
            <input value={screenName} onChange={(e) => setScreenName(e.target.value)} maxLength={60}
              placeholder="Screen name" className="field mt-1 block w-52" aria-label="Saved screen name" />
          </label>
          <button type="submit" className="btn btn-ghost h-10 px-3 text-sm">Save in browser</button>
          <button type="button" disabled={screenStorage !== "account"} onClick={saveAccountScreen}
            className="btn btn-primary h-10 px-3 text-sm disabled:cursor-not-allowed disabled:opacity-50">
            {screenStorage === "account" ? "Save to my account" : "Account sync"}
          </button>
        </form>
        {savedScreens.length > 0 && (
          <label className="text-[0.75rem] text-[color:var(--muted)]">
            Saved screens
            <select defaultValue="" onChange={(e) => {
              const screen = savedScreens.find((s) => s.id === e.target.value);
              if (screen) applyFilters({ ...EMPTY_FILTERS, ...screen.filters });
              e.target.value = "";
            }} className="field mt-1 block w-56" aria-label="Load a saved screen">
              <option value="">Load a saved screen…</option>
              {savedScreens.map((s) => <option key={s.id} value={s.id}>
                {s.source === "account" ? "My account" : "This browser"} · {s.name}
              </option>)}
            </select>
          </label>
        )}
        {screenStorage === "account" && (
          <p className="max-w-xs text-[0.75rem] text-[color:var(--muted)]">Account screens are private and sync across your devices. Browser screens stay on this device.</p>
        )}
        {screenStorage === "browser" && (
          <p className="max-w-xs text-[0.75rem] text-[color:var(--muted)]">Sign in to sync private screens across your devices.</p>
        )}
        {savedScreens.length > 0 && (
          <button type="button" className="text-[0.8125rem] text-[color:var(--muted)] underline"
            onClick={() => {
              const name = window.prompt("Name of the saved screen to remove");
              if (name) void removeScreen(name.trim());
            }}>Remove saved screen</button>
        )}
        <button type="button" className="text-[0.8125rem] text-[color:var(--muted)] underline"
          onClick={() => applyFilters(EMPTY_FILTERS)}>Clear filters</button>
      </div>
      {screenError && <ErrorNote message={screenError} />}
      {dealsInScope !== null && (
        <p className="mt-3 text-[0.8125rem] text-[color:var(--muted)]">
          Ranked on {dealsInScope.toLocaleString()} matching deal{dealsInScope === 1 ? "" : "s"}; source URLs are available for{" "}
          {dealsWithSources.toLocaleString()}. Leads and round stages come from the article where it names them.
        </p>
      )}
      {selected.length > 0 && (
        <div className="mt-4 flex flex-wrap items-center gap-3">
          <Link href={`/investors/compare?${selected.map((name) => `name=${encodeURIComponent(name)}`).join("&")}`}
            className="btn btn-primary h-9 px-4 text-sm">Compare selected ({selected.length})</Link>
          <button type="button" className="text-[0.8125rem] text-[color:var(--muted)] underline" onClick={() => setSelected([])}>
            Clear selection
          </button>
        </div>
      )}
      {error && <ErrorNote message={error} />}
      <div className="mt-6">
        {rows === null ? (
          <Loading />
        ) : (
          <>
          <Table head={["Compare", "Name", "Type", "Deals", "Led", "Roles", "Typical round", "Value of deals involved", "Countries", "Last seen"]}>
            {rows.map((r) => (
              <tr key={r.name}>
                <Td>
                  <input type="checkbox" checked={selected.includes(r.name)} aria-label={`Add ${r.name} to comparison`}
                    onChange={(e) => {
                      if (e.target.checked && selected.length >= 4) {
                        setError("Compare up to four investors at a time.");
                        return;
                      }
                      setError(null);
                      setSelected((current) => e.target.checked
                        ? [...current, r.name]
                        : current.filter((name) => name !== r.name));
                    }} />
                </Td>
                <Td>
                  <Link href={`/investors/${encodeURIComponent(r.name)}`} className="hover:underline">
                    {r.name}
                  </Link>
                  {r.hq && <span className="block text-[0.75rem] text-[color:var(--dim)]">{r.hq}</span>}
                </Td>
                <Td>
                  {words(r.type) || "n/a"}
                  {r.type_inferred && (
                    <span className="block text-[0.75rem] text-[color:var(--dim)]" title="Not in the curated investor registry; inferred from the name">inferred</span>
                  )}
                </Td>
                <Td>{r.deal_count}</Td>
                <Td>{r.lead_count ? r.lead_count : ""}</Td>
                <Td className="text-[color:var(--muted)]">{Object.entries(r.roles).map(([k, v]) => `${k} ${v}`).join(", ")}</Td>
                <Td className="whitespace-nowrap">
                  <span title="Median disclosed size of the rounds this party joined, not its own cheque">{usd(r.typical_round_usd)}</span>
                </Td>
                <Td className="whitespace-nowrap">
                  <span title="Total disclosed size of the deals this party took part in, not its own contribution">{usd(r.disclosed_usd)}</span>
                </Td>
                <Td className="text-[color:var(--muted)]">{Object.keys(r.countries).slice(0, 5).join(", ")}</Td>
                <Td className="kbd whitespace-nowrap text-[0.75rem] text-[color:var(--muted)]">{r.last_seen ?? ""}</Td>
              </tr>
            ))}
          </Table>
          <Pagination total={investorTotal} offset={investorOffset} limit={investorLimit} onPageChange={setInvestorOffset} onPageSizeChange={(n) => { setInvestorLimit(n); setInvestorOffset(0); }} />
          </>
        )}
      </div>
      </>)}

      {tab === "funds" && (<>
      {fundsError && <ErrorNote message={fundsError} />}
      <div>
        {funds === null ? (
          <Loading />
        ) : (
          funds.length ? (
            <>
            <Table head={["Date", "Fund or manager", "Stage", "Size", "LPs / anchors"]}>
              {funds.map((f) => (
                <tr key={f.id}>
                  <Td className="kbd whitespace-nowrap text-[0.75rem] text-[color:var(--muted)]">{f.announced ?? ""}</Td>
                  <Td>
                    <Link href={`/deals/${f.id}`} className="hover:underline">
                      {f.fund_or_manager}
                    </Link>
                    <span className="block text-[0.75rem] text-[color:var(--dim)]">{f.headline}</span>
                  </Td>
                  <Td>{words(f.stage)}</Td>
                  <Td className="whitespace-nowrap">{usd(f.amount_usd)}</Td>
                  <Td className="text-[color:var(--muted)]">{f.lps.join(", ") || "Not disclosed"}</Td>
                </tr>
              ))}
            </Table>
            <Pagination total={fundTotal} offset={fundOffset} limit={fundLimit} onPageChange={setFundOffset} onPageSizeChange={(n) => { setFundLimit(n); setFundOffset(0); }} />
            </>
          ) : <p className="text-sm text-[color:var(--muted)]">No fund raises or closes recorded.</p>
        )}
      </div>
      </>)}
    </Container>
  );
}
