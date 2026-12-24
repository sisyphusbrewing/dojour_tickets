-- The ticketing@ box office inbox, read so customer replies stop sitting
-- unseen (Sam, Dec 23 2026: "Can you help handle the refund process
-- automatically when the replies are coming back"). On that snowstorm night
-- 45 ticket holders were told to reply for a refund and nobody but Sam's own
-- phone could see the answers.
--
--   ticketing_threads   one row per conversation in which a customer wrote,
--                       filed every hour by ticketing_inbox.py: who wrote,
--                       the subject, the first lines, whether they are asking
--                       for a refund, whose turn it is, plus a call and a
--                       note Claude leaves on it (refund link handed to Sam,
--                       refunded, answered).
--
-- These are customers' names, addresses and words. Nobody's login can read
-- the table: not staff, not managers, not signed-out visitors. Only the
-- service key (the hourly job, and Claude's database connection) can.

create table if not exists public.ticketing_threads (
  key           text primary key,                    -- "gm:<Gmail thread id>"
  subject       text,
  from_name     text,
  from_email    text,
  wants_refund  boolean not null default false,      -- they asked for their money back
  snippet       text,                                -- the first lines of the customer's latest email
  link          text,                                -- opens the conversation in Gmail
  first_at      timestamptz,
  last_at       timestamptz,
  msg_count     int,
  waiting_on    text,                                -- us | them
  status        text,                                -- Claude's call: told_sam | refunded | answered | no_action; empty = new
  status_at     timestamptz,
  note          text,
  created_at    timestamptz not null default now(),
  updated_at    timestamptz not null default now()
);
create index if not exists ticketing_threads_last_at_idx on public.ticketing_threads (last_at desc);

create trigger ticketing_threads_set_updated_at
  before update on public.ticketing_threads
  for each row execute function public.set_updated_at();

-- Supabase hands every signed-in (and signed-out) visitor full rights on a new
-- table and leaves it to the policies to say no. Take those back, and write
-- no policy for them at all.
alter table public.ticketing_threads enable row level security;
revoke all on public.ticketing_threads from anon, authenticated;

create policy "Allow service_role full access to ticketing_threads"
  on public.ticketing_threads for all to service_role using (true) with check (true);
