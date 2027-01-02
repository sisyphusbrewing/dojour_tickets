-- Sisyphus - open on Mondays, 4 to 9 PM, from Monday Jan 11 2027.
--
-- Sam, Jan 1 2027: "Our First monday is going to be next week - a week from
-- this coming monday" and "we will be open 4-9pm that day". Mondays are part
-- of the 2027 plan to raise the money to move.
--
-- Two places in the database keep the taproom hours by day of the week:
--   staffing_settings.hours  the staff Schedule's hours. They decide how many
--                            people a day needs, and the taproom track lights
--                            read them too (taproom_hours()).
--   sign_settings.hours      the front bar LED sign's own copy.
-- This adds Monday to both. Nothing else about either row changes.
--
-- WHEN TO RUN IT: on or after Tuesday Jan 5 2027, never before. The hours go
-- by day of the week, so running it earlier would have lit the bar and asked
-- for staff on Monday Jan 4, when we were still closed.
update public.staffing_settings
   set hours = hours || '{"mon":["16:00","21:00"]}'::jsonb, updated_at = now();
update public.sign_settings
   set hours = hours || '{"mon":["16:00","21:00"]}'::jsonb
 where id = 1;
