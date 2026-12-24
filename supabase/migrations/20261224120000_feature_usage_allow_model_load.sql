-- The financial model counts company loads as the 'model_load' feature, but feature_usage only allowed 'ai', so every
-- load failed at the insert and the app showed "Your plan could not be checked". Allow both features.
alter table public.feature_usage drop constraint if exists feature_usage_feature_check;
alter table public.feature_usage add constraint feature_usage_feature_check check (feature in ('ai', 'model_load'));
