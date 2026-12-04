-- Daily Scope task queue
create table if not exists public.ds_agent_tasks (
  id uuid primary key default gen_random_uuid(),
  agent text not null,
  task_type text not null,
  category text not null default 'Diğer',
  brand text,
  brief text,
  status text not null default 'Bekliyor'
    check (status in ('Bekliyor','Çalışıyor','Tamamlandı','Hata')),
  result text,
  created_at timestamptz not null default now(),
  started_at timestamptz,
  completed_at timestamptz
);
create index if not exists ds_agent_tasks_status_created_idx
  on public.ds_agent_tasks(status, created_at desc);
alter table public.ds_agent_tasks enable row level security;
grant usage on schema public to service_role;
grant select, insert, update on public.ds_agent_tasks to service_role;
