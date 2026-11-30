-- Prices aligned with the investor deck: Pro about $25 a month, Team about $2,000 a year (inside the $1,800 to $2,400
-- band), Institutional from $5,000 a year by contract. Naira at about 1,380 per dollar. A new amount gets a new Paystack
-- plan code on its first checkout (billing_plan_codes is keyed by amount), so no plan code needs clearing.
update public.api_plans set price_month_ngn = 35000, price_year_ngn = 350000 where plan = 'pro';
update public.api_plans set price_month_ngn = 275000, price_year_ngn = 2750000 where plan = 'team';
