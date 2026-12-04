-- Daily Scope commerce office: Supabase schema
-- Supabase Dashboard > SQL Editor > New query > paste and Run.

create extension if not exists pgcrypto;

create table if not exists public.ds_products (
  id uuid primary key default gen_random_uuid(),
  product_url text not null unique,
  name text not null,
  brand text,
  category text not null default 'Diğer',
  seller text,
  source_host text,
  image_url text,
  description text,
  availability text,
  latest_price numeric(12,2),
  currency text not null default 'TRY',
  status text,
  verified_manually boolean not null default false,
  checked_at timestamptz not null default now(),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.ds_price_observations (
  id uuid primary key default gen_random_uuid(),
  product_id uuid not null references public.ds_products(id) on delete cascade,
  price numeric(12,2),
  currency text not null default 'TRY',
  seller text,
  observed_at timestamptz not null default now(),
  source text,
  verification_method text
);

create index if not exists ds_price_observations_product_time_idx
  on public.ds_price_observations(product_id, observed_at desc);

create table if not exists public.ds_agent_activity (
  id uuid primary key default gen_random_uuid(),
  agent text not null,
  task text not null,
  result text,
  created_at timestamptz not null default now()
);

-- MVP security: keep tables private to the server-side Supabase service role.
-- Do not expose the service-role key in browser code or public repositories.
alter table public.ds_products enable row level security;
alter table public.ds_price_observations enable row level security;
alter table public.ds_agent_activity enable row level security;
