-- Baxi app: tables and privacy rules.
-- Paste all of this into Supabase > SQL Editor and press Run. Running it again is safe: it keeps what is stored.

create table if not exists public.profiles (
  id uuid primary key references auth.users (id) on delete cascade,
  baxi_name text not null unique,                -- the name Baxi knows this person by, like Akshay
  name text not null default '' check (char_length(name) <= 60),
  age int check (age between 5 and 120),
  what_i_do text not null default '' check (char_length(what_i_do) <= 200),
  working_on text not null default '' check (char_length(working_on) <= 500),
  about text not null default '' check (char_length(about) <= 1000),
  save_chats boolean not null default true
);

alter table public.profiles add column if not exists language text         -- chosen in the app, like ta-IN. Baxi speaks it too
  check (language in ('en-IN','as-IN','bn-IN','brx-IN','doi-IN','gu-IN','hi-IN','kn-IN',
    'ks-IN','kok-IN','mai-IN','ml-IN','mni-IN','mr-IN','ne-IN','od-IN','pa-IN','sa-IN','sat-IN','sd-IN','ta-IN','te-IN','ur-IN'));

create table if not exists public.sessions (     -- one chat
  id uuid primary key,
  person uuid not null references public.profiles (id) on delete cascade,
  title text not null default 'Chat' check (char_length(title) <= 80),
  started_at timestamptz not null,
  last_at timestamptz not null,
  unique (id, person)
);

create table if not exists public.messages (     -- one bubble
  id uuid primary key,
  session_id uuid not null,
  person uuid not null,
  role text not null check (role in ('you', 'baxi')),
  body text not null,
  said_at timestamptz not null,
  foreign key (session_id, person) references public.sessions (id, person) on delete cascade
);

create index if not exists sessions_newest on public.sessions (person, last_at desc);
create index if not exists messages_in_order on public.messages (session_id, said_at);

-- The logins that belong to robots. Out of reach of the app.
create schema if not exists baxi_private;
revoke all on schema baxi_private from public, anon, authenticated;
create table if not exists baxi_private.robots (id uuid primary key references auth.users (id) on delete cascade);

-- ---------- who may do what ----------
alter table public.profiles enable row level security;
alter table public.sessions enable row level security;
alter table public.messages enable row level security;

revoke all on public.profiles, public.sessions, public.messages from public, anon, authenticated;
grant select on public.profiles, public.sessions, public.messages to authenticated;
grant update (name, age, what_i_do, working_on, about, save_chats, language) on public.profiles to authenticated;
grant delete on public.sessions to authenticated;

drop policy if exists "see my profile" on public.profiles;
create policy "see my profile" on public.profiles for select to authenticated using (id = (select auth.uid()));
drop policy if exists "change my profile" on public.profiles;
create policy "change my profile" on public.profiles for update to authenticated
  using (id = (select auth.uid())) with check (id = (select auth.uid()));
drop policy if exists "see my chats" on public.sessions;
create policy "see my chats" on public.sessions for select to authenticated using (person = (select auth.uid()));
drop policy if exists "delete my chats" on public.sessions;
create policy "delete my chats" on public.sessions for delete to authenticated using (person = (select auth.uid()));
drop policy if exists "see my messages" on public.messages;
create policy "see my messages" on public.messages for select to authenticated using (person = (select auth.uid()));

-- ---------- the only two things the robot can do ----------
create or replace function public.baxi_save(
  p_person text, p_session uuid, p_title text, p_first boolean, p_id uuid, p_role text, p_body text, p_at timestamptz
) returns text language plpgsql security definer set search_path = '' as $$
declare who public.profiles;
begin
  if not exists (select 1 from baxi_private.robots r where r.id = auth.uid()) then
    raise exception 'Only Baxi can do this' using errcode = '42501';
  end if;
  select * into who from public.profiles p where p.baxi_name = p_person;
  if who.id is null then return 'nobody'; end if;           -- this person has no login yet
  if not who.save_chats then return 'off'; end if;
  if p_first then
    insert into public.sessions (id, person, title, started_at, last_at)
      values (p_session, who.id, left(p_title, 80), p_at, p_at) on conflict (id) do nothing;
  end if;
  update public.sessions s set title = left(p_title, 80), last_at = greatest(s.last_at, p_at)
    where s.id = p_session and s.person = who.id;
  if not found then return 'gone'; end if;                  -- deleted from the phone: it must not come back
  insert into public.messages (id, session_id, person, role, body, said_at)
    values (p_id, p_session, who.id, p_role, left(p_body, 8000), p_at) on conflict (id) do nothing;
  return 'saved';
end $$;

drop function if exists public.baxi_profiles();              -- an older one gave back fewer columns
create function public.baxi_profiles()
returns table (baxi_name text, name text, age int, what_i_do text, working_on text, about text, save_chats boolean, language text)
language plpgsql security definer set search_path = '' as $$
begin
  if not exists (select 1 from baxi_private.robots r where r.id = auth.uid()) then
    raise exception 'Only Baxi can do this' using errcode = '42501';
  end if;
  return query select p.baxi_name, p.name, p.age, p.what_i_do, p.working_on, p.about, p.save_chats, p.language from public.profiles p;
end $$;

revoke all on function public.baxi_save(text, uuid, text, boolean, uuid, text, text, timestamptz) from public, anon, authenticated;
revoke all on function public.baxi_profiles() from public, anon, authenticated;
grant execute on function public.baxi_save(text, uuid, text, boolean, uuid, text, text, timestamptz) to authenticated;
grant execute on function public.baxi_profiles() to authenticated;

-- ---------- used once, by you, in people.sql ----------
create or replace function baxi_private.person(p_email text, p_name text) returns text
language plpgsql set search_path = '' as $$
declare who uuid;
begin
  select u.id into who from auth.users u where lower(u.email) = lower(trim(p_email));
  if who is null then return 'No login with the email ' || p_email || '. Make it first under Authentication > Users.'; end if;
  if exists (select 1 from baxi_private.robots r where r.id = who) then return p_email || ' is the robot. Use another email for ' || p_name || '.'; end if;
  insert into public.profiles (id, baxi_name, name) values (who, p_name, p_name)
    on conflict (id) do update set baxi_name = excluded.baxi_name;
  return p_name || ' is ready';
end $$;

create or replace function baxi_private.robot(p_email text) returns text
language plpgsql set search_path = '' as $$
declare who uuid;
begin
  select u.id into who from auth.users u where lower(u.email) = lower(trim(p_email));
  if who is null then return 'No login with the email ' || p_email || '. Make it first under Authentication > Users.'; end if;
  if exists (select 1 from public.profiles p where p.id = who) then return p_email || ' belongs to a person. The robot needs its own email.'; end if;
  insert into baxi_private.robots (id) values (who) on conflict do nothing;
  return 'The robot is ready';
end $$;
revoke all on all functions in schema baxi_private from public, anon, authenticated;

select 'Baxi''s tables are ready. Next: people.sql' as result;
