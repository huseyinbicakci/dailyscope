create table if not exists public.ds_content_queue (
  id uuid primary key,
  headline text not null,
  category text,
  source_name text,
  source_url text,
  source_summary text,
  caption text,
  slides jsonb not null default '[]'::jsonb,
  image_urls jsonb not null default '[]'::jsonb,
  editor_note text,
  status text not null default 'PENDING_APPROVAL'
    check (status in ('PENDING_APPROVAL','APPROVED','REJECTED')),
  human_approval boolean not null default false,
  ai_model text,
  created_at timestamptz not null default now(),
  approved_at timestamptz,
  rejected_at timestamptz
);

alter table public.ds_content_queue enable row level security;
grant usage on schema public to service_role;
grant all on table public.ds_content_queue to service_role;

insert into storage.buckets (id, name, public)
values ('ds-social-media', 'ds-social-media', true)
on conflict (id) do update set public = true;

drop policy if exists "Daily Scope public slide images" on storage.objects;
create policy "Daily Scope public slide images"
on storage.objects for select
using (bucket_id = 'ds-social-media');
