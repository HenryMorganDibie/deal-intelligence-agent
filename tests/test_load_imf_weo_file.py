import importlib.util
import json
from datetime import date
from pathlib import Path

import pytest

from src.data import africa_countries
from src.engines.country_dashboard import IMF_INDICATORS

_spec = importlib.util.spec_from_file_location("load_imf_weo_file", Path(__file__).resolve().parents[1] / "scripts" / "load_imf_weo_file.py")
weo = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(weo)

TODAY = date(2027, 1, 5)
HEADER = ["WEO Country Code", "ISO", "WEO Subject Code", "Country", "Subject Descriptor", "Units", "Scale",
          "Country/Series-specific Notes", "2019", "2025", "2026", "2027", "2031", "2038", "Estimates Start After"]


def make(countries=None, subjects=None, delimiter="\t", footer=True):
    rows = [delimiter.join(HEADER)]
    for i, c in enumerate(countries or [c.iso3 for c in africa_countries.COUNTRIES]):
        for subject in subjects or list(IMF_INDICATORS):
            rows.append(delimiter.join([str(100 + i), c, subject, "Name", "Desc", "Percent", "", "", "1.5", "4.0", "4,200", "n/a", "3.9", "9.9", "2025"]))
        rows.append(delimiter.join([str(100 + i), c, "NGDPD", "Name", "GDP dollars", "Billions", "", "", "1", "1", "1", "1", "1", "1", "2025"]))
    if footer:
        rows.append("International Monetary Fund, World Economic Outlook Database, October 2026")
    return "\n".join(rows)


def test_parse_keeps_the_four_subjects_the_window_and_numbers():
    series, edition = weo.parse(make(), TODAY)
    assert set(series) == set(IMF_INDICATORS) and edition == "October 2026"
    nga = series["NGDP_RPCH"]["NGA"]
    assert nga == {"2025": 4.0, "2026": 4200.0, "2031": 3.9}            # 2019 and 2038 fall outside 2021 to 2032; "n/a" skipped; "4,200" read
    assert all(len(rows) == 54 for rows in series.values())
    assert "NGDPD" not in series


def test_a_comma_separated_file_and_a_utf16_file_are_read():
    assert len(weo.parse(make(delimiter=","), TODAY)[0]["PCPIPCH"]) == 54
    raw = make().encode("utf-16")
    assert len(weo.parse(weo.decode(raw), TODAY)[0]["GGXWDG_NGDP"]) == 54
    assert weo.decode("caf\u00e9".encode("latin-1")) == "caf\u00e9"


def test_countries_outside_africa_are_ignored_and_an_incomplete_file_is_refused():
    series, _ = weo.parse(make(countries=["USA", "CHN", "NGA"]), TODAY)
    assert list(series["NGDP_RPCH"]) == ["NGA"]
    assert len(weo.check(series)) == 4
    assert weo.check(weo.parse(make(), TODAY)[0]) == []


def test_a_file_that_is_not_the_by_countries_layout_is_rejected():
    with pytest.raises(weo.WeoFileError):
        weo.parse("a,b,c\n1,2,3", TODAY)
    with pytest.raises(weo.WeoFileError):
        weo.parse("ISO\tWEO Subject Code\tCountry\nNGA\tNGDP_RPCH\tNigeria", TODAY)   # no year columns


def test_main_writes_only_a_complete_file_and_records_the_edition(tmp_path, monkeypatch):
    good, bad, out = tmp_path / "weo.xls", tmp_path / "cut.xls", tmp_path / "imf.json"
    good.write_text(make())
    bad.write_text(make(countries=["NGA", "KEN"]))
    monkeypatch.setattr(weo, "date", type("D", (date,), {"today": staticmethod(lambda: TODAY)}))
    assert weo.main([str(bad), "--out", str(out)]) == 1 and not out.exists()
    assert weo.main([str(good), "--out", str(out)]) == 0
    saved = json.loads(out.read_text())
    assert saved["retrieved"] == "2027-01-05" and "October 2026" in saved["source"] and len(saved["series"]["NGDP_RPCH"]) == 54
    assert weo.main([str(good), "--out", str(out)]) == 0                    # unchanged the second time
    assert weo.main([str(tmp_path / "missing.xls"), "--out", str(out)]) == 1
