-- Run this once in the Supabase SQL editor.
create table if not exists messages (
  id          bigint generated always as identity primary key,
  created_at  timestamptz not null default now(),
  phone       text not null,
  direction   text not null,          -- 'in' (customer) or 'out' (bot)
  text        text not null,
  intent      text
);

create table if not exists orders (
  id          bigint generated always as identity primary key,
  created_at  timestamptz not null default now(),
  phone       text not null,
  name        text,
  address     text,
  payment     text,
  items       jsonb not null,         -- [{id, name, size, qty, price}]
  subtotal    integer not null,
  delivery    integer not null,
  total       integer not null,
  status      text not null default 'confirmed'
);

create table if not exists alerts (
  id          bigint generated always as identity primary key,
  created_at  timestamptz not null default now(),
  phone       text not null,
  reason      text,
  summary     text,
  resolved    boolean not null default false
);
