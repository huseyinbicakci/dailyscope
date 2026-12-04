create table if not exists public.ds_product_candidates (
  candidate_id text primary key,
  category text not null,
  brand text not null,
  search_phrase text not null,
  status text not null default 'aday_arastirma_bekliyor',
  source text not null default 'curated_seed',
  product_url text,
  price_try numeric,
  price_checked_at timestamptz,
  note text,
  created_at timestamptz not null default now()
);
create index if not exists ds_product_candidates_category_idx on public.ds_product_candidates(category);
create index if not exists ds_product_candidates_status_idx on public.ds_product_candidates(status);
alter table public.ds_product_candidates enable row level security;
grant usage on schema public to service_role;
grant select, insert, update, delete on public.ds_product_candidates to service_role;