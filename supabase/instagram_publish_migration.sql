-- Run once in Supabase SQL Editor after the original content queue schema.
alter table public.ds_content_queue
  drop constraint if exists ds_content_queue_status_check;

alter table public.ds_content_queue
  add constraint ds_content_queue_status_check
  check (status in (
    'PENDING_APPROVAL',
    'PUBLISHING',
    'PUBLISHED',
    'PUBLICATION_FAILED',
    'APPROVED',
    'REJECTED'
  ));

alter table public.ds_content_queue
  add column if not exists instagram_media_id text,
  add column if not exists instagram_permalink text,
  add column if not exists published_at timestamptz,
  add column if not exists publication_error text;
