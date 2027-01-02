#!/usr/bin/env python3
"""
Deal Intelligence Agent — CLI
Commands:
  analyse   — run deal intelligence analysis
  feedback  — view/submit analyst feedback
  audit     — audit log operations
  monitor   — real-time monitoring watchlist
  memory    — company risk profiles
  replay    — deterministic historical replay
  outcomes  — market outcome tracking
  graph     — entity relationship graph
  registry  — signal type registry
  calibration — adaptive calibration report
"""
from __future__ import annotations
import argparse, asyncio, json, os, sys
from pathlib import Path
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, TimeElapsedColumn
from rich.panel import Panel
from rich.table import Table
from rich import box

console = Console()


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Autonomous Deal Intelligence Agent — US & African markets",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = p.add_subparsers(dest="command")

    # ── analyse ──────────────────────────────────────────────────────────────
    a = sub.add_parser("analyse", aliases=["analyze"], help="Run deal intelligence analysis")
    a.add_argument("--company",    required=True)
    a.add_argument("--ticker",     default=None)
    a.add_argument("--cik",        default=None)
    a.add_argument("--country",    default=None, help="ISO code of an African company's country (any of the 54)")
    a.add_argument("--lookback",   type=int, default=90)
    a.add_argument("--depth",      choices=["quick","standard","deep"], default="standard")
    a.add_argument("--signals",    nargs="*", default=[], choices=[
        "m_and_a_activity","credit_risk","distressed_asset","earnings_surprise",
        "leadership_change","regulatory_action","debt_restructuring","insider_activity"])
    a.add_argument("--output",     choices=["terminal","json","markdown"], default="terminal")
    a.add_argument("--out-file",   default=None)
    a.add_argument("--compliance", action="store_true")
    a.add_argument("--provider",   choices=["auto","anthropic","groq"], default=None,
                   help="LLM provider: auto (default: Claude then Groq, whichever keys are set), anthropic or groq")

    # ── feedback ─────────────────────────────────────────────────────────────
    f = sub.add_parser("feedback", help="Analyst feedback and signal precision stats")
    f.add_argument("--list",   action="store_true")
    f.add_argument("--stats",  action="store_true")
    f.add_argument("--submit", nargs="+", metavar="KEY=VALUE")

    # ── audit ─────────────────────────────────────────────────────────────────
    au = sub.add_parser("audit", help="Audit log operations")
    au.add_argument("--verify", action="store_true")
    au.add_argument("--tail",   type=int, default=20)

    # ── monitor ───────────────────────────────────────────────────────────────
    mo = sub.add_parser("monitor", help="Real-time monitoring watchlist")
    mo.add_argument("--add",      nargs="+", metavar="COMPANY")
    mo.add_argument("--remove",   default=None)
    mo.add_argument("--list",     action="store_true")
    mo.add_argument("--run-once", action="store_true")
    mo.add_argument("--run",      action="store_true", help="Start continuous monitoring loop")
    mo.add_argument("--interval", type=int, default=3600)
    mo.add_argument("--ticker",   default=None)
    mo.add_argument("--alerts",   action="store_true")
    mo.add_argument("--webhook",  default=None)

    # ── memory ────────────────────────────────────────────────────────────────
    me = sub.add_parser("memory", help="Company longitudinal risk profiles")
    me.add_argument("--company", default=None)
    me.add_argument("--list",    action="store_true")
    me.add_argument("--watchlist-alerts", action="store_true")

    # ── replay ────────────────────────────────────────────────────────────────
    re_p = sub.add_parser("replay", help="Deterministic historical replay")
    re_p.add_argument("--company", required=True)
    re_p.add_argument("--date",    required=True, help="As-of date YYYY-MM-DD")
    re_p.add_argument("--run-id",  default=None)

    # ── outcomes ──────────────────────────────────────────────────────────────
    oc = sub.add_parser("outcomes", help="Market outcome tracking")
    oc.add_argument("--stats",   action="store_true")
    oc.add_argument("--signal",  default=None, help="Filter by signal type")
    oc.add_argument("--record",  nargs="+", metavar="KEY=VALUE")
    oc.add_argument("--auto-label", action="store_true",
                    help="Label past predictions automatically: price reaction vs a benchmark, SEC filings as ground truth")

    # ── graph ─────────────────────────────────────────────────────────────────
    gr = sub.add_parser("graph", help="Entity relationship graph")
    gr.add_argument("--summary",   action="store_true")
    gr.add_argument("--contagion", default=None, metavar="COMPANY")
    gr.add_argument("--connected", default=None, metavar="COMPANY")
    gr.add_argument("--add-lender", nargs=2, metavar=("LENDER","BORROWER"))

    # ── registry ──────────────────────────────────────────────────────────────
    rg = sub.add_parser("registry", help="Signal type registry")
    rg.add_argument("--list", action="store_true")
    rg.add_argument("--show", default=None, metavar="SIGNAL_TYPE")

    # ── calibration ───────────────────────────────────────────────────────────
    ca = sub.add_parser("calibration", help="Adaptive calibration report")
    ca.add_argument("--report", action="store_true")

    # ── backtest ──────────────────────────────────────────────────────────
    bt = sub.add_parser("backtest", help="Historical signal backtesting")
    bt.add_argument("--run",      action="store_true", help="Run backtest against warehouse data")
    bt.add_argument("--synthetic",action="store_true", help="Run synthetic backtest (demo)")
    bt.add_argument("--report",   action="store_true", help="Show latest backtest results")
    bt.add_argument("--tables",   action="store_true",
                    help="Rebuild the measured outcome tables from the saved historical backtest")
    bt.add_argument("--evaluation", action="store_true",
                    help="Rewrite docs/evaluation_report.json and docs/backtest_predictions.csv from the saved historical backtest")
    bt.add_argument("--signal",   default=None, help="Filter report by signal type")
    bt.add_argument("--historical", action="store_true",
                    help="Walk-forward replay over past dates with real filings, news and prices (writes docs/BACKTEST.md)")
    bt.add_argument("--universe", action="store_true", help="Rebuild docs/backtest_universe.csv (about 2,000 companies)")
    bt.add_argument("--universe-uk", action="store_true",
                    help="Add the FTSE 100 and FTSE 250 to docs/backtest_universe.csv, leaving every other row as it is")
    bt.add_argument("--workers", type=int, default=8, help="Companies run in parallel in --historical")
    bt.add_argument("--tickers", default=None,
                    help="Only these tickers (comma-separated, or @file): one shard of a run spread over machines")
    bt.add_argument("--no-aggregate", action="store_true",
                    help="Write per-company results only (a shard); aggregate later where all shards are merged")
    bt.add_argument("--deadline-minutes", type=float, default=None,
                    help="Stop starting new companies after this long; exit code 75 if the run is incomplete")
    bt.add_argument("--plan-shards", type=int, default=None, metavar="N",
                    help="Print, as JSON, the companies still to run split into N shards (one per machine)")
    bt.add_argument("--period", choices=["fixed", "rolling", "continue"], default="fixed",
                    help="rolling: the latest 18 monthly as-of dates whose 90-day horizon has closed; "
                         "continue: the published period while it is unfinished, else rolling")
    bt.add_argument("--publish", action="store_true",
                    help="Aggregate the finished companies and publish them if they improve on the published results")
    bt.add_argument("--start", default="2024-01-15", help="First as-of date for --historical")
    bt.add_argument("--end",   default="2025-06-15", help="Last as-of date for --historical")

    # ── portfolio ─────────────────────────────────────────────────────────
    po = sub.add_parser("portfolio", help="Portfolio-level risk aggregation")
    po.add_argument("--name",       required=False, default="default")
    po.add_argument("--add",        default=None, metavar="COMPANY")
    po.add_argument("--remove",     default=None, metavar="COMPANY")
    po.add_argument("--ticker",     default=None)
    po.add_argument("--weight",     type=float, default=1.0)
    po.add_argument("--sector",     default=None)
    po.add_argument("--market",     default="US")
    po.add_argument("--risk",       action="store_true", help="Show portfolio risk aggregation")
    po.add_argument("--list",       action="store_true", help="List all portfolios")

    # ── entities ──────────────────────────────────────────────────────────
    en = sub.add_parser("entities", help="Entity resolution registry")
    en.add_argument("--register",   default=None, metavar="COMPANY")
    en.add_argument("--resolve",    default=None, metavar="QUERY")
    en.add_argument("--merge",      nargs=2, metavar=("PRIMARY","DUPLICATE"))
    en.add_argument("--stats",      action="store_true")
    en.add_argument("--ticker",     default=None)
    en.add_argument("--cik",        default=None)
    en.add_argument("--lei",        default=None)
    en.add_argument("--aliases",    nargs="*", default=[])

    # ── explain ───────────────────────────────────────────────────────────
    ex = sub.add_parser("explain", help="SHAP-style alpha score breakdown")
    ex.add_argument("--company",    required=True)
    ex.add_argument("--signal",     default=None, help="Filter by signal type")

    # ── marketdata ────────────────────────────────────────────────────────
    md = sub.add_parser("marketdata", help="Live market data and auto outcome fetching")
    md.add_argument("--price",      default=None, metavar="TICKER")
    md.add_argument("--volatility", default=None, metavar="TICKER")
    md.add_argument("--auto-outcome", action="store_true")
    md.add_argument("--snapshot", action="store_true",
                    help="Record today's NGX and NSE Kenya closes (run daily to build their price history)")
    md.add_argument("--company",    default=None)
    md.add_argument("--ticker",     default=None)
    md.add_argument("--signal",     default=None)
    md.add_argument("--severity",   default="medium")
    md.add_argument("--date",       default=None)

    # ── market data: deals, events, countries, research, company profiles ────
    dl = sub.add_parser("deals", help="Deals database: ingest, backfill, search, upload")
    dl.add_argument("--ingest", action="store_true", help="Read every feed now and store new deals and events")
    dl.add_argument("--window", default="when:2d", help="Google News window for --ingest (e.g. when:7d)")
    dl.add_argument("--backfill", type=int, default=0, metavar="MONTHS", help="Backfill this many past months")
    dl.add_argument("--upload", action="store_true", help="Upload local deals and events to the hosted database")
    dl.add_argument("--reextract", action="store_true",
                    help="Rebuild deals and events from the kept headlines with the current extractor")
    dl.add_argument("--search", default=None, metavar="TEXT")
    dl.add_argument("--country", default=None)
    dl.add_argument("--type", default=None)
    dl.add_argument("--limit", type=int, default=25)

    co = sub.add_parser("countries", help="Country risk, currency risk and coverage for the 54 countries")
    co.add_argument("--refresh", action="store_true", help="Re-download World Bank indicators (slow)")
    co.add_argument("--country", default=None)

    rs = sub.add_parser("research", help="Source-grounded AI answer from deals, events, risk and news")
    rs.add_argument("question")
    rs.add_argument("--no-news", action="store_true")

    pf = sub.add_parser("profile", help="Company profile and verified financial statements")
    pf.add_argument("--company", required=True)
    pf.add_argument("--ticker", default=None)
    pf.add_argument("--country", default=None)
    pf.add_argument("--cik", type=int, default=None)

    # Root-level bare flags for convenience (backwards compat)
    p.add_argument("--company",    default=None)
    p.add_argument("--ticker",     default=None)
    p.add_argument("--cik",        default=None)
    p.add_argument("--lookback",   type=int, default=90)
    p.add_argument("--depth",      choices=["quick","standard","deep"], default="standard")
    p.add_argument("--signals",    nargs="*", default=[])
    p.add_argument("--output",     choices=["terminal","json","markdown"], default="terminal")
    p.add_argument("--out-file",   default=None)
    p.add_argument("--compliance", action="store_true")
    return p


