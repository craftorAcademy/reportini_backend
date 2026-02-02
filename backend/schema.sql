create table if not exists users (
  id uuid primary key,
  email varchar(255) unique not null,
  hashed_password varchar(255) not null,
  full_name varchar(255),
  phone varchar(50),
  language varchar(10) default 'fr',
  is_admin boolean default false,
  is_verified boolean default false,
  created_at timestamptz default now()
);

create table if not exists reports (
  id uuid primary key,
  user_id uuid,
  title varchar(255) not null,
  description text not null,
  pollution_type varchar(100) not null,
  location_text varchar(255),
  lat double precision,
  lng double precision,
  photo_url text,
  is_critical boolean default false,
  status varchar(32) default 'new',
  created_at timestamptz default now()
);

create table if not exists notifications (
  id uuid primary key,
  report_id uuid,
  title varchar(255) not null,
  body text,
  is_critical boolean default false,
  is_read boolean default false,
  created_at timestamptz default now()
);

create table if not exists email_verifications (
  id uuid primary key,
  user_id uuid not null,
  code varchar(10) not null,
  expires_at timestamptz not null,
  created_at timestamptz default now()
);

create index if not exists idx_reports_status on reports(status);
create index if not exists idx_reports_type on reports(pollution_type);
