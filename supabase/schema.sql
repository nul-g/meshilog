-- メシログ 本番データベース構築用SQL（Supabase SQL Editorで実行）
create extension if not exists pgcrypto;

create table public.users (
  id uuid primary key default gen_random_uuid(),
  line_user_id text unique not null,
  line_display_name text not null,
  app_nickname text,
  avatar_url text,
  status text not null default 'active' check (status in ('active', 'inactive')),
  is_owner boolean not null default false,
  last_login_at timestamptz not null default now(),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table public.groups (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  description text,
  allowed_categories text[] not null default array['ラーメン', 'うどん', 'そば', 'レストラン', '居酒屋', '日本酒居酒屋', 'カフェ', '喫茶', 'スイーツ', 'パン', '和食', '定食', 'とんかつ', '焼肉', '鉄板', '寿司', '海鮮', 'うなぎ', 'カレー', 'エスニック', '中華', '洋食', 'イタリアン', 'ファストフード', '駅弁', 'その他'],
  invite_token text unique not null default encode(gen_random_bytes(12), 'hex'),
  created_by uuid not null references public.users(id),
  created_at timestamptz not null default now()
);

create table public.group_members (
  group_id uuid not null references public.groups(id) on delete cascade,
  user_id uuid not null references public.users(id) on delete cascade,
  role text not null default 'member' check (role in ('admin', 'member')),
  joined_at timestamptz not null default now(),
  primary key (group_id, user_id)
);

-- 独自蓄積する全国飲食店マスタ（OpenStreetMap差分同期・新店/閉店履歴）
create table public.master_places (
  id uuid primary key default gen_random_uuid(),
  osm_id text unique not null,
  shop_name text not null,
  category text not null check (category in ('ラーメン', 'うどん', 'そば', 'レストラン', '居酒屋', '日本酒居酒屋', 'カフェ', '喫茶', 'スイーツ', 'パン', '和食', '定食', 'とんかつ', '焼肉', '鉄板', '寿司', '海鮮', 'うなぎ', 'カレー', 'エスニック', '中華', '洋食', 'イタリアン', 'ファストフード', '駅弁', 'その他')),
  address text,
  lat double precision not null,
  lng double precision not null,
  status text not null default 'open' check (status in ('open', 'closed')),
  first_seen_at timestamptz not null default now(),
  last_seen_at timestamptz not null default now(),
  closed_at timestamptz,
  source_url text,
  rating numeric(2,1),
  is_featured boolean not null default false
);

create table public.spot_reviews (
  id uuid primary key default gen_random_uuid(),
  author_id uuid not null references public.users(id),
  master_place_id uuid references public.master_places(id) on delete set null,
  shop_name text not null,
  category text not null check (category in ('ラーメン', 'うどん', 'そば', 'レストラン', '居酒屋', '日本酒居酒屋', 'カフェ', '喫茶', 'スイーツ', 'パン', '和食', '定食', 'とんかつ', '焼肉', '鉄板', '寿司', '海鮮', 'うなぎ', 'カレー', 'エスニック', '中華', '洋食', 'イタリアン', 'ファストフード', '駅弁', 'その他')),
  address text,
  lat double precision not null,
  lng double precision not null,
  rating smallint not null check (rating between 1 and 5),
  comment text,
  image_path text,
  visit_date date not null default current_date,
  verification_status text not null default 'unverified' check (verification_status in ('unverified', 'verified', 'suggested', 'dismissed')),
  verification_suggestion jsonb,
  verified_at timestamptz,
  verification_note text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table public.review_group_shares (
  review_id uuid not null references public.spot_reviews(id) on delete cascade,
  group_id uuid not null references public.groups(id) on delete cascade,
  shared_at timestamptz not null default now(),
  primary key (review_id, group_id)
);

create index idx_master_places_coords on public.master_places(lat, lng);
create index idx_master_places_status on public.master_places(status);
create index idx_spot_reviews_author on public.spot_reviews(author_id);
create index idx_review_shares_group on public.review_group_shares(group_id);

create or replace function public.is_group_member(target_group_id uuid)
returns boolean
language sql
security definer
stable
as $$
  select exists (
    select 1 from public.group_members
    where group_id = target_group_id
      and user_id = auth.uid()
  );
$$;

create or replace function public.is_review_author(target_review_id uuid)
returns boolean
language sql
security definer
stable
as $$
  select exists (
    select 1 from public.spot_reviews
    where id = target_review_id
      and author_id = auth.uid()
  );
$$;

alter table public.users enable row level security;
alter table public.groups enable row level security;
alter table public.group_members enable row level security;
alter table public.master_places enable row level security;
alter table public.spot_reviews enable row level security;
alter table public.review_group_shares enable row level security;

create policy "users_select_self_or_group" on public.users
  for select using (
    id = auth.uid()
    or exists (
      select 1 from public.group_members gm1
      join public.group_members gm2 on gm1.group_id = gm2.group_id
      where gm1.user_id = auth.uid() and gm2.user_id = users.id
    )
  );

create policy "users_update_self" on public.users
  for update using (id = auth.uid());

create policy "groups_select_member" on public.groups
  for select using (public.is_group_member(id));

create policy "groups_insert_auth" on public.groups
  for insert with check (created_by = auth.uid());

create policy "groups_update_admin" on public.groups
  for update using (
    exists (
      select 1 from public.group_members
      where group_id = groups.id and user_id = auth.uid() and role = 'admin'
    )
  );

create policy "group_members_select_member" on public.group_members
  for select using (public.is_group_member(group_id));

create policy "group_members_insert_self" on public.group_members
  for insert with check (user_id = auth.uid());

create policy "master_places_select_auth" on public.master_places
  for select using (auth.role() = 'authenticated');

create policy "reviews_select_own_or_shared" on public.spot_reviews
  for select using (
    author_id = auth.uid()
    or exists (
      select 1
      from public.review_group_shares s
      join public.groups g on g.id = s.group_id
      where s.review_id = spot_reviews.id
        and public.is_group_member(s.group_id)
        and spot_reviews.category = any(g.allowed_categories)
    )
  );

create policy "reviews_insert_own" on public.spot_reviews
  for insert with check (author_id = auth.uid());

create policy "reviews_update_own" on public.spot_reviews
  for update using (author_id = auth.uid());

create policy "reviews_delete_own" on public.spot_reviews
  for delete using (author_id = auth.uid());

create policy "shares_select_member" on public.review_group_shares
  for select using (
    public.is_group_member(group_id)
    or public.is_review_author(review_id)
  );

create policy "shares_manage_own_review" on public.review_group_shares
  for all using (
    public.is_review_author(review_id)
  );

-- Keep-Alive用（RLS有効のため未ログイン時は空配列[]のみ返りデータ漏洩なし）
grant select on public.spot_reviews to anon;
grant select on public.review_group_shares to anon;
grant select on public.groups to anon;

-- service_role（line-auth Edge Function / OSM同期用）と authenticated（ログイン済みユーザー用）の権限付与
grant all on public.users, public.groups, public.group_members, public.master_places, public.spot_reviews, public.review_group_shares to service_role;
grant select, insert, update, delete on public.users, public.groups, public.group_members, public.master_places, public.spot_reviews, public.review_group_shares to authenticated;
