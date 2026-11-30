-- Founding-customer prices while the platform is young; the investor deck's target pricing applies from 2027.
-- Subscribers renew at the price they subscribed at (Terms, section 4), which is what locks the founding price.
update public.api_plans set price_month_ngn = 15000, price_year_ngn = 150000 where plan = 'pro';
update public.api_plans set price_month_ngn = 75000, price_year_ngn = 750000 where plan = 'team';