# ─── analyse ──────────────────────────────────────────────────────────────────

async def _run_analysis(args: argparse.Namespace) -> None:
    # Set provider before importing agents: signal_agent reads it at import time.
    provider = getattr(args, "provider", None) or os.getenv("DEAL_INTEL_PROVIDER", "auto")
    os.environ["DEAL_INTEL_PROVIDER"] = provider

    from src.schemas.models import AnalysisRequest, SignalType
    from src.agents.graph import run_analysis
    from src.utils.formatter import print_brief, brief_to_json, brief_to_markdown
    import src.agents.signal_agent as sa

    company = args.company
    if not company:
        console.print("[red]--company is required[/red]"); sys.exit(1)

    focus   = [SignalType(s) for s in (args.signals or [])]

    request = AnalysisRequest(
        company_name=company, ticker=args.ticker, cik=args.cik, country=getattr(args, "country", None),
        lookback_days=args.lookback, depth=args.depth, focus_signals=focus,
    )
    compliance = getattr(args, "compliance", False)

    console.print()
    console.print(Panel(
        f"[bold cyan]Deal Intelligence Agent[/bold cyan]\n\n"
        f"[white]Target:[/white] {company}"
        + (f" ([dim]{args.ticker}[/dim])" if args.ticker else "")
        + f"\n[white]Lookback:[/white] {args.lookback} days  [white]Depth:[/white] {args.depth}"
        + ("\n[yellow]Compliance Mode: ON[/yellow]" if compliance else "")
        + f"\n[dim]Provider: {provider.upper()} — {sa.MODEL}[/dim]",
        border_style="cyan", padding=(0,2)
    ))
    console.print()

    steps = [
        "Resolving company…",
        "Collecting EDGAR + African exchanges + news (concurrent)…",
        "Running deterministic signal engine…",
        "LLM explaining confirmed candidates…",
        "Computing alpha scores…",
        "Detecting compound signal interactions…",
        "Synthesising analyst brief…",
        "Storing to warehouse + updating memory…",
    ]

    import src.agents.collection_agent as ca
    import src.agents.signal_agent as sa

    _orig = {
        'collect':  ca.DataCollectionAgent.run,
        'det':      sa.DeterministicDetectionNode.run,
        'explain':  sa.LLMExplanationNode.run,
        'alpha':    sa.AlphaScoringNode.run,
        'synth':    sa.BriefSynthesisAgent.run,
    }

    with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"),
                  TimeElapsedColumn(), console=console, transient=True) as progress:
        task = progress.add_task(steps[0], total=None)

        async def _c(self, state):
            progress.update(task, description=steps[1]); return await _orig['collect'](self, state)
        def _d(self, state):
            progress.update(task, description=steps[2]); return _orig['det'](self, state)
        async def _e(self, state):
            progress.update(task, description=steps[3]); return await _orig['explain'](self, state)
        def _a(self, state):
            progress.update(task, description=steps[4]); return _orig['alpha'](self, state)
        async def _s(self, state):
            progress.update(task, description=steps[6]); return await _orig['synth'](self, state)

        ca.DataCollectionAgent.run    = _c
        sa.DeterministicDetectionNode.run = _d
        sa.LLMExplanationNode.run     = _e
        sa.AlphaScoringNode.run       = _a
        sa.BriefSynthesisAgent.run    = _s

        try:
            brief = await run_analysis(request, compliance_mode=compliance)
        finally:
            ca.DataCollectionAgent.run        = _orig['collect']
            sa.DeterministicDetectionNode.run = _orig['det']
            sa.LLMExplanationNode.run         = _orig['explain']
            sa.AlphaScoringNode.run           = _orig['alpha']
            sa.BriefSynthesisAgent.run        = _orig['synth']

    if args.output == "terminal":
        print_brief(brief); return

    out = brief_to_json(brief) if args.output == "json" else brief_to_markdown(brief)
    if getattr(args, 'out_file', None):
        Path(args.out_file).write_text(out, encoding="utf-8")
        console.print(f"\n[green]✓[/green] Brief written to [bold]{args.out_file}[/bold]")
    else:
        # Plain stdout: Rich would parse "[...]" in the brief as markup.
        print(out)


