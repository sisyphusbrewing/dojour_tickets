-- Gift cards went on sale to customers the night of Dec 15 2026, and Sam
-- wants the first card sold to be No. 1 (Sam, Dec 15 2026: "I'm going to
-- start going forward with gift card #1 for tonight for the first card we
-- make").
--
-- Thirteen cards were made before that night: two real ones (No. 1 and 2,
-- $25 raffle prizes given away Nov 22 2026) and eleven test cards from
-- building the Boulder (No. 3 to 13, switched off and emptied on Dec 15 at
-- Sam's word). A card's number can't be used twice, so those thirteen move
-- up into their own block: old No. 1 becomes No. 9001, old No. 13 becomes
-- No. 9013. Numbers from 9000 up mean "made before the launch". New cards
-- count 1, 2, 3 ... and never look at that block.
--
-- Only the number shown changes. A card is found by the link written on it,
-- not by its number, so the two raffle cards keep working and keep their $25.
-- No money row (gift_card_moves) is touched.

-- Where the before-launch block starts.
create or replace function public.gift_old_block() returns int language sql immutable as $$ select 9000 $$;

-- The one-time move. The rule "gift card records are never changed" refuses
-- a number change, so it is lifted for this one statement and put straight
-- back, inside the same transaction. Only cards made before the launch night
-- are touched, so running this file again changes nothing.
do $$
begin
  if exists (select 1 from public.gift_cards
              where number < public.gift_old_block()
                and made_at < timestamptz '2026-12-15 23:30:00+00') then
    alter table public.gift_cards disable trigger gift_cards_keep;
    update public.gift_cards
       set number = number + public.gift_old_block()
     where number < public.gift_old_block()
       and made_at < timestamptz '2026-12-15 23:30:00+00';
    alter table public.gift_cards enable trigger gift_cards_keep;
  end if;
end $$;

-- The next number for a new card: one more than the highest number below the
-- before-launch block. (If we ever sell 8,999 cards, carry on past the block.)
create or replace function public.gift_next_number()
returns int language sql stable security definer set search_path = public as $$
  select case when n < public.gift_old_block() then n
              else (select max(number) + 1 from public.gift_cards) end
  from (select coalesce(max(number) filter (where number < public.gift_old_block()), 0) + 1 as n
          from public.gift_cards) x
$$;

-- One new card at the Boulder (any staff login, 30 a day). Same as before,
-- but numbered by gift_next_number().
create or replace function public.gift_card_new()
returns jsonb language plpgsql security definer set search_path = public as $$
declare v_next int; v_code text; v_today int;
begin
  if not public.is_staff() then raise exception 'Sign in with your own staff login to make a card.'; end if;
  select count(*) into v_today from public.gift_cards
   where made_by = auth.uid() and made_at > now() - interval '1 day';
  if v_today >= 30 then raise exception 'That''s 30 new cards today from this login. Ask a manager.'; end if;
  lock table public.gift_cards in exclusive mode;
  v_next := public.gift_next_number();
  v_code := replace(gen_random_uuid()::text, '-', '');
  insert into public.gift_cards (number, code, made_by) values (v_next, v_code, auth.uid());
  return jsonb_build_object('number', v_next, 'code', v_code);
end $$;

-- A batch of blank cards (managers). Same as before, numbered the same way.
create or replace function public.gift_cards_make(p_count int)
returns int language plpgsql security definer set search_path = public as $$
declare i int;
begin
  if not public.is_manager() then raise exception 'Only a manager can make new cards.'; end if;
  if p_count is null or p_count < 1 or p_count > 50 then raise exception 'Make 1 to 50 at a time.'; end if;
  lock table public.gift_cards in exclusive mode;
  for i in 1 .. p_count loop
    insert into public.gift_cards (number, code, made_by)
    values (public.gift_next_number(), replace(gen_random_uuid()::text, '-', ''), auth.uid());
  end loop;
  return p_count;
end $$;

-- The managers' list: newest card first, with the before-launch cards at the
-- bottom instead of on top.
create or replace function public.gift_cards_list()
returns jsonb language plpgsql stable security definer set search_path = public as $$
begin
  if not public.is_manager() then raise exception 'Managers only.'; end if;
  return jsonb_build_object(
    'cards', coalesce((select jsonb_agg(jsonb_build_object('number', c.number, 'code', c.code, 'active', c.active,
               'balance', public.gift_balance_of(c.id),
               'loaded', exists (select 1 from public.gift_card_moves where card_id = c.id),
               'last', (select max(at) from public.gift_card_moves where card_id = c.id))
               order by (c.number >= public.gift_old_block()), c.number desc) from public.gift_cards c), '[]'::jsonb),
    -- What's still out on cards: money we owe in drinks and tickets.
    'outstanding', (select coalesce(sum(amount), 0) from public.gift_card_moves));
end $$;

revoke all on function public.gift_old_block(), public.gift_next_number() from public, anon, authenticated;
