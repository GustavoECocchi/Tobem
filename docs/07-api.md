# 07 — API

Base: `/v1`. JSON. Datas em ISO 8601 UTC, exceto `local_date` (`YYYY-MM-DD`) e `local_time` (`HH:MM`).

Dois tipos de autenticação:
- **Família:** `Authorization: Bearer <JWT do Supabase>`; o backend valida e checa se o usuário é membro do idoso.
- **Dispositivo:** `Authorization: Device <device_token>`; o backend compara o hash e checa `revoked_at IS NULL`.

Toda escrita do dispositivo é **idempotente**.

## Família

| Método | Rota | Descrição |
|---|---|---|
| POST | `/family/profile` | Cria/atualiza perfil (nome, telefone) |
| PUT | `/family/push-token` | Registra token de push do familiar |
| POST | `/family/elders` | Cria idoso (+ agenda de check-in inicial, que vale hoje se o horário ainda não passou) |
| GET | `/family/elders` | Lista idosos do usuário com estado de hoje |
| GET | `/family/elders/{elder_id}` | Detalhe: horário de hoje, troca marcada, estado de hoje, saúde do dispositivo, configurações |
| PATCH | `/family/elders/{elder_id}` | Nome, fuso, tempos (só admin) |
| POST | `/family/elders/{elder_id}/pairing-codes` | Gera código de pareamento (só admin) |
| PUT | `/family/elders/{elder_id}/checkin-schedule` | Muda horário/dias (cria nova versão da agenda, que vale a partir de amanhã; D20) |
| POST | `/family/elders/{elder_id}/pauses` | Cria folga por período |
| DELETE | `/family/elders/{elder_id}/pauses/{pause_id}` | Cancela folga |
| GET | `/family/elders/{elder_id}/occurrences?from=&to=` | Histórico |
| POST | `/family/elders/{elder_id}/reactions` | Envia reação |
| GET | `/family/alerts?status=open` | Alertas do usuário |
| POST | `/family/occurrences/{occurrence_id}/acknowledge` | "Estou cuidando disso" |
| POST | `/family/elders/{elder_id}/members` | Convida membro por e-mail (só admin) |
| PATCH | `/family/elders/{elder_id}/members/{user_id}` | Liga/desliga alertas; muda papel |

### Exemplo: `POST /family/elders`

```json
// request
{ "display_name": "Maria", "timezone": "America/Sao_Paulo", "checkin_time": "09:00" }
// 201
{ "id": "…", "display_name": "Maria", "checkin_schedule_id": "…", "device": null }
```

### Exemplo: `PUT /family/elders/{id}/checkin-schedule`

```json
// request (days_of_week é opcional: padrão, todos os dias)
{ "local_time": "08:30", "days_of_week": [0,1,2,3,4,5,6] }
// 200
{ "id": "…", "local_time": "08:30", "days_of_week": [0,1,2,3,4,5,6], "valid_from": "2026-12-05" }
```

D20: a nova versão vale sempre a partir de amanhã (`valid_from`), mesmo que o novo horário ainda não tenha passado hoje e mesmo com o alarme de hoje tocando. O bom dia de hoje não muda; só a ocorrência de amanhã da versão antiga, se já existir, é cancelada. Para mudar só hoje, use a folga. Duas trocas no mesmo dia: só a última vale amanhã (D16).

### Exemplo: `GET /family/elders/{id}`

```json
{
  "id": "…",
  "display_name": "Maria",
  "checkin_time": "09:00",     // o de hoje (ou o próximo, se nenhum vale hoje)
  "days_of_week": [0,1,2,3,4,5,6],
  "scheduled_change": { "checkin_time": "08:30", "days_of_week": [0,1,2,3,4,5,6], "valid_from": "2026-12-05" },
  "today": {
    "local_date": "2026-12-04",
    "status": "answered_ok",
    "due_at": "2026-12-04T12:00:00Z",
    "answered_at": "2026-12-04T11:12:00Z",
    "source": "early"
  },
  "pause": null,
  "device": {
    "last_seen_at": "2026-12-04T11:12:03Z",
    "battery_pct": 64,
    "health": "ok",            // ok | warning | critical
    "issues": []               // ex.: ["full_screen_intent_off"]
  }
}
```

`scheduled_change` é a troca marcada: a versão mais recente da agenda quando ela só começa depois de hoje e já há uma versão valendo hoje (D20); senão `null`. A lista `GET /family/elders` traz o mesmo campo.

`today.status`: `awaiting_device` (sem celular pronto: ainda não conectou, não aceitou o termo ou foi desconectado; nada é cobrado, D19), `not_scheduled` (nenhum bom dia hoje, inclusive quando o celular ficou pronto depois do horário de hoje), `scheduled` (ocorrência ainda não criada), `pending`, `answered_ok`, `answered_not_ok`, `no_answer`, `skipped`, `cancelled`. O 👎 do dia, de qualquer versão da agenda, aparece no card mesmo sem celular pronto; sem celular pronto, `answered_ok` e `no_answer` de hoje também continuam visíveis.

## Dispositivo

