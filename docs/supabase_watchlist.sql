-- Run once in Supabase: SQL Editor -> New query -> paste -> Run.
-- One row per user; row-level security means a signed-in user can only read and write their own row.
create table if not exists public.watchlists (
  user_id    uuid primary key references auth.users (id) on delete cascade,
  tickers    text[] not null default '{}',
  updated_at timestamptz not null default now()
);
alter table public.watchlists enable row level security;

create policy "own watchlist: select" on public.watchlists for select using (auth.uid() = user_id);
create policy "own watchlist: insert" on public.watchlists for insert with check (auth.uid() = user_id);
create policy "own watchlist: update" on public.watchlists for update using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy "own watchlist: delete" on public.watchlists for delete using (auth.uid() = user_id);
