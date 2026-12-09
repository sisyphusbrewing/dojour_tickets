-- The books, read from Wave (Sam, Dec 9 2026: "I'm in Wave and I can make an
-- app with an api"). Sam keeps the club's accounting in Wave. Claude had only
-- old exports to go on for settlements, the move's financing math and updates
-- for Lindsey, so wave_books.py now reads Wave once a day.
--
-- Wave's API hands over the list of accounts (Sales, Rent, Checking, ...) and
-- what each one's balance is today. It does not hand over transactions or
-- reports. So the job keeps one row per account per day, and what happened in
-- a month is the difference between two days' rows.
--
--   wave_accounts   one row per account per day: its name, its kind (income,
--                   expense, asset ...) and its balance that day.
--   wave_runs       one row per run: how many accounts it saved, and the list
--                   of things Wave's API offers that day, so we notice if Wave
--                   ever starts handing over transactions.
--
-- This is the club's money. Nobody's login can read either table: not staff,
-- not managers, not signed-out visitors. Only the service key (the daily job,
-- and Claude's database connection) can.

create table if not exists public.wave_accounts (
  taken_on        date not null,                     -- the day (Minneapolis) the balance was read
  account_id      text not null,                     -- Wave's own id for the account
  business_id     text not null,
  business_name   text,
  name            text,
  display_id      text,                              -- the account number, when Sam gave it one
  type            text,                              -- ASSET | LIABILITY | EQUITY | INCOME | EXPENSE
  subtype         text,
  normal_balance  text,                              -- DEBIT | CREDIT
  currency        text,
  balance         numeric,                           -- in the business's own currency
  archived        boolean not null default false,
  taken_at        timestamptz not null default now(),
  primary key (taken_on, account_id)
);
create index if not exists wave_accounts_account_idx on public.wave_accounts (account_id, taken_on desc);

create table if not exists public.wave_runs (
  id              bigint generated always as identity primary key,
  ran_at          timestamptz not null default now(),
  businesses      int,
  accounts        int,
  api_offers      jsonb                              -- what Wave's API lets a key read, by name
);

-- Supabase hands every signed-in (and signed-out) visitor full rights on a new
-- table and leaves it to the policies to say no. Take those back, and write
-- no policy for them at all.
alter table public.wave_accounts enable row level security;
alter table public.wave_runs enable row level security;
revoke all on public.wave_accounts from anon, authenticated;
revoke all on public.wave_runs from anon, authenticated;

create policy "Allow service_role full access to wave_accounts"
  on public.wave_accounts for all to service_role using (true) with check (true);
create policy "Allow service_role full access to wave_runs"
  on public.wave_runs for all to service_role using (true) with check (true);
