-- Guest starts include quota reservations before saving. Never add them to profiles.
-- Tracked totals include surviving rows at migration and subsequent activity.
-- Removed accounts that register again count as new registrations.
select
  (select count(*) from baxi_web.people where not guest) as signed_up,
  coalesce(sum(n) filter(where what='guests'),0) as guest_starts,
  (select count(*) from baxi_web.people where guest) as guest_profiles_now,
  (select count(distinct c.person) from baxi_web.chats c join baxi_web.people p on p.id=c.person where not p.guest) as signed_up_and_chatted,
  (select count(*) from baxi_web.lines where role='you') + coalesce(sum(n) filter(where what='removed_message'),0) as tracked_messages,
  (select count(*) from baxi_web.people where guest) + coalesce(sum(n) filter(where what='removed_guest'),0) as tracked_guest_profiles,
  (select count(*) from baxi_web.people where not guest) + coalesce(sum(n) filter(where what='removed_signup'),0) as tracked_signups
from baxi_web.counts;
