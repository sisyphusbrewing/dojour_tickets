-- Store receipts from Sam's personal Gmail, kept so a card charge in the
-- books can be matched to what was bought (Sam, Dec 9 2026: "amazon sometimes
-- is personal and some are business - you can reference my e-mail for
-- receipts to see which is which").
--
-- purchase_receipts: one row per order email, filed by purchase_receipts.py:
-- the store, the day, the order number, the total and the words of the
-- receipt (what was bought).
--
-- This is Sam's own mail and his own shopping. Nobody's login can read it:
-- not staff, not managers, not signed-out visitors. Only the service key (the
-- daily job, and Claude's database connection) can.

create table if not exists public.purchase_receipts (
  key        text primary key,                     -- "<store>:<Gmail's id for the email>"
  store      text not null,                        -- amazon
  sent_at    timestamptz,
  subject    text,
  order_ids  text,                                 -- order numbers found in it, comma-separated
  total      numeric,                              -- the order total, when the email says one
  body       text,                                 -- the receipt's words, links taken out
  saved_at   timestamptz not null default now()
);
create index if not exists purchase_receipts_sent_idx on public.purchase_receipts (sent_at desc);

alter table public.purchase_receipts enable row level security;
revoke all on public.purchase_receipts from anon, authenticated;
create policy "Allow service_role full access to purchase_receipts"
  on public.purchase_receipts for all to service_role using (true) with check (true);
