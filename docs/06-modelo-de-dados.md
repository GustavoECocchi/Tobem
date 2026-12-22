# 06 — Modelo de dados

Postgres (Supabase). Implementar com **SQLModel + Alembic**; o SQL abaixo é a referência de estrutura e restrições.

## Regras gerais

- Tudo em UTC (`timestamptz`). Horários de agenda em hora local (`time`) + `elders.timezone`.
- Chaves `uuid` com `gen_random_uuid()`, exceto `device_events` (bigserial, alto volume).
- **Agenda versionada:** nunca dar `UPDATE` em `local_time`, `days_of_week` ou `payload` de uma agenda. Para mudar, encerre a atual (`valid_until`, `superseded_by`) e crie uma nova. Isso preserva o histórico e prepara a v2 (remédios que mudam).
- **Ocorrência única por `(schedule_id, local_date)`.** Uma agenda = um horário por dia.
- Toda escrita vinda do celular é idempotente.

## Diagrama

```mermaid
erDiagram
    profiles ||--o{ elder_members : participa
    elders ||--o{ elder_members : tem
    elders ||--o{ devices : usa
    elders ||--o{ schedules : tem
    schedules ||--o{ occurrences : gera
    elders ||--o{ pauses : tem
    occurrences ||--o{ reactions : recebe
    occurrences ||--o{ alerts : dispara
    elders ||--o{ alerts : sobre
    devices ||--o{ device_events : registra
    elders ||--o{ consents : registra
    elders ||--o{ pairing_codes : gera
```

## DDL de referência

```sql
-- Familiares (id = auth.users.id do Supabase)
create table profiles (
  id            uuid primary key,
  display_name  text not null,
  phone         text,
  push_token    text,
  created_at    timestamptz not null default now()
);

create table elders (
  id                   uuid primary key default gen_random_uuid(),
  display_name         text not null,
  timezone             text not null default 'America/Sao_Paulo',
  retry_interval_min   int  not null default 10,
  max_device_retries   int  not null default 2,
  server_grace_min     int  not null default 35,
  early_window_min     int  not null default 180,
  pronoun              text check (pronoun in ('she','he')),  -- D23: 'she' (a Maria), 'he' (o João); nulo = só o nome
  created_by           uuid not null references profiles(id),
  created_at           timestamptz not null default now()
);

create table elder_members (
  elder_id        uuid not null references elders(id) on delete cascade,
  user_id         uuid not null references profiles(id) on delete cascade,
  role            text not null check (role in ('admin','member')),
  receives_alerts boolean not null default true,
  created_at      timestamptz not null default now(),
  primary key (elder_id, user_id)
);

create table devices (
  id            uuid primary key default gen_random_uuid(),
  elder_id      uuid not null references elders(id) on delete cascade,
  platform      text not null check (platform in ('android','ios')),
  model         text,
  os_version    text,
  app_version   text,
  push_token    text,
  token_hash    text not null unique,          -- hash do token do dispositivo
  last_seen_at  timestamptz,
  last_health   jsonb not null default '{}',   -- último heartbeat (permissões, bateria)
  paired_at     timestamptz not null default now(),
  revoked_at    timestamptz
);
-- no máximo 1 dispositivo ativo por idoso
create unique index devices_one_active_per_elder on devices(elder_id) where revoked_at is null;

create table pairing_codes (
  code              text primary key,          -- 6 dígitos
  elder_id          uuid not null references elders(id) on delete cascade,
  created_by        uuid not null references profiles(id),
  expires_at        timestamptz not null,
  used_at           timestamptz,
  used_by_device_id uuid references devices(id)
);

create table schedules (
  id            uuid primary key default gen_random_uuid(),
  elder_id      uuid not null references elders(id) on delete cascade,
  kind          text not null check (kind in ('checkin')),   -- v2: 'medication'; v3: 'appointment'
  title         text not null default 'Bom dia',
  local_time    time not null,
  days_of_week  smallint[] not null default '{0,1,2,3,4,5,6}', -- 0 = domingo
  valid_from    date not null,
  valid_until   date,                                        -- null = sem fim
  payload       jsonb not null default '{}',                 -- v2: remédio, dose etc.
  superseded_by uuid references schedules(id),
  created_by        uuid references profiles(id),            -- familiar; na v1 quem cria a agenda é o celular (D21)
  created_by_device uuid references devices(id),             -- celular do idoso: quem escolhe a hora (D21)
  created_at    timestamptz not null default now(),
  constraint schedules_created_by_one check (                -- exatamente um dos dois
    (created_by is not null and created_by_device is null)
    or (created_by is null and created_by_device is not null))
);

create table occurrences (
  id               uuid primary key default gen_random_uuid(),
  schedule_id      uuid not null references schedules(id) on delete cascade,
  elder_id         uuid not null references elders(id) on delete cascade,
  local_date       date not null,
  due_at           timestamptz not null,
  deadline_at      timestamptz not null,
  status           text not null default 'pending'
                   check (status in ('pending','answered_ok','answered_not_ok','no_answer','skipped','cancelled')),
  answered_at      timestamptz,        -- relógio do celular
  received_at      timestamptz,        -- relógio do servidor
  answer_source    text check (answer_source in ('alarm','early','app')),
  device_attempts  int not null default 0,
  escalated_at     timestamptz,
  late_answer_at   timestamptz,
  acknowledged_by  uuid references profiles(id),
  acknowledged_at  timestamptz,
  created_at       timestamptz not null default now(),
  unique (schedule_id, local_date)
);
create index occurrences_pending_deadline on occurrences(deadline_at) where status = 'pending';
create index occurrences_elder_date on occurrences(elder_id, local_date desc);

create table pauses (
  id                 uuid primary key default gen_random_uuid(),
  elder_id           uuid not null references elders(id) on delete cascade,
  starts_at          timestamptz not null,
  ends_at            timestamptz not null,
  reason             text,
  created_by_user    uuid references profiles(id),
  created_by_device  uuid references devices(id),
  cancelled_at       timestamptz,
  created_at         timestamptz not null default now(),
  check (ends_at > starts_at)
);

create table reactions (
  id             uuid primary key default gen_random_uuid(),
  occurrence_id  uuid references occurrences(id) on delete cascade, -- null = reação "solta"
  elder_id       uuid not null references elders(id) on delete cascade,
  from_user_id   uuid not null references profiles(id),
  emoji          text not null,
  message        text check (char_length(message) <= 80),
  seen_at        timestamptz,
  created_at     timestamptz not null default now()
);

create table alerts (
  id                 uuid primary key default gen_random_uuid(),
  elder_id           uuid not null references elders(id) on delete cascade,
  occurrence_id      uuid references occurrences(id) on delete cascade,
  type               text not null check (type in
                     ('not_ok','no_answer','late_answer','permission_lost','device_silent','acknowledged',
                      'ok','device_ready','wake_time_set','elder_left')),
  recipient_user_id  uuid not null references profiles(id),
  channel            text not null default 'push' check (channel in ('push','whatsapp')),
  payload            jsonb not null default '{}',
  sent_at            timestamptz,
  attempts           int not null default 0,
  last_error         text,
  opened_at          timestamptz,
  created_at         timestamptz not null default now(),
  unique (occurrence_id, type, recipient_user_id)   -- evita alerta duplicado da mesma ocorrência
);
create index alerts_unsent on alerts(created_at) where sent_at is null;

create table device_events (
  id             bigserial primary key,
  device_id      uuid not null references devices(id) on delete cascade,
  occurrence_id  uuid references occurrences(id) on delete set null,
  client_event_id uuid not null,                 -- gerado no celular (idempotência)
  type           text not null,                  -- ver catálogo abaixo
  payload        jsonb not null default '{}',
  device_time    timestamptz,
  received_at    timestamptz not null default now(),
  unique (device_id, client_event_id)
);

create table consents (
  id             uuid primary key default gen_random_uuid(),
  elder_id       uuid not null references elders(id) on delete cascade,
  device_id      uuid not null references devices(id),
  terms_version  text not null,
  text_hash      text not null,                  -- hash do texto exibido
  accepted_at    timestamptz not null,
  created_at     timestamptz not null default now()
);
```

