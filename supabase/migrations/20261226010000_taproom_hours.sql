-- Sisyphus - opening hours for the track lights.
--
-- Sam, Dec 25 2026, on the front taproom's track lights: "we can have those
-- lights scheduled to come up 30 mins before we open each day".
--
-- The office PC's av/house-lights/track_sun.py turns the track lights on 30
-- minutes before we open and dims them as the sun goes down. It needs to know
-- when we open, and which days we are closed. Both are already kept for the
-- staff Schedule: the taproom hours in staffing_settings.hours and the closed
-- days in staffing_days.closed. This hands out just those two things, so there
-- is one copy of the hours and changing them moves the lights too.
--
-- Anyone may call it: the hours are on the website's Visit page and a closed
-- holiday is public too. It gives no numbers, no names and no notes.
create or replace function public.taproom_hours()
returns jsonb language sql stable security definer set search_path = public as $$
  select jsonb_build_object(
    'hours', (select hours from public.staffing_settings limit 1),
    'closed', coalesce((select jsonb_agg(to_char(day, 'YYYY-MM-DD') order by day)
                        from public.staffing_days
                        where closed and day >= current_date - 2), '[]'::jsonb));
$$;
revoke all on function public.taproom_hours() from public;
grant execute on function public.taproom_hours() to anon, authenticated, service_role;
