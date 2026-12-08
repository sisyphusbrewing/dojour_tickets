-- Sam's personal Gmail, read so Claude can help him keep up with it (Sam, Dec
-- 8 2026: "Can we link [my personal Gmail] to this as well? I need help with
-- that inbox as well").
--
--   personal_threads          one row per email conversation, filed every hour
--                             by personal_inbox.py: who wrote, the subject, the
--                             first lines, whether it is still in the inbox,
--                             plus a note Claude leaves on it.
--   personal_inbox_settings   one row: the address of that mailbox. Kept here
--                             and not in the repo, because the repo is public.
--
-- This is Sam's own mail, not the club's. Nobody's login can read either
-- table: not staff, not managers, not signed-out visitors. Only the service
-- key (the hourly job, and Claude's database connection) can.

create table if not exists public.personal_inbox_settings (
  id       int primary key default 1 check (id = 1),
  address  text not null
);

create table if not exists public.personal_threads (
  key          text primary key,                     -- "gm:<Gmail thread id>"
  subject      text,
  from_name    text,
  from_email   text,
  snippet      text,                                 -- the first lines of the latest email from someone else
  files        text,                                 -- names of attachments
  link         text,                                 -- opens the conversation in Gmail
  first_at     timestamptz,
  last_at      timestamptz,
  msg_count    int,
  i_wrote      boolean not null default false,       -- Sam wrote in this conversation
  automatic    boolean not null default false,       -- a newsletter, a receipt, a notice: no person behind it
  waiting_on   text,                                 -- me | them | nobody
  in_inbox     boolean not null default false,
  unread       boolean not null default false,
  starred      boolean not null default false,
  tab          text,                                 -- primary | promotions | social | updates | forums
  status       text,                                 -- Claude's call: needs_sam | handled | later | trashed; empty = new
  status_at    timestamptz,
  note         text,
  created_at   timestamptz not null default now(),
  updated_at   timestamptz not null default now()
);
create index if not exists personal_threads_last_at_idx on public.personal_threads (last_at desc);

create trigger personal_threads_set_updated_at
  before update on public.personal_threads
  for each row execute function public.set_updated_at();

-- Supabase hands every signed-in (and signed-out) visitor full rights on a new
-- table and leaves it to the policies to say no. Take those back, and write
-- no policy for them at all.
alter table public.personal_threads enable row level security;
alter table public.personal_inbox_settings enable row level security;
revoke all on public.personal_threads from anon, authenticated;
revoke all on public.personal_inbox_settings from anon, authenticated;

create policy "Allow service_role full access to personal_threads"
  on public.personal_threads for all to service_role using (true) with check (true);
create policy "Allow service_role full access to personal_inbox_settings"
  on public.personal_inbox_settings for all to service_role using (true) with check (true);
