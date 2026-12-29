-- Baxi's website: its own tables. Paste all of this into Supabase > SQL Editor and press Run. Running it again is safe: it keeps what is stored.
-- It doesn't read or change anything of the phone app's.
--
-- Nothing here can be opened with the public key alone. Every function first asks for the website's own key (BAXI_WEB_KEY), and only its
-- fingerprint is stored. Names, chats, phone numbers and calendar sign-ins arrive already encrypted, so they can't be read here either.

create schema if not exists baxi_web;
revoke all on schema baxi_web from public, anon, authenticated;

create table if not exists baxi_web.key (hash text primary key);
create table if not exists baxi_web.people (
  id uuid primary key, guest boolean not null default false, profile text not null, seen_at timestamptz not null default now());
create table if not exists baxi_web.robots (       -- one person's Baxi while nobody is looking, and which copy of the website is running it now
  person uuid primary key references baxi_web.people (id) on delete cascade,
  version bigint not null default 0, kept text, holder text, until timestamptz, wanted text);
create table if not exists baxi_web.chats (
  id uuid primary key, person uuid not null references baxi_web.people (id) on delete cascade,
  title text not null, started_at timestamptz not null, last_at timestamptz not null);
create table if not exists baxi_web.lines (
  id uuid primary key, chat uuid not null references baxi_web.chats (id) on delete cascade,
  role text not null check (role in ('you', 'baxi')), body text not null, said_at timestamptz not null);
create table if not exists baxi_web.counts (what text not null, day date not null, n int not null default 0, primary key (what, day));
create table if not exists baxi_web.spend (day date primary key, rupees numeric not null default 0);
alter table baxi_web.key enable row level security;
alter table baxi_web.people enable row level security;
alter table baxi_web.robots enable row level security;
alter table baxi_web.chats enable row level security;
alter table baxi_web.lines enable row level security;
alter table baxi_web.counts enable row level security;
alter table baxi_web.spend enable row level security;
create index if not exists chats_newest on baxi_web.chats (person, last_at desc);
create index if not exists lines_in_order on baxi_web.lines (chat, said_at);

create or replace function baxi_web.allowed(p_key text) returns void language plpgsql set search_path = '' as $$
begin
  if p_key is null or not exists (select 1 from baxi_web.key k where k.hash = encode(sha256(convert_to(p_key, 'UTF8')), 'hex')) then
    raise exception 'Only Baxi''s website can do this' using errcode = '42501';
  end if;
end $$;

-- ---------- people ----------
create or replace function public.web_person(p_key text, p_id uuid) returns text
language plpgsql security definer set search_path = '' as $$
declare found text;
begin
  perform baxi_web.allowed(p_key);
  update baxi_web.people set seen_at = now() where id = p_id returning profile into found;
  return found;
end $$;

create or replace function public.web_person_save(p_key text, p_id uuid, p_profile text, p_guest boolean) returns void
language plpgsql security definer set search_path = '' as $$
begin
  perform baxi_web.allowed(p_key);
  insert into baxi_web.people (id, guest, profile) values (p_id, p_guest, p_profile)
    on conflict (id) do update set profile = excluded.profile, seen_at = now();
  insert into baxi_web.robots (person) values (p_id) on conflict do nothing;
end $$;

create or replace function public.web_person_delete(p_key text, p_id uuid) returns void
language plpgsql security definer set search_path = '' as $$
begin
  perform baxi_web.allowed(p_key);
  delete from baxi_web.people where id = p_id;             -- their Baxi and chats go with it
end $$;

alter table baxi_web.people add column if not exists keep_guest boolean not null default false;

create or replace function public.web_guest_create(p_key text, p_id uuid, p_profile text) returns void
language plpgsql security definer set search_path = '' as $$
begin
  perform baxi_web.allowed(p_key);
  insert into baxi_web.people(id,guest,profile,keep_guest) values(p_id,true,p_profile,true)
    on conflict (id) do nothing;
  insert into baxi_web.robots(person) values(p_id) on conflict do nothing;
end $$;
revoke all on function public.web_guest_create(text,uuid,text) from public, authenticated;
grant execute on function public.web_guest_create(text,uuid,text) to anon;

create or replace function public.web_tidy(p_key text) returns void
language plpgsql security definer set search_path = '' as $$
begin
  perform baxi_web.allowed(p_key);
  delete from baxi_web.people where guest and not keep_guest and seen_at < now() - interval '1 day';
  delete from baxi_web.counts where day < current_date - 7 and what not in ('guests','removed_guest','removed_signup','removed_message');
end $$;

-- Keep only totals when a row goes away. A rollback also rolls back the count.
create or replace function baxi_web.count_removed() returns trigger
language plpgsql set search_path = '' as $$
declare metric text;
begin
  if tg_table_name = 'people' then
    metric := case when old.guest then 'removed_guest' else 'removed_signup' end;
  elsif old.role = 'you' then
    metric := 'removed_message';
  else
    return old;
  end if;
  insert into baxi_web.counts as c(what,day,n) values(metric,current_date,1)
    on conflict (what,day) do update set n = c.n + 1;
  return old;
end $$;
revoke all on function baxi_web.count_removed() from public,anon,authenticated;
create or replace trigger count_removed after delete on baxi_web.people for each row execute function baxi_web.count_removed();
create or replace trigger count_removed after delete on baxi_web.lines for each row execute function baxi_web.count_removed();

