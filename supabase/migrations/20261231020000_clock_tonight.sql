-- What is on tonight, for the green room clock's SNOOZE bar (Sam, Dec 30 2026:
-- "make the snooze button in the green room do a mode that's special for the
-- show or headliner that night").
--
-- The clock is a small board with no login, like the stage clock, so this
-- answers anyone. It only says what the website already tells the public:
-- tonight's show names and showtimes, read from the website's own calendar
-- (exchange_showtimes, rewritten by the sync every four hours). No ticket
-- counts, no prices, no names of anyone who isn't on the listing.
--
-- "Tonight" runs until 4 AM, so a late show is still tonight after midnight.
-- Answer: {"night": "2026-12-31", "shows": [{"title": "...", "times": ["7:00", "9:30"]}]}
-- in the order they start; a dark night is an empty list.

create or replace function public.clock_tonight()
returns jsonb language sql stable security definer set search_path = public as $$
  with night as (
    select ((now() at time zone 'America/Chicago') - interval '4 hours')::date as d
  ), times as (
    select distinct e.show_title, e.starts_at
    from public.exchange_showtimes e, night
    where (e.starts_at at time zone 'America/Chicago')::date = night.d
  ), shows as (
    select show_title, min(starts_at) as first_start,
           jsonb_agg(to_char(starts_at at time zone 'America/Chicago', 'FMHH12:MI') order by starts_at) as times
    from times group by show_title
  )
  select jsonb_build_object(
    'night', (select d from night),
    'shows', coalesce((select jsonb_agg(jsonb_build_object('title', show_title, 'times', times)
                                        order by first_start, show_title) from shows), '[]'::jsonb))
$$;

revoke all on function public.clock_tonight() from public;
grant execute on function public.clock_tonight() to anon, authenticated, service_role;
