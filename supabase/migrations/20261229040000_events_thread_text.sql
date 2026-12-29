-- The whole text of a few events@ conversations, kept only when asked for.
--
-- events_threads holds the first two lines of each email, which is enough to
-- sort the inbox but not to answer someone properly. On Dec 28 2026 two
-- replies (a soccer club's awards night, a volunteer happy hour) had to be
-- drafted from those two lines, because events@ was signed out of every
-- browser Claude can reach. Run by hand with FULL_KEYS, events_inbox.py now
-- saves the whole text of the conversations it is told to, here.
--
-- These are whole emails from the public, so nobody's login can read them:
-- row level security is on and there is no policy, which leaves the service
-- key only (the same as ticketing_threads and personal_threads).

create table if not exists public.events_thread_text (
  key       text primary key,              -- the same key as events_threads
  body      text not null,                 -- every email in the conversation, oldest first
  saved_at  timestamptz not null default now()
);

alter table public.events_thread_text enable row level security;
revoke all on public.events_thread_text from anon, authenticated;