# ─── feedback ─────────────────────────────────────────────────────────────────

def _run_feedback(args: argparse.Namespace) -> None:
    from src.engines.feedback import get_recent_feedback, get_signal_stats, submit_feedback
    from src.schemas.models import FeedbackType, SignalType, Severity

    if getattr(args, 'stats', False):
        stats = get_signal_stats()
        if not stats:
            console.print("[dim]No feedback data yet.[/dim]"); return
        t = Table(title="Signal Precision/Recall", box=box.SIMPLE_HEAD, header_style="bold cyan")
        for col in ["Signal Type","Total","Confirmed","False +ve","Precision","Recall"]:
            t.add_column(col)
        for sig, s in stats.items():
            t.add_row(sig, str(s["total"]), str(s["confirmed"]), str(s["false_positive"]),
                      f"{s['precision']:.0%}", f"{s['recall_proxy']:.0%}")
        console.print(t); return

    if getattr(args, 'submit', None):
        kv = dict(item.split("=",1) for item in args.submit if "=" in item)
        try:
            e = submit_feedback(
                company_name=kv.get("company","unknown"),
                signal_type=SignalType(kv.get("signal_type","credit_risk")),
                feedback_type=FeedbackType(kv.get("feedback_type","false_positive")),
                original_severity=Severity(kv.get("original_severity","medium")),
                analyst_note=kv.get("note",""),
            )
            console.print(f"[green]✓[/green] Feedback submitted: {e.feedback_id}")
        except Exception as e:
            console.print(f"[red]Error:[/red] {e}")
        return

    entries = get_recent_feedback(20)
    if not entries:
        console.print("[dim]No feedback entries yet.[/dim]"); return
    t = Table(title="Recent Feedback", box=box.SIMPLE_HEAD, header_style="bold cyan")
    for col in ["Date","Company","Signal","Type","Severity","Note"]:
        t.add_column(col)
    for e in entries:
        t.add_row(str(e.submitted_at)[:10], e.company_name, e.signal_type.value,
                  e.feedback_type.value, e.original_severity.value, e.analyst_note[:40])
    console.print(t)


# ─── audit ────────────────────────────────────────────────────────────────────

def _run_audit(args: argparse.Namespace) -> None:
    from src.engines.audit_log import verify_chain, read_log

    if getattr(args, 'verify', False):
        valid, msg = verify_chain()
        console.print(f"[green]✓[/green] {msg}" if valid else f"[red]✗ {msg}[/red]"); return

    entries = read_log(getattr(args, 'tail', 20))
    if not entries:
        console.print("[dim]No audit entries yet.[/dim]"); return
    t = Table(title="Audit Log", box=box.SIMPLE_HEAD, header_style="bold cyan")
    for col in ["Timestamp","Step","Company","Action","Hash"]:
        t.add_column(col)
    for e in entries:
        t.add_row(str(e.timestamp)[:19], e.pipeline_step, e.company_name,
                  e.action, e.data_hash[:12]+"…")
    console.print(t)


# ─── monitor ──────────────────────────────────────────────────────────────────

