-- RahrBSG orders listed on the brewing app's Order tab (brewing/index.html, "RahrBSG order").
-- Each press of that button saves the order here: one row, the lines as the page showed them
-- (item id, how many, milled or not, the product page). Claude reads the newest row when Sam
-- says "fill my RahrBSG cart" and adds each line from its product page in Sam's Chrome, because
-- RahrBSG's cart only keeps lines added that way (Sam, Dec 7 2026: the old one-link fill "broke
-- it again"). Nothing here orders or pays for anything. filled_at is set once a row is in the cart.

create table if not exists public.rahr_orders (
  id bigint generated always as identity primary key,
  created_at timestamptz not null default now(),
  lines jsonb not null,
  skipped jsonb not null default '[]'::jsonb,
  -- true = pickup at RahrBSG's Shakopee warehouse, false = delivery, empty = not picked yet (ask Sam).
  pickup boolean,
  filled_at timestamptz
);

alter table public.rahr_orders enable row level security;

create policy "Allow authenticated staff full access to rahr_orders"
  on public.rahr_orders for all to authenticated using (true) with check (true);
create policy "Allow service_role full access to rahr_orders"
  on public.rahr_orders for all to service_role using (true) with check (true);
