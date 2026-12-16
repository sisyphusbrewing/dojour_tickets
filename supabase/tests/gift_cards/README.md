# Checking the tap gift cards

`supabase/migrations/20261118000000_gift_cards.sql` holds the rules for the
gift cards: who can look, take money off, put money on, undo, switch off a
lost card, and that nothing is ever changed or deleted. This runs them on a
throwaway Postgres, never on the real database.

    createdb t
    psql -d t -f supabase/tests/staff_schedule/stub.sql
    psql -d t -f supabase/migrations/20261115040000_staff_schedule.sql
    psql -d t -c "alter default privileges in schema public grant all on tables to anon, authenticated"
    psql -d t -f supabase/migrations/20261118000000_gift_cards.sql
    psql -d t -f supabase/migrations/20261118010000_gift_staff_load.sql
    psql -d t -f supabase/migrations/20261118100000_gift_station_new_card.sql
    psql -d t -f supabase/migrations/20261215234500_gift_cards_start_at_one.sql
    psql -d t -f supabase/migrations/20261216040000_gift_card_printed_number.sql
    psql -d t -A -t -f supabase/tests/gift_cards/scenario.sql

The start-at-one file (Dec 15 2026) has its own checks, run on a second
throwaway database loaded the same way as far as
`20261118100000_gift_station_new_card.sql` and no further (the checks load
the start-at-one file themselves):

    psql -d t2 -A -t -v mig=supabase/migrations/20261215234500_gift_cards_start_at_one.sql -f supabase/tests/gift_cards/start_at_one.sql

Every check line should say `ok`. The steps that are meant to be refused say
how many `ERROR`s to expect just above them.