async def _run_monitor(args: argparse.Namespace) -> None:
    from src.engines.monitoring import (
        add_to_watchlist, remove_from_watchlist, get_watchlist,
        get_recent_alerts, MonitoringEngine
    )

    if getattr(args, 'add', None):
        ticker = getattr(args, 'ticker', None)
        if ticker and len(args.add) > 1:
            console.print("[red]--ticker applies to one company; add companies with tickers one at a time[/red]")
            sys.exit(1)
        for company in args.add:
            add_to_watchlist(company, ticker=ticker, webhook_url=getattr(args, 'webhook', None))
            console.print(f"[green]✓[/green] Added {company} to watchlist")
        return

    if getattr(args, 'remove', None):
        ok = remove_from_watchlist(args.remove)
        console.print(f"[green]✓[/green] Removed {args.remove}" if ok else f"[yellow]Not found: {args.remove}[/yellow]")
        return

    if getattr(args, 'alerts', False):
        alerts = get_recent_alerts(20)
        if not alerts:
            console.print("[dim]No alerts yet.[/dim]"); return
        t = Table(title="Recent Alerts", box=box.SIMPLE_HEAD, header_style="bold cyan")
        for col in ["Triggered","Company","Severity","Alpha","Signals","Headline"]:
            t.add_column(col)
        for a in alerts:
            t.add_row(str(a.get("triggered_at",""))[:16], a.get("company",""),
                      a.get("severity","").upper(), str(a.get("alpha_score") or "—"),
                      str(a.get("signal_count",0)), str(a.get("headline",""))[:60])
        console.print(t); return

    if getattr(args, 'run_once', False):
        console.print("[cyan]Running one monitoring cycle…[/cyan]")
        engine = MonitoringEngine()
        alerts = await engine.run_once()
        if alerts:
            console.print(f"[yellow]{len(alerts)} alert(s) triggered:[/yellow]")
            for a in alerts:
                console.print(f"  [bold]{a['company']}[/bold] — {a['severity'].upper()} — {a['headline'][:80]}")
        else:
            console.print("[green]No alerts triggered.[/green]")
        return

    if getattr(args, 'run', False):
        engine = MonitoringEngine(interval_seconds=args.interval)
        console.print(f"[cyan]Starting continuous monitoring (interval: {args.interval}s)…[/cyan]")
        console.print("[dim]Press Ctrl+C to stop.[/dim]")
        await engine.run_continuous()
        return

    # Default: list watchlist
    watchlist = get_watchlist()
    if not watchlist:
        console.print("[dim]Watchlist is empty. Use --add COMPANY to add.[/dim]"); return
    t = Table(title="Monitoring Watchlist", box=box.SIMPLE_HEAD, header_style="bold cyan")
    for col in ["Company","Ticker","Lookback","Alert Severity","Last Checked","Checks"]:
        t.add_column(col)
    for w in watchlist:
        t.add_row(w["company_name"], w.get("ticker") or "—",
                  str(w.get("lookback_days",30))+"d",
                  w.get("alert_severity","medium").upper(),
                  str(w.get("last_checked") or "never")[:16],
                  str(w.get("check_count",0)))
    console.print(t)


# ─── memory ───────────────────────────────────────────────────────────────────

def _run_memory(args: argparse.Namespace) -> None:
    from src.engines.company_memory import get_profile, list_profiles, get_watchlist_alerts

    if getattr(args, 'watchlist_alerts', False):
        profiles = get_watchlist_alerts(threshold=60.0)
        if not profiles:
            console.print("[green]No companies above alert threshold (60).[/green]"); return
        console.print(f"[yellow]{len(profiles)} company/companies above risk threshold:[/yellow]")
        for p in profiles:
            console.print(f"  [bold]{p.company_name}[/bold] — Risk: {p.rolling_risk_score:.1f} — Trend: {p.risk_trend}")
        return

    if getattr(args, 'company', None):
        profile = get_profile(args.company)
        if not profile:
            console.print(f"[dim]No profile found for {args.company}[/dim]"); return
        t = Table(title=f"Risk Profile: {profile.company_name}", box=box.SIMPLE_HEAD)
        t.add_column("Metric"); t.add_column("Value", style="bold white")
        t.add_row("Rolling Risk Score",    f"{profile.rolling_risk_score:.1f}/100")
        t.add_row("Governance Score",      f"{profile.governance_score:.1f}/100")
        t.add_row("Credit Risk Score",     f"{profile.credit_risk_score:.1f}/100")
        t.add_row("Regulatory Risk",       f"{profile.regulatory_risk_score:.1f}/100")
        t.add_row("Risk Trend",            profile.risk_trend)
        t.add_row("30d Delta",             f"{profile.risk_delta_30d:+.1f}")
        t.add_row("Event Velocity",        f"{profile.event_velocity:.1f} signals/30d")
        t.add_row("Total Signals",         str(profile.total_signals_detected))
        t.add_row("Analyses Run",          str(profile.total_analyses_run))
        t.add_row("Leadership Changes",    str(profile.leadership_change_count))
        t.add_row("Debt Restructures",     str(profile.debt_restructure_count))
        t.add_row("Regulatory Actions",    str(profile.regulatory_action_count))
        t.add_row("Analyst Attention",     f"{profile.analyst_attention_score:.1f}/100")
        t.add_row("Repeated Patterns",     ", ".join(profile.repeated_patterns) or "none")
        t.add_row("Last Updated",          str(profile.last_updated)[:19])
        console.print(t); return

    # List all profiles
    profiles = list_profiles(50)
    if not profiles:
        console.print("[dim]No company profiles yet. Run analyses to build memory.[/dim]"); return
    t = Table(title="Company Risk Profiles", box=box.SIMPLE_HEAD, header_style="bold cyan")
    for col in ["Company","Risk","Governance","Credit","Trend","Signals","Attention"]:
        t.add_column(col)
    for p in profiles:
        color = "red" if p.rolling_risk_score >= 70 else "yellow" if p.rolling_risk_score >= 40 else "green"
        t.add_row(p.company_name,
                  f"[{color}]{p.rolling_risk_score:.1f}[/{color}]",
                  f"{p.governance_score:.1f}", f"{p.credit_risk_score:.1f}",
                  p.risk_trend, str(p.total_signals_detected),
                  f"{p.analyst_attention_score:.1f}")
    console.print(t)


# ─── replay ───────────────────────────────────────────────────────────────────

async def _run_replay(args: argparse.Namespace) -> None:
    from src.engines.replay import ReplayEngine
    console.print(f"[cyan]Replaying {args.company} as-of {args.date}…[/cyan]")
    engine = ReplayEngine()
    result = await engine.replay(args.company, args.date, getattr(args,'run_id',None))
    console.print_json(json.dumps(result, indent=2, default=str))


# ─── outcomes ─────────────────────────────────────────────────────────────────

def _run_outcomes(args: argparse.Namespace) -> None:
    from src.engines.market_impact import get_accuracy_metrics, get_signal_accuracy, record_outcome
    from src.schemas.models import SignalType, Severity

    if getattr(args, 'auto_label', False):
        from src.engines.outcome_labeller import label_warehouse
        console.print("[cyan]Labelling past predictions (market data + SEC filings)…[/cyan]")
        r = label_warehouse()
        console.print(f"[green]✓[/green] {r['labelled']} labelled, {r['not_yet_labellable']} not labellable yet "
                      f"(too recent or no data), {r['ground_truth_events']} ground-truth events on file. "
                      "Run [bold]python main.py backtest --run[/bold] to score them.")
        return

    if getattr(args, 'stats', False):
        metrics = get_accuracy_metrics()
        console.print_json(json.dumps(metrics, indent=2))
        return

    if getattr(args, 'signal', None):
        try:
            metrics = get_signal_accuracy(SignalType(args.signal))
            console.print_json(json.dumps(metrics, indent=2))
        except ValueError:
            console.print(f"[red]Unknown signal type: {args.signal}[/red]")
        return

    if getattr(args, 'record', None):
        kv = dict(item.split("=",1) for item in args.record if "=" in item)
        try:
            outcome = record_outcome(
                company_name=kv.get("company","unknown"),
                signal_type=SignalType(kv.get("signal_type","credit_risk")),
                severity_at_detection=Severity(kv.get("severity","medium")),
                detection_date=kv.get("detection_date",""),
                price_change_10d_pct=float(kv["price_10d"]) if "price_10d" in kv else None,
                event_confirmed=kv.get("confirmed","").lower() == "true" if "confirmed" in kv else None,
                expected_direction=kv.get("expected_direction"),
            )
            console.print(f"[green]✓[/green] Outcome recorded: {outcome.outcome_id}")
        except Exception as e:
            console.print(f"[red]Error:[/red] {e}")


