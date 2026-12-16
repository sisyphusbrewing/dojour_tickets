-- Gift cards: the number printed on the card is the card's number (Sam, Dec 15
-- 2026: asked whether staff need to write the number on a card, "I'm worried
-- the sharpie will smear?", then "we should put that on the front going
-- forward", and "Yes to the numbers").
--
-- Until now the Boulder gave every new card the next number up. A number
-- printed on a sticker ahead of time would only match if cards were sold in
-- number order, and with four designs guests pick. So the station can now say
-- which number to use: the one printed on the card in the bartender's hand.
--
--   gift_card_new()        as before, for a card with no number printed on it:
--                          it gets the lowest number not used yet.
--   gift_card_new(27)      makes card #27. Refused if #27 is already a card,
--                          so a typing slip can't make two cards with one
--                          number or quietly make the wrong one twice.
--
-- "Lowest number not used yet" is the same as "next number up" while the
-- numbers have no gaps, which is how they stand today (1 to 13 on Dec 15
-- 2026). It matters once printed numbers start higher (the first printed
-- batch starts at 101): cards without a printed number keep counting up from
-- 14 instead of jumping past the printed ones and colliding with them.
--
-- Everything else is unchanged: any staff login, one card at a time, at most
-- 30 a day per login, and a card's number can never be changed afterwards.

drop function if exists public.gift_card_new();

create or replace function public.gift_card_new(p_number int default null)
returns jsonb language plpgsql security definer set search_path = public as $$
declare v_next int; v_code text; v_today int;
begin
  if not public.is_staff() then raise exception 'Sign in with your own staff login to make a card.'; end if;
  select count(*) into v_today from public.gift_cards
   where made_by = auth.uid() and made_at > now() - interval '1 day';
  if v_today >= 30 then raise exception 'That''s 30 new cards today from this login. Ask a manager.'; end if;
  lock table public.gift_cards in exclusive mode;
  if p_number is null then
    -- No number printed on the card: the lowest number nobody has yet.
    select min(n) into v_next
      from generate_series(1, (select coalesce(max(number), 0) + 1 from public.gift_cards)) n
     where not exists (select 1 from public.gift_cards g where g.number = n);
  else
    if p_number < 1 or p_number > 99999 then
      raise exception 'A card number is 1 to 99999. Check the number printed on the card.';
    end if;
    if exists (select 1 from public.gift_cards where number = p_number) then
      raise exception 'Card #% is already made. Check the number printed on the card.', p_number;
    end if;
    v_next := p_number;
  end if;
  v_code := replace(gen_random_uuid()::text, '-', '');
  insert into public.gift_cards (number, code, made_by) values (v_next, v_code, auth.uid());
  return jsonb_build_object('number', v_next, 'code', v_code);
end $$;

revoke all on function public.gift_card_new(int) from public, anon, authenticated;
grant execute on function public.gift_card_new(int) to authenticated;