-- ---------- one Baxi, run in one place at a time ----------
create or replace function public.web_take(p_key text, p_id uuid, p_holder text, p_version bigint) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare r baxi_web.robots;
begin
  perform baxi_web.allowed(p_key);
  select * into r from baxi_web.robots where person = p_id for update;
  if r.person is null then return jsonb_build_object('gone', true); end if;
  if r.holder is not null and r.holder <> p_holder and r.until > now() then
    update baxi_web.robots set wanted = p_holder where person = p_id;
    return jsonb_build_object('wait', true);
  end if;
  update baxi_web.robots set holder = p_holder, until = now() + interval '20 seconds', wanted = null where person = p_id;
  return jsonb_build_object('version', r.version, 'kept', case when r.version = p_version then null else r.kept end);
end $$;

create or replace function public.web_keep(p_key text, p_id uuid, p_holder text, p_kept text, p_let_go boolean) returns jsonb
language plpgsql security definer set search_path = '' as $$
declare r baxi_web.robots;
begin
  perform baxi_web.allowed(p_key);
  update baxi_web.robots set kept = coalesce(p_kept, kept), version = version + (p_kept is not null)::int,
      until = case when p_let_go then null else now() + interval '20 seconds' end, holder = case when p_let_go then null else holder end
    where person = p_id and holder = p_holder returning * into r;
  if r.person is null then return jsonb_build_object('lost', true); end if;
  return jsonb_build_object('version', r.version, 'wanted', r.wanted is not null and r.wanted <> p_holder);
end $$;

-- ---------- chats ----------
create or replace function public.web_say(p_key text, p_id uuid, p_chat uuid, p_title text, p_first boolean, p_line uuid, p_role text, p_body text, p_at timestamptz)
returns text language plpgsql security definer set search_path = '' as $$
begin
  perform baxi_web.allowed(p_key);
  if p_first then
    insert into baxi_web.chats (id, person, title, started_at, last_at) values (p_chat, p_id, p_title, p_at, p_at) on conflict (id) do nothing;
  end if;
  update baxi_web.chats c set title = p_title, last_at = greatest(c.last_at, p_at) where c.id = p_chat and c.person = p_id;
  if not found then return 'gone'; end if;                  -- deleted on the page: it must not come back
  insert into baxi_web.lines (id, chat, role, body, said_at) values (p_line, p_chat, p_role, p_body, p_at) on conflict (id) do nothing;
  return 'saved';
end $$;

create or replace function public.web_chats(p_key text, p_id uuid) returns jsonb
language plpgsql security definer set search_path = '' as $$
begin
  perform baxi_web.allowed(p_key);
  return coalesce((select jsonb_agg(jsonb_build_object('id', c.id, 'title', c.title, 'last_at', c.last_at) order by c.last_at desc)
    from (select * from baxi_web.chats where person = p_id order by last_at desc limit 200) c), '[]');
end $$;

create or replace function public.web_chat(p_key text, p_id uuid, p_chat uuid) returns jsonb
language plpgsql security definer set search_path = '' as $$
begin
  perform baxi_web.allowed(p_key);
  return coalesce((select jsonb_agg(jsonb_build_object('role', l.role, 'body', l.body, 'said_at', l.said_at) order by l.said_at)
    from (select m.* from baxi_web.lines m join baxi_web.chats c on c.id = m.chat where c.id = p_chat and c.person = p_id order by m.said_at desc limit 500) l), '[]');
end $$;

create or replace function public.web_chat_delete(p_key text, p_id uuid, p_chat uuid) returns void     -- without a chat: all of them
language plpgsql security definer set search_path = '' as $$
begin
  perform baxi_web.allowed(p_key);
  delete from baxi_web.chats where person = p_id and (p_chat is null or id = p_chat);
end $$;

-- ---------- limits ----------
create or replace function public.web_count(p_key text, p_what text, p_day date, p_most int) returns boolean      -- true if there was one left, and it is used now
language plpgsql security definer set search_path = '' as $$
begin
  perform baxi_web.allowed(p_key);
  insert into baxi_web.counts (what, day, n) values (p_what, p_day, 0) on conflict do nothing;
  update baxi_web.counts set n = n + 1 where what = p_what and day = p_day and n < p_most;
  return found;
end $$;

create or replace function public.web_counted(p_key text, p_what text, p_day date) returns int
language plpgsql security definer set search_path = '' as $$
begin
  perform baxi_web.allowed(p_key);
  return coalesce((select c.n from baxi_web.counts c where c.what = p_what and c.day = p_day), 0);
end $$;

create or replace function public.web_spend(p_key text, p_day date, p_rupees numeric) returns numeric       -- what everyone together has spent that day
language plpgsql security definer set search_path = '' as $$
declare total numeric;
begin
  perform baxi_web.allowed(p_key);
  insert into baxi_web.spend as s (day, rupees) values (p_day, p_rupees) on conflict (day) do update set rupees = s.rupees + excluded.rupees returning rupees into total;
  return total;
end $$;

-- ---------- who may ask ----------
revoke all on all tables in schema baxi_web from public, anon, authenticated;
revoke all on all functions in schema baxi_web from public, anon, authenticated;
do $$
declare f regprocedure;
begin
  for f in select p.oid::regprocedure from pg_proc p join pg_namespace n on n.oid = p.pronamespace where n.nspname = 'public' and p.proname like 'web\_%' loop
    execute format('revoke all on function %s from public, authenticated', f);
    execute format('grant execute on function %s to anon', f);
  end loop;
end $$;
notify pgrst, 'reload schema';
select 'The website''s tables are ready. Next: its key (website/README.md)' as result;