# ─── graph ────────────────────────────────────────────────────────────────────

def _run_graph(args: argparse.Namespace) -> None:
    from src.engines.graph_intelligence import EntityGraphEngine

    engine = EntityGraphEngine()

    if getattr(args, 'summary', False):
        console.print_json(json.dumps(engine.graph_summary(), indent=2)); return

    if getattr(args, 'contagion', None):
        result = engine.detect_contagion_risk(args.contagion)
        console.print_json(json.dumps(result, indent=2)); return

    if getattr(args, 'connected', None):
        companies = engine.get_connected_companies(args.connected, depth=2)
        console.print(f"Companies connected to {args.connected}: {companies}"); return

    if getattr(args, 'add_lender', None):
        lender, borrower = args.add_lender
        engine.add_lender_relationship(lender, borrower)
        engine.save()
        console.print(f"[green]✓[/green] Lender relationship added: {lender} → {borrower}")
        return

    console.print_json(json.dumps(engine.graph_summary(), indent=2))


# ─── registry ─────────────────────────────────────────────────────────────────

def _run_registry(args: argparse.Namespace) -> None:
    from src.engines.signal_registry import list_all_signals, get_signal_spec
    from src.schemas.models import SignalType

    if getattr(args, 'show', None):
        try:
            spec = get_signal_spec(SignalType(args.show))
            if not spec:
                console.print(f"[red]Not found: {args.show}[/red]"); return
            t = Table(title=f"Signal Spec: {spec.display_name}", box=box.SIMPLE_HEAD)
            t.add_column("Field"); t.add_column("Value")
            t.add_row("Description",    spec.description)
            t.add_row("Version",        spec.version)
            t.add_row("High patterns",  str(len(spec.trigger_patterns_high)))
            t.add_row("Medium patterns",str(len(spec.trigger_patterns_medium)))
            t.add_row("Low patterns",   str(len(spec.trigger_patterns_low)))
            t.add_row("Semantic types", ", ".join(spec.semantic_evidence_types) or "none")
            t.add_row("Escalates with", ", ".join(s.value for s in spec.escalates_with) or "none")
            t.add_row("Contradicts",    ", ".join(s.value for s in spec.contradicts) or "none")
            t.add_row("Base precision", f"{spec.historical_precision:.0%}")
            console.print(t)
        except ValueError:
            console.print(f"[red]Unknown signal type: {args.show}[/red]")
        return

    signals = list_all_signals()
    t = Table(title="Signal Registry", box=box.SIMPLE_HEAD, header_style="bold cyan")
    for col in ["Signal Type","Display Name","Patterns","Escalates With","Precision"]:
        t.add_column(col)
    for s in signals:
        t.add_row(s["signal_type"], s["display_name"], str(s["total_patterns"]),
                  ", ".join(s["escalates_with"][:2]) or "—", f"{s['historical_precision']:.0%}")
    console.print(t)


# ─── calibration ──────────────────────────────────────────────────────────────

def _run_calibration(args: argparse.Namespace) -> None:
    from src.engines.adaptive_calibration import get_calibration_report
    report = get_calibration_report()
    t = Table(title="Adaptive Calibration Report", box=box.SIMPLE_HEAD, header_style="bold cyan")
    for col in ["Signal","Samples","Adaptive?","Precision Adj","FP Penalty","Net Adj","FP Rate"]:
        t.add_column(col)
    for sig, r in report.items():
        active_color = "green" if r["adaptive_active"] else "dim"
        t.add_row(
            sig, str(r["feedback_samples"]),
            f"[{active_color}]{'YES' if r['adaptive_active'] else 'NO'}[/{active_color}]",
            str(r["precision_adjustment"]), str(r["fp_penalty"]),
            str(r["net_adjustment"]),
            str(r["false_positive_rate"])
        )
    console.print(t)


# ─── backtest ─────────────────────────────────────────────────────────────────

def _backtest_period(args: argparse.Namespace):
    """(start, end, step_days) for --period: fixed uses --start/--end every 30 days; rolling and continue
    use monthly as-of dates (see historical_backtest.current_period)."""
    from datetime import date as _date
    from src.engines import historical_backtest as hb
    if args.period == "rolling":
        return (*hb.rolling_period(_date.today()), 0)
    if args.period == "continue":
        return hb.current_period(_date.today())
    return _date.fromisoformat(args.start), _date.fromisoformat(args.end), 30


