-- ============================================================================
-- MIGRATION — « Mes activités » du portfolio.
-- À exécuter une fois dans le SQL Editor de Supabase, sur un projet existant.
-- N'ajoute qu'une table : aucune donnée existante n'est modifiée.
-- (Le schéma complet pour une installation neuve est dans schema.sql.)
-- ============================================================================

create table public.activities (
  id          uuid primary key default gen_random_uuid(),
  status      text not null default 'draft' check (status in ('draft', 'published')),
  kind        text not null check (kind in ('teach', 'build', 'learn', 'share')),
  title_fr    text not null check (title_fr <> ''),
  title_en    text not null default '',                -- vide : le site affiche le français
  text_fr     text not null default '',
  text_en     text not null default '',
  place       text not null default '',                -- ex: Brazzaville, en ligne
  happened_on date not null default current_date,
  image_url   text,
  link_url    text,
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now()
);

create index idx_activities_status_date on public.activities (status, happened_on desc);

create trigger trg_activities_updated_at
  before update on public.activities
  for each row execute function public.set_updated_at();

alter table public.activities enable row level security;

create policy "activities_select_published_or_admin"
  on public.activities for select
  using (status = 'published' or public.is_admin());

create policy "activities_admin_insert"
  on public.activities for insert
  with check (public.is_admin());

create policy "activities_admin_update"
  on public.activities for update
  using (public.is_admin())
  with check (public.is_admin());

create policy "activities_admin_delete"
  on public.activities for delete
  using (public.is_admin());
