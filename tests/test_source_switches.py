"""Sources switched off in admin stop supplying stories, including those that arrive through a search."""
from src.engines import source_switches as ss


def test_stories_from_a_switched_off_source_are_dropped_wherever_they_come_from():
    items = [{"title": "a", "publisher": "TechCabal"}, {"title": "b", "publisher": "Stears", "feed": "Nigeria deals"},
             {"title": "c", "publisher": "", "feed": "Nairametrics"}, {"title": "d", "publisher": "Reuters"}]
    kept = ss.without_disabled(items, frozenset({"Tech Cabal", "nairametrics"}))
    assert [i["title"] for i in kept] == ["b", "d"]


def test_nothing_is_dropped_when_nothing_is_off():
    items = [{"title": "a", "publisher": "TechCabal"}]
    assert ss.without_disabled(items, frozenset()) == items


def test_switched_off_names_come_from_the_store(monkeypatch):
    ss._cache.clear()
    monkeypatch.setenv("SUPABASE_URL", "https://x.supabase.co")
    monkeypatch.setenv("SUPABASE_PUBLISHABLE_KEY", "k")

    class R:
        status_code = 200
        def json(self): return ["Moneyweb"]
    monkeypatch.setattr(ss.httpx, "post", lambda *a, **k: R())
    assert ss.disabled() == frozenset({"Moneyweb"}) and not ss.is_on("Moneyweb") and ss.is_on("TechCabal")
    ss._cache.clear()