def _run_backtest(args: argparse.Namespace) -> None:
    from src.engines.backtest import BacktestEngine, get_latest_backtest

    if getattr(args, "universe_uk", False):
        from src.engines import backtest_universe
        added, total = backtest_universe.add_uk()
        console.print(f"[green]✓[/green] {backtest_universe.UNIVERSE_PATH}: {added} UK companies added, {total} in all")
        return
    if getattr(args, "universe", False):
        from src.engines import backtest_universe
        rows = backtest_universe.build()
        console.print(f"[green]✓[/green] {backtest_universe.UNIVERSE_PATH}: {len(rows)} companies")
        return

    if getattr(args, "evaluation", False):
        from src.engines import evaluation_report as er
        report = er.write()
        f = report["funnel"]
        console.print(f"[green]✓[/green] {er.REPORT_PATH} and {er.CSV_PATH}: {f['predictions']} predictions, "
                      f"{f['confirmation_labelled']} labelled for confirmation, {f['confirmed']} confirmed")
        return

    if getattr(args, "tables", False):
        from src.engines import historical_backtest as hb
        result = json.loads(hb.RESULTS_PATH.read_text())
        result["alpha_validation"] = hb.alpha_validation(result["predictions"])
        hb.write_tables(result)
        console.print(f"[green]✓[/green] Measured outcome tables rebuilt from {hb.RESULTS_PATH}")
        return

    if getattr(args, "plan_shards", None):
        import json as _json
        from src.engines import backtest_universe
        from src.engines import historical_backtest as hb
        start, end, _ = _backtest_period(args)
        plan = hb.plan_shards(start, end, backtest_universe.load(), args.plan_shards)
        print(_json.dumps(plan))
        return

    if getattr(args, "publish", False):
        from src.engines import backtest_universe
        from src.engines import historical_backtest as hb
        start, end, step = _backtest_period(args)
        universe = backtest_universe.load()
        ok, why = hb.publish_decision(start, end, universe)
        if not ok:
            console.print(f"[yellow]Not published:[/yellow] {why}")
            return
        hb.aggregate(start, end, universe, hb._as_of_dates(start, end, step), hb.RUNS_DIR / f"{start}_{end}", step)
        console.print(f"[green]✓[/green] Published {start} to {end}: {why}")
        return

    if getattr(args, "historical", False):
        from src.engines import backtest_universe
        from src.engines import historical_backtest as hb
        universe = backtest_universe.load()
        if args.tickers:
            raw = Path(args.tickers[1:]).read_text() if args.tickers.startswith("@") else args.tickers
            wanted = {t.strip() for t in raw.replace("\n", ",").split(",") if t.strip()}
            universe = [e for e in universe if e[1] in wanted]
        start, end, step = _backtest_period(args)
        console.print(f"[cyan]Walk-forward backtest {start} → {end} over {len(universe)} companies, "
                      f"{args.workers} in parallel (responses and per-company results are cached; a rerun resumes)…[/cyan]")
        result = hb.run(start, end, universe=universe, step_days=step,
                        workers=args.workers, deadline_minutes=args.deadline_minutes,
                        aggregate_results=not args.no_aggregate,
                        progress=lambda m: console.print(f"[dim]{m}[/dim]"))
        if result is None and args.no_aggregate:
            console.print("[green]✓[/green] Shard written (per-company results only).")
            return
        if result is None:
            console.print("[yellow]Run incomplete: per-company results are saved; run the same command again to finish.[/yellow]")
            sys.exit(75)
        console.print(hb.render_report(result))
        console.print(f"[green]✓[/green] Report written to {hb.REPORT_PATH}")
        return

    if getattr(args, "synthetic", False):
        console.print("[cyan]Running synthetic backtest…[/cyan]")
        result = BacktestEngine().run_synthetic()
        _print_backtest_result(result)
        return

    if getattr(args, "run", False):
        console.print("[cyan]Running backtest against warehouse data…[/cyan]")
        result = BacktestEngine().run_from_warehouse()
        _print_backtest_result(result)
        return

    # Default: show latest report
    result = get_latest_backtest()
    if not result:
        console.print("[dim]No backtest results yet. Run: python main.py backtest --synthetic[/dim]")
        return
    _print_backtest_result(result)


def _pct(v) -> str:
    return "—" if v is None else f"{v:.1%}"


def _num(v, unit: str = "") -> str:
    # 0 is a real value (e.g. a 0-day time to event), so test for None explicitly.
    return "—" if v is None else f"{v}{unit}"


def _print_backtest_result(result: dict) -> None:
    if "error" in result:
        console.print(f"[red]Backtest error:[/red] {result['error']}"); return

    overall = result.get("overall", {})
    console.print(f"\n[bold cyan]Backtest Results[/bold cyan] — {result.get('run_at','')[:19]}")
    console.print(f"Mode: {result.get('mode','live')} | Signals evaluated: {result.get('total_signals_evaluated',0)} | Outcomes: {result.get('total_outcomes_available',0)}")
    if overall:
        console.print(f"Macro Precision: [bold]{_pct(overall.get('macro_precision'))}[/bold]  F1: [bold]{_pct(overall.get('macro_f1'))}[/bold]  Hit Rate: [bold]{_pct(overall.get('avg_hit_rate'))}[/bold]  Avg Return: [bold]{_num(overall.get('avg_excess_return_pct'), '%')}[/bold]")

    t = Table(box=box.SIMPLE_HEAD, header_style="bold cyan")
    for col in ["Signal Type","Flagged","TP","FP","Unlabelled","Precision","Recall","F1","Hit Rate","Avg Return","Median TTE"]:
        t.add_column(col)
    for sig, m in result.get("metrics_by_signal_type",{}).items():
        p = m.get("precision")
        color = "dim" if p is None else "green" if p >= 0.65 else "yellow" if p >= 0.45 else "red"
        t.add_row(
            sig, str(m.get("signals_flagged",0)), str(m.get("true_positives",0)), str(m.get("false_positives",0)),
            _num(m.get("unlabelled")),
            f"[{color}]{_pct(p)}[/{color}]",
            _pct(m.get('recall')),
            _pct(m.get('f1')),
            _pct(m.get('hit_rate')),
            _num(m.get('avg_excess_return_10d_pct'), '%'),
            _num(m.get('median_days_to_event'), 'd'),
        )
    console.print(t)
    if result.get("data_quality_note"):
        console.print(f"[dim]{result['data_quality_note']}[/dim]")


# ─── portfolio ─────────────────────────────────────────────────────────────────

def _run_portfolio(args: argparse.Namespace) -> None:
    from src.engines.portfolio import Portfolio, list_portfolios

    if getattr(args, "list", False):
        names = list_portfolios()
        if not names:
            console.print("[dim]No portfolios yet. Use --add COMPANY --name myportfolio[/dim]"); return
        for n in names:
            console.print(f"  • {n}")
        return

    name = getattr(args, "name", "default") or "default"
    portfolio = Portfolio(name)

    if getattr(args, "add", None):
        portfolio.add_holding(
            args.add, ticker=getattr(args,"ticker",None),
            weight=getattr(args,"weight",1.0),
            sector=getattr(args,"sector",None),
            market=getattr(args,"market","US"),
        )
        console.print(f"[green]✓[/green] Added {args.add} to portfolio '{name}'")
        return

    if getattr(args, "remove", None):
        ok = portfolio.remove_holding(args.remove)
        console.print(f"[green]✓[/green] Removed {args.remove}" if ok else f"[yellow]Not found: {args.remove}[/yellow]")
        return

    # Default: show risk aggregation
    result = portfolio.aggregate_risk()
    if "error" in result:
        console.print(f"[dim]{result['error']}[/dim]"); return

    level = result["portfolio_risk_level"]
    risk_color = ("red" if level in ("critical", "high") else "yellow" if level == "medium"
                  else "dim" if level == "unknown" else "green")
    console.print(f"\n[bold]Portfolio:[/bold] {name}  |  Holdings: {result['total_holdings']}  |  Risk: [{risk_color}]{level.upper()}[/{risk_color}] ({result['weighted_portfolio_risk']:.1f}/100, profiles cover {result.get('profile_coverage_weight', 0):.0%} of weight)")

    t = Table(title="Top Risk Positions", box=box.SIMPLE_HEAD, header_style="bold cyan")
    for col in ["Company","Weight","Risk","Trend","Top Signals"]:
        t.add_column(col)
    for pos in result.get("top_risk_positions",[])[:8]:
        color = "red" if (pos.get("risk_score") or 0) >= 60 else "yellow" if (pos.get("risk_score") or 0) >= 30 else "green"
        t.add_row(
            pos["company"], f"{pos['weight']:.1%}",
            f"[{color}]{pos.get('risk_score') or '—'}[/{color}]",
            pos.get("risk_trend","—"),
            ", ".join(pos.get("top_signals",[])[:2]) or "—",
        )
    console.print(t)

    if result.get("contagion_pairs"):
        console.print(f"\n[yellow]⚠ {len(result['contagion_pairs'])} contagion pair(s) detected[/yellow]")
        for p in result["contagion_pairs"][:3]:
            console.print(f"  {p['company_a']} ↔ {p['company_b']}: shared signals {p['shared_signal_types']}")


