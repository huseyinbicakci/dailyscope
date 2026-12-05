-- Run once in Supabase SQL Editor after reviewing the hourly Instagram publisher setup.
-- Keeps human approval mandatory and adds publication tracking fields.

alter table public.ds_content_queue
  drop constraint if exists ds_content_queue_status_check;

alter table public.ds_content_queue
  add constraint ds_content_queue_status_check
  check (status in ('PENDING_APPROVAL', 'APPROVED', 'PUBLISHING', 'PUBLISHED', 'REJECTED'));

alter table public.ds_content_queue
  add column if not exists published_at timestamptz,
  add column if not exists instagram_media_id text;

grant select, insert, update on table public.ds_content_queue to service_role;
