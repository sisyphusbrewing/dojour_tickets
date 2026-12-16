-- Checks for 20261215234500_gift_cards_start_at_one.sql: thirteen cards made
-- before the launch move to No. 9001 to 9013 and the next card made is No. 1.
-- Run on a throwaway Postgres loaded up to 20261118100000 (see README), on an
-- empty gift_cards table, BEFORE loading the start-at-one file:
--   psql -d t -A -t -v mig=supabase/migrations/20261215234500_gift_cards_start_at_one.sql -f supabase/tests/gift_cards/start_at_one.sql
\set ON_ERROR_STOP 0

-- Thirteen cards from before the launch; No. 1 holds $25.
insert into gift_cards (number, code, made_at)
  select n, md5('old' || n), timestamptz '2026-11-18 06:46:00+00' from generate_series(1, 13) n;
insert into gift_card_moves (card_id, kind, amount, balance_after, note)
  select id, 'load', 25, 25, 'raffle prize' from gift_cards where number = 1;

\i :mig
\i :mig

select case when count(*) = 13 and min(number) = 9001 and max(number) = 9013 then 'ok' else 'FAIL' end
  || ' the thirteen old cards are No. 9001 to 9013 (and loading the file twice moves them once)' from gift_cards;
select case when gift_balance_of((select id from gift_cards where code = md5('old1'))) = 25
             and (select number from gift_cards where code = md5('old1')) = 9001
  then 'ok' else 'FAIL' end || ' old No. 1 is No. 9001, same link, still $25';
\echo 'expect 1 ERROR: the never-changed rule is back on'
update gift_cards set number = 5 where number = 9005;

set role authenticated;
select set_config('request.jwt.claim.sub', '00000000-0000-0000-0000-000000000002', false);
select case when (gift_card_new()->>'number')::int = 1 then 'ok' else 'FAIL' end || ' the next card made at the Boulder is No. 1';
select case when gift_cards_make(2) = 2 then 'ok' else 'FAIL' end || ' a manager makes two more';
select case when (gift_card_new()->>'number')::int = 4 then 'ok' else 'FAIL' end || ' they were No. 2 and 3, the next is No. 4';
select case when (select array_agg((x->>'number')::int) from jsonb_array_elements(gift_cards_list()->'cards') x)
              = array[4,3,2,1,9013,9012,9011,9010,9009,9008,9007,9006,9005,9004,9003,9002,9001]
  then 'ok' else 'FAIL' end || ' the list shows new cards first, before-launch cards last';
select case when gift_card_find(9001) = md5('old1') then 'ok' else 'FAIL' end || ' staff find the old No. 1 by typing 9001';