# ─── entities ─────────────────────────────────────────────────────────────────

def _run_entities(args: argparse.Namespace) -> None:
    from src.engines.entity_resolver import EntityResolver

    resolver = EntityResolver()

    if getattr(args, "stats", False):
        console.print_json(json.dumps(resolver.stats(), indent=2)); return

    if getattr(args, "register", None):
        eid = resolver.register(
            args.register,
            aliases=getattr(args,"aliases",[]),
            ticker=getattr(args,"ticker",None),
            cik=getattr(args,"cik",None),
            lei=getattr(args,"lei",None),
        )
        console.print(f"[green]✓[/green] Registered '{args.register}' → entity_id: {eid}")
        return

    if getattr(args, "resolve", None):
        entity = resolver.resolve(args.resolve)
        if entity:
            console.print_json(json.dumps(entity, indent=2))
        else:
            console.print(f"[dim]Not found: {args.resolve}[/dim]")
        return

    if getattr(args, "merge", None):
        primary, dup = args.merge
        ok = resolver.merge_duplicates(primary, dup)
        console.print(f"[green]✓[/green] Merged {dup} → {primary}" if ok else "[red]Merge failed — check names[/red]")
        return

    # List all
    all_entities = resolver.list_all()
    if not all_entities:
        console.print("[dim]No entities registered yet. Use --register COMPANY[/dim]"); return
    t = Table(title="Entity Registry", box=box.SIMPLE_HEAD, header_style="bold cyan")
    for col in ["Entity ID","Canonical Name","Ticker","CIK","LEI","Aliases"]:
        t.add_column(col)
    for e in all_entities[:30]:
        t.add_row(
            e.get("entity_id","")[:20], e.get("canonical_name",""),
            e.get("ticker") or "—", e.get("cik") or "—", e.get("lei") or "—",
            ", ".join(e.get("aliases",[])[:2]) or "—",
        )
    console.print(t)


# ─── explain ──────────────────────────────────────────────────────────────────

def _run_explain(args: argparse.Namespace) -> None:
    from src.engines.company_memory import get_profile

    company = args.company
    profile = get_profile(company)

    if not profile:
        console.print(f"[dim]No profile found for {company}. Run an analysis first.[/dim]"); return
    if not profile.alpha_score_history:
        console.print(f"[dim]No alpha score history for {company}.[/dim]"); return

    console.print(f"\n[bold cyan]Alpha Score Explanation: {company}[/bold cyan]")
    console.print(f"Latest alpha: [bold]{profile.alpha_score_history[-1].get('alpha','—')}[/bold]  Severity: {profile.alpha_score_history[-1].get('severity','—').upper()}")
    console.print("\n[dim]Full SHAP-style breakdown requires running a live analysis.[/dim]")
    console.print(f"Run: [bold]python main.py analyse --company \"{company}\" --output json[/bold]")
    console.print("The JSON output includes alpha_score with full component breakdown per signal.\n")


# ─── marketdata ───────────────────────────────────────────────────────────────

def _run_marketdata(args: argparse.Namespace) -> None:
    from src.engines.market_data import get_current_price, get_volatility, auto_record_outcome
    from src.schemas.models import SignalType, Severity

    if getattr(args, "snapshot", False):
        from src.tools.african_prices import take_snapshot
        counts = take_snapshot()
        console.print(f"[green]✓[/green] Snapshot saved: {counts['ngx']} NGX and {counts['nse']} NSE Kenya closes.")
        return

    if getattr(args, "price", None):
        price = get_current_price(args.price)
        if price:
            console.print(f"[bold]{args.price}[/bold] latest close: [green]{price}[/green]")
        else:
            console.print(f"[dim]Price unavailable for {args.price}[/dim]")
        return

    if getattr(args, "volatility", None):
        vol = get_volatility(args.volatility)
        if vol:
            console.print(f"[bold]{args.volatility}[/bold] 30d annualised volatility: [yellow]{vol}%[/yellow]")
        else:
            console.print(f"[dim]Volatility unavailable for {args.volatility}[/dim]")
        return

    if getattr(args, "auto_outcome", False):
        ticker  = getattr(args,"ticker",None)
        company = getattr(args,"company",None)
        sig     = getattr(args,"signal","credit_risk")
        sev     = getattr(args,"severity","medium")
        date    = getattr(args,"date",None)
        if not all([ticker, company, date]):
            console.print("[red]--auto-outcome requires --ticker, --company, and --date[/red]"); return
        try:
            outcome = auto_record_outcome(
                company_name=company, ticker=ticker,
                signal_type=SignalType(sig),
                severity_at_detection=Severity(sev),
                detection_date=date,
            )
            if outcome:
                console.print(f"[green]✓[/green] Outcome recorded: {outcome.outcome_id}")
                console.print(f"  5d: {outcome.price_change_5d_pct}%  10d: {outcome.price_change_10d_pct}%  30d: {outcome.price_change_30d_pct}%")
                if outcome.direction_correct is not None:
                    console.print(f"  Direction: {'[green]correct[/green]' if outcome.direction_correct else '[red]wrong[/red]'}")
            else:
                console.print("[dim]No price data available for this ticker/date.[/dim]")
        except Exception as e:
            console.print(f"[red]Error:[/red] {e}")
        return

    console.print("[dim]Use --price TICKER, --volatility TICKER, or --auto-outcome[/dim]")


# ─── Market data commands ─────────────────────────────────────────────────────

EVENTS_FILE = "events.json"


def _local_events() -> list:
    from src.utils.paths import DATA_DIR
    from src.utils.storage import load_json
    return load_json(DATA_DIR / EVENTS_FILE, list)


def _save_events(rows: list) -> None:
    from src.utils.paths import DATA_DIR
    from src.utils.storage import save_json
    by_id = {e["id"]: e for e in _local_events()}
    by_id.update({e["id"]: e for e in rows})
    save_json(DATA_DIR / EVENTS_FILE, sorted(by_id.values(), key=lambda e: e.get("day") or "", reverse=True))


def _keep_headlines(items: list) -> None:
    """Raw headlines (JSON lines), so an improved extractor can be re-applied without re-crawling."""
    from src.utils.paths import DATA_DIR
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with open(DATA_DIR / "headlines.jsonl", "a", encoding="utf-8") as f:
        for it in items:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")


