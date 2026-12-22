-- Creative-economy radar: candidate transactions for a weekly list.
--
-- Read-only. Run against the deals table, then read each candidate against its sources before it is sent to anyone.
-- Nothing here changes a record, and a candidate is not a verified transaction until it has been read in full.
--
-- Known limit (22 December 2026): until that date the daily collection ran no creative-sector searches, and over 60 days
-- this filter found 3 creative-sector transactions. 18 creative-sector searches were then added; in a 12-month test
-- they surfaced 8 of the 18 company-level events in one public creative-economy directory, against 6 held before.
-- General news searches will not reach the rest, so the first job of a pilot is adding named trade-press and
-- investor-release sources and a weekly manual read. A weekly list may be short.
--
-- Change the date for each run. The sector tag media_tech is deliberately not used: it also holds AI, robotics,
-- cybersecurity and HR start-ups.

select id, announced, country, deal_type,
       left(data->>'target', 40) as target,
       left(data->>'headline', 105) as headline,
       jsonb_array_length(coalesce(data->'sources', '[]'::jsonb)) as source_count,
       data->'sources'->0->>'url' as first_source
from deals
where announced >= current_date - interval '7 days'
  and data->>'excluded' is null
  and deal_type in ('equity_funding', 'acquisition', 'debt_financing', 'exit', 'fund_raise', 'grant')
  and (coalesce(data->>'headline', '') || ' ' || coalesce(data->>'target', '')) ~*
      '\y(music|musician|record label|streaming service|film|films|filmmaker|cinema|movie|nollywood|television|tv channel|broadcaster|broadcasting|radio|newspaper|publisher|publishing|ticketing|tickets|video game|games studio|gaming studio|gaming startup|esports|creator economy|content creator|creators|entertainment|animation|podcast|concert|festival|artist|artists|fashion label)\y'
order by announced desc;
