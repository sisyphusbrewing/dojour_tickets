-- One ad plan per show, so nothing goes unpromoted.
-- Sam, Dec 4 2026: "let's just standardize an ad program for all of our
-- events so we don't miss something being promoted". He approved the plan
-- that night and picked a card for every show.
--
-- ad_program.py (workflow "Ad program", every morning) writes one row per
-- upcoming show: what kind of show it is, how it is selling, its budget tier,
-- its dates, and what is due today (todo). The daily Claude task that holds
-- the Meta connection does what is due and writes back where things stand.
-- The Booking board shows a show's row as its "Ads" line.
--
-- Nothing private is kept here: show names, dates, ticket counts and ad
-- budgets. Managers and the owner can read it; only the service key writes.

create table if not exists public.ad_plans (
  key text primary key,                 -- show family | first night (or | weekly)
  family text not null,                 -- public.show_family(title)
  title text not null,
  kind text not null check (kind in ('headliner', 'house', 'free', 'weekly')),
  first_night date not null,
  last_night date not null,
  showtimes integer not null default 1,
  sold integer not null default 0,      -- website + Dojour + comps, never Sam's holds
  seats_left integer not null default 0,
  pct_sold integer not null default 0,
  tier text,                            -- none, light, standard, heavy, push, covered
  budget integer,                       -- dollars for the whole run, the tier's suggestion
  build_on date,                        -- build it switched off, card to Sam
  start_on date,                        -- ads start
  check_on date,                        -- under half sold? offer more, once
  ends_at timestamptz,                  -- 30 minutes before the last showtime
  -- not_yet, due, no_ads, covered are set by ad_program.py;
  -- waiting_sam, running, done, skipped, by_hand by the Claude task.
  status text not null default 'not_yet'
    check (status in ('not_yet', 'due', 'no_ads', 'covered', 'waiting_sam', 'running', 'done', 'skipped', 'by_hand')),
  todo text check (todo in ('build', 'top_up', 'close')),
  -- Filled in by the Claude task, never by ad_program.py:
  campaign_id text,
  ad_account_id text,
  approved_budget integer,              -- what Sam OKed on the card
  card_sent_at timestamptz,
  started_at timestamptz,
  top_up_offered_at timestamptz,
  closed_at timestamptz,
  spend numeric,
  note text,
  updated_at timestamptz not null default now()
);

alter table public.ad_plans enable row level security;

create policy "managers read ad plans" on public.ad_plans
  for select to authenticated using (public.is_manager());

-- Supabase hands every new table to anon and authenticated in full; take
-- that back and leave reading only (the policy above says who).
revoke all on public.ad_plans from anon, authenticated;
grant select on public.ad_plans to authenticated;