def _run_deals(args) -> None:
    from datetime import date as _date, timedelta as _td
    from src.engines import deals as dm, market_feed as mf
    store = dm.load_deals()
    if args.ingest:
        items = asyncio.run(mf.collect(args.window))
        _keep_headlines(items)
        new, events = mf.to_deals(items), mf.to_events(items)
        store = dm.merge_all(new, into=store)
        dm.save_deals(store)
        _save_events(events)
        console.print(f"[green]✓[/green] {len(items)} headlines -> {len(new)} deal reports, {len(events)} events; "
                      f"{len(store)} deals stored")
    if args.reextract:
        from src.utils.paths import DATA_DIR
        path = DATA_DIR / "headlines.jsonl"
        items = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
        store = dm.merge_all(mf.to_deals(items))
        dm.save_deals(store)
        from src.utils.storage import save_json
        save_json(DATA_DIR / EVENTS_FILE, mf.to_events(items))
        console.print(f"[green]✓[/green] {len(items)} headlines re-extracted: {len(store)} deals")
    if args.backfill:
        today = _date.today()
        for m in range(args.backfill, 0, -1):
            end = today - _td(days=30 * (m - 1))
            start = end - _td(days=30)
            items = asyncio.run(mf.collect_historical(start, end))
            _keep_headlines(items)
            new = mf.to_deals(items)
            store = dm.merge_all(new, into=store)
            _save_events(mf.to_events(items))
            dm.save_deals(store)
            console.print(f"  {start} to {end}: {len(items)} headlines, {len(new)} deal reports ({len(store)} total)")
    if args.upload:
        import httpx as _httpx
        url, key, secret = (os.environ.get("SUPABASE_URL", "").rstrip("/"), os.environ.get("SUPABASE_PUBLISHABLE_KEY", ""),
                            os.environ.get("DEAL_INTEL_API_SECRET", ""))
        if not (url and key and secret):
            raise RuntimeError("set SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY and DEAL_INTEL_API_SECRET to upload")
        headers = {"apikey": key, "Authorization": f"Bearer {key}", "Content-Type": "application/json"}
        rows, events = list(store.values()), _local_events()
        for fn, batch_rows in (("upsert_deals", rows), ("upsert_events", events)):
            for i in range(0, len(batch_rows), 500):
                r = _httpx.post(f"{url}/rest/v1/rpc/{fn}", headers=headers, timeout=120,
                                json={"secret": secret, "p_rows": batch_rows[i:i + 500]})
                r.raise_for_status()
        console.print(f"[green]✓[/green] uploaded {len(rows)} deals and {len(events)} events")
    if args.search is not None or not (args.ingest or args.backfill or args.upload or args.reextract):
        rows = dm.search(store.values(), q=args.search or "", country=args.country, deal_type=args.type, limit=args.limit)
        t = Table(title=f"Deals ({len(store)} in database)")
        for col in ("Date", "Type", "Stage", "Target", "Buyer / lead", "USD", "Country"):
            t.add_column(col)
        for d in rows:
            t.add_row(d.get("announced") or "", d["deal_type"], d.get("stage") or "", d.get("target") or "",
                      d.get("buyer") or "", f"{d['amount_usd']:,.0f}" if d.get("amount_usd") else "",
                      d.get("country") or "")
        console.print(t)


def _run_countries(args) -> None:
    from src.data.africa_countries import get as get_country
    from src.engines import country_risk as cr, market_risk as mr
    if args.refresh:
        cr.refresh()
        console.print("[green]✓[/green] World Bank indicators refreshed")
    if args.country:
        c = get_country(args.country)
        if c is None:
            raise RuntimeError(f"unknown country {args.country}")
        console.print_json(data={"risk": cr.assess(c), "currency": mr.currency_risk(c.currency)})
        return
    t = Table(title="Country risk (54 countries)")
    for col in ("Country", "Region", "Score", "Tier", "Coverage", "Currency"):
        t.add_column(col)
    for r in cr.ranking():
        t.add_row(r["country"], r["region"], str(r["score"]), r["tier"] or "", f"{r['coverage']:.0%}", r["currency"])
    console.print(t)


def _run_research(args) -> None:
    from src.engines import deals as dm, research as rs
    r = rs.research(args.question, dm.load_deals().values(), _local_events(), live_news=not args.no_news)
    console.print(Panel(r["answer"], title=f"Answer ({r['mode']}{', ' + r['model'] if r.get('model') else ''})"))
    v = r["validation"]
    console.print(f"Grounded sentences: {v['grounded_share']:.0%}; citations removed: {v['invalid_citations_removed']}")
    for i in r["evidence"]:
        console.print(f"[dim][{i['n']}] {i['kind']}: {i['title']} {i.get('url') or ''}[/dim]")


def _run_profile(args) -> None:
    from src.engines import company_profile as cp, deals as dm
    console.print_json(data=cp.build(args.company, args.ticker, args.country, dm.load_deals().values(), args.cik))


# ─── Main ─────────────────────────────────────────────────────────────────────

def main() -> None:
    args = build_parser().parse_args()
    cmd  = args.command

    try:
        if cmd in ("analyse", "analyze", None):
            asyncio.run(_run_analysis(args))
        elif cmd == "feedback":
            _run_feedback(args)
        elif cmd == "audit":
            _run_audit(args)
        elif cmd == "monitor":
            asyncio.run(_run_monitor(args))
        elif cmd == "memory":
            _run_memory(args)
        elif cmd == "replay":
            asyncio.run(_run_replay(args))
        elif cmd == "outcomes":
            _run_outcomes(args)
        elif cmd == "graph":
            _run_graph(args)
        elif cmd == "registry":
            _run_registry(args)
        elif cmd == "calibration":
            _run_calibration(args)
        elif cmd == "backtest":
            _run_backtest(args)
        elif cmd == "portfolio":
            _run_portfolio(args)
        elif cmd == "entities":
            _run_entities(args)
        elif cmd == "explain":
            _run_explain(args)
        elif cmd == "marketdata":
            _run_marketdata(args)
        elif cmd == "deals":
            _run_deals(args)
        elif cmd == "countries":
            _run_countries(args)
        elif cmd == "research":
            _run_research(args)
        elif cmd == "profile":
            _run_profile(args)
        else:
            console.print("[red]Unknown command. Run with --help.[/red]")
    except KeyboardInterrupt:
        console.print("\n[dim]Interrupted.[/dim]"); sys.exit(0)
    except RuntimeError as e:
        console.print(f"\n[bold red]Error:[/bold red] {e}"); sys.exit(1)
    except Exception as e:
        console.print(f"\n[bold red]Unexpected error:[/bold red] {e}"); raise


if __name__ == "__main__":
    main()