| Método | Rota | Descrição |
|---|---|---|
| POST | `/device/pair` | Troca código por `device_token` (sem auth) |
| POST | `/device/consent` | Registra aceite do idoso; o 1º aceite do dispositivo deixa o celular pronto e avisa a família (`device_ready`) |
| GET | `/device/schedule` | Agendas que valem hoje e a que começa amanhã (D20), folgas e parâmetros (com `ETag`) |
| POST | `/device/answers` | Envia resposta 👍/👎 |
| POST | `/device/pauses` | Idoso ativa folga do dia |
| POST | `/device/events` | Lote de eventos |
| POST | `/device/heartbeat` | Saúde do dispositivo |
| GET | `/device/reactions/latest` | Última reação para mostrar |
| POST | `/device/reactions/{id}/seen` | Marca reação como vista |

### `POST /device/pair`

```json
// request
{ "code": "482913", "platform": "android", "model": "SM-A145M", "os_version": "14", "app_version": "0.1.0", "push_token": "ExponentPushToken[…]" }
// 200
{ "device_id": "…", "device_token": "…(mostrado uma única vez)…", "elder": { "id": "…", "display_name": "Maria" }, "consent_required": true, "terms_version": "2026-12-01" }
// 400 código inválido/expirado/usado
```

### `GET /device/schedule`

```json
{
  "elder": { "display_name": "Maria", "timezone": "America/Sao_Paulo" },
  "params": { "retry_interval_min": 10, "max_device_retries": 2, "early_window_min": 180 },
  "schedules": [
    // a versão de hoje (encerrada hoje por uma troca) e a que começa amanhã (D20)
    { "id": "…", "kind": "checkin", "title": "Bom dia", "local_time": "09:00",
      "days_of_week": [0,1,2,3,4,5,6], "valid_from": "2026-12-01", "valid_until": "2026-12-04" },
    { "id": "…", "kind": "checkin", "title": "Bom dia", "local_time": "08:30",
      "days_of_week": [0,1,2,3,4,5,6], "valid_from": "2026-12-05", "valid_until": null }
  ],
  "pauses": [ { "id": "…", "starts_at": "…", "ends_at": "…" } ],
  "answered": [ { "schedule_id": "…", "local_date": "2026-12-04", "status": "answered_ok" } ]
}
```

`schedules` traz as versões que valem hoje e, quando há troca marcada, a versão que começa depois de hoje (no máximo uma, a mais recente), para o celular agendar também o alarme de amanhã. Versões que nunca valeram (substituídas antes de começar, D16) não vêm. Sem nenhuma versão valendo hoje (1ª agenda criada depois do horário), vem só a que começa amanhã.

O campo `answered` deixa o celular cancelar alarmes já respondidos (ex.: resposta dada em outro momento); só considera hoje.

### `POST /device/answers`

```json
// request
{ "client_event_id": "uuid-gerado-no-celular", "schedule_id": "…", "local_date": "2026-12-04",
  "answer": "ok", "answered_at": "2026-12-04T12:00:41Z", "source": "alarm", "attempt": 1 }
// 200
{ "occurrence_id": "…", "status": "answered_ok", "late": false,
  "latest_reaction": { "emoji": "❤️", "message": "Bom dia, mãe!", "from": "Ana" } }
```

- Se a ocorrência ainda não existir (worker atrasado), o serviço **cria** a ocorrência na hora (mesma regra de materialização) e aplica a resposta.
- Nenhuma resposta é recusada (D17): só a agenda de outro idoso dá 404. A agenda pode já não valer no dia; a resposta cria a ocorrência se preciso e é aplicada. O pior estado vence: 👎 depois de 👍 vira `answered_not_ok`; depois de `answered_not_ok` nada muda.
- Toda resposta aplicada avisa a família (D18): `answer = "not_ok"` → alerta `not_ok` imediatamente (de qualquer estado); 👍 vindo de `no_answer` → `late_answer`; os demais 👍 → `ok`.

### `POST /device/heartbeat`

```json
{
  "app_version": "0.1.0",
  "os_version": "14",
  "battery_pct": 64,
  "charging": false,
  "permissions": {
    "notifications": "granted",
    "exact_alarm": "granted",
    "full_screen_intent": "denied",
    "battery_optimization_ignored": false
  },
  "next_alarm_at": "2026-12-05T12:00:00Z",
  "pending_queue_size": 0
}
```

O servidor compara com o `last_health` anterior; se uma permissão crítica passou de `granted` para outra coisa → alerta `permission_lost`. Se `next_alarm_at` for nulo com agenda ativa → `issues: ["no_alarm_scheduled"]`.

## Push de sincronização (servidor → celular do idoso)

Mensagem de dados (sem notificação visível): `{ "type": "schedule_changed" }` → o app chama `GET /device/schedule` e reagenda o próximo alarme. Enviado quando a família muda horário, cria/cancela folga ou envia reação (`{ "type": "reaction" }`).

## Erros

```json
{ "error": { "code": "pairing_code_expired", "message": "Código expirado. Peça um novo ao familiar." } }
```

Códigos: `unauthorized`, `forbidden`, `not_found`, `pairing_code_invalid`, `pairing_code_expired`, `pairing_code_used`, `device_revoked`, `consent_required`, `validation_error`.
