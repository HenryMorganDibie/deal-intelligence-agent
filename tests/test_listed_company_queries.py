import urllib.parse

from src.engines import market_feed as mf


def test_abbreviations_and_former_names_are_searched_but_short_listed_words_are_not():
    names = mf._listed_search_names("NG")
    assert "CMFC" in names and "Deap Capital" in names and "Critical Minerals Financing" in names and "UBA" in names
    assert "CAP" not in names and "Juli" not in names


def _q(url):
    return urllib.parse.parse_qs(urllib.parse.urlparse(url).query)["q"][0]


def test_names_are_batched_quoted_and_carry_deal_words_and_the_window():
    queries = mf.listed_company_queries("when:2d", per_query=6)
    assert queries and all(country is None for _, _, country in queries)
    first = _q(queries[0][0])
    names_part = first.split(") (")[0]
    assert names_part.count('" OR "') == 5 and "acquires OR acquisition" in first and first.endswith("when:2d")
    assert all(len(u) < 1800 for u, _, _ in queries)
    seen = [n for u, _, _ in queries for n in _q(u).split(") (")[0].replace("(", "", 1).split(" OR ")]
    assert '"CMFC"' in seen


def test_every_listed_name_is_in_exactly_one_query():
    queries = mf.listed_company_queries("when:2d", per_query=6)
    names = mf._listed_search_names("NG")
    found = [n.strip('"') for u, _, _ in queries for n in _q(u).split(") (")[0].replace("(", "", 1).split(" OR ")]
    assert sorted(found) == names