## Catálogo de `device_events.type`

| Tipo | Quando |
|---|---|
| `alarm_fired` | alarme disparou (com número da tentativa) |
| `response_screen_shown` | tela de resposta apareceu (com ms desde o disparo) |
| `hold_started` / `hold_cancelled` | começou a segurar / soltou antes |
| `answer_ok` / `answer_not_ok` | resposta confirmada no celular |
| `alarm_dismissed_no_answer` | saiu sem responder |
| `retry_scheduled` | nova tentativa agendada |
| `schedule_synced` | agenda sincronizada |
| `permission_changed` | permissão mudou |
| `boot_rescheduled` | alarmes reagendados após reinício |

## Regras de negócio no banco/serviço

1. `deadline_at = due_at + elders.server_grace_min`.
2. Resposta do idoso (D17, D18): nunca é recusada (só agenda de outro idoso → 404). Ocorrência `pending`, `no_answer`, `skipped` ou `cancelled` → `answered_*` (vinda de `no_answer`, também `late_answer_at`); `answered_ok` + 👎 → `answered_not_ok`; `answered_not_ok` ou 👍 sobre 👍 → nada muda (só registra o evento). Cada resposta aplicada cria um único alerta: 👎 → `not_ok`; 👍 vindo de `no_answer` → `late_answer`; demais 👍 → `ok`.
3. Materialização ignora agendas com `valid_until < local_date` ou `valid_from > local_date`, e dias fora de `days_of_week`.
4. Folga ativa no `due_at` → ocorrência `skipped`.
5. Parear um novo dispositivo revoga o anterior (`revoked_at = now()`).
6. Celular pronto (D19): dispositivo ativo com consentimento; "pronto desde" = `consents.created_at` do primeiro consentimento do dispositivo (relógio do servidor, nunca `accepted_at`). Sem celular pronto não há ocorrência nova nem com `due_at` anterior ao "pronto desde"; uma `pending` sem celular pronto no `due_at` vira `cancelled` sem alerta. O primeiro consentimento de cada dispositivo cria o alerta `device_ready` (sem `occurrence_id`, então o serviço confere se é o primeiro).
