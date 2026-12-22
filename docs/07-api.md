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
| POST | `/family/elders` | Cria idoso (nome e fuso; sem agenda: a hora é o idoso quem escolhe, D21) |
| GET | `/family/elders` | Lista idosos do usuário com estado de hoje |
| GET | `/family/elders/{elder_id}` | Detalhe: horário de hoje, troca marcada, estado de hoje, saúde do dispositivo, configurações |
| PATCH | `/family/elders/{elder_id}` | Nome, fuso, tempos (só admin) |
| POST | `/family/elders/{elder_id}/pairing-codes` | Gera código de pareamento (só admin) |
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
{ "display_name": "Maria", "timezone": "America/Sao_Paulo" }
// 201
{ "id": "…", "display_name": "Maria", "device": null }
```

O idoso nasce sem agenda: a família não escolhe nem muda o horário (D21). Quem cria e muda a agenda é o celular do idoso (`PUT /device/checkin-schedule`).

### Exemplo: `GET /family/elders/{id}`

```json
{
  "id": "…",
  "display_name": "Maria",
  "pronoun": "she",            // she | he | null (só o nome, D23)
  "checkin_time": "09:00",     // o de hoje (ou o próximo, se nenhum vale hoje); null até o idoso escolher a hora
  "days_of_week": [0,1,2,3,4,5,6],  // [] até o idoso escolher a hora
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

`scheduled_change` é a troca marcada: a versão mais recente da agenda quando ela só começa depois de hoje, já há uma versão valendo hoje (D20) e ela muda o horário ou os dias (voltar ao mesmo horário no mesmo dia não é uma troca); senão `null`. Antes de o idoso escolher a hora, o painel traz `checkin_time: null`, `days_of_week: []` e `scheduled_change: null`, e `today.status` é `awaiting_device` (sem celular pronto) ou `not_scheduled` (celular pronto). A lista `GET /family/elders` traz o mesmo campo.

`today.status`: `awaiting_device` (sem celular pronto: ainda não conectou, não aceitou o termo ou foi desconectado; nada é cobrado, D19), `not_scheduled` (nenhum bom dia hoje, inclusive quando o celular ficou pronto depois do horário de hoje), `scheduled` (ocorrência ainda não criada), `pending`, `answered_ok`, `answered_not_ok`, `no_answer`, `skipped`, `cancelled`. O 👎 do dia, de qualquer versão da agenda, aparece no card mesmo sem celular pronto; sem celular pronto, `answered_ok` e `no_answer` de hoje também continuam visíveis.

## Dispositivo

| Método | Rota | Descrição |
|---|---|---|
| POST | `/device/pair` | Troca código por `device_token` (sem auth) |
| POST | `/device/consent` | Registra aceite do idoso; o 1º aceite do dispositivo deixa o celular pronto e avisa a família (`device_ready`) |
| POST | `/device/leave` | O idoso diz não ao termo ou para de usar (D38); desconecta o celular e avisa a família; não exige consentimento |
| GET | `/device/schedule` | Agendas que valem hoje e a que começa amanhã (D20), folgas e parâmetros (com `ETag`); `schedules` vazio até o idoso escolher a hora |
| PUT | `/device/checkin-schedule` | O idoso escolhe ou muda a hora em que acorda (D21); exige consentimento; idempotente |
| PATCH | `/device/elder` | O idoso escolhe como a família se refere a ele nos avisos (D23); exige consentimento |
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
{ "device_id": "…", "device_token": "…(mostrado uma única vez)…", "elder": { "id": "…", "display_name": "Maria" }, "family_names": ["Ana", "João"], "consent_required": true, "terms_version": "2026-12-21" }
// 400 código inválido/expirado/usado
```

`family_names` traz todos os membros da família, também os que não recebem alertas, porque todos veem o painel (D37): admin primeiro, depois por entrada na família e, no empate, pelo nome.

### `POST /device/leave`

Sem corpo, responde 204. Revoga o celular e cria o alerta `elder_left` para a família: variante `declined` se o termo nunca foi aceito, `stopped` se foi. Não exige consentimento. Agenda, histórico, consentimentos e reações ficam como estão; para voltar, um código novo.

Pedidos simultâneos geram um só aviso. Repetir depois de concluído dá **401 `device_revoked`**, porque o token já não vale: o app trata isso como "já saiu".

### `PUT /device/checkin-schedule`

```json
// request (days_of_week é opcional: padrão, todos os dias; o app da v1 não manda)
{ "local_time": "07:30" }
// 200
{ "id": "…", "local_time": "07:30", "days_of_week": [0,1,2,3,4,5,6], "valid_from": "2026-12-05", "changed": true, "today_time": null }
// correção no mesmo dia: 20h já valia hoje e o idoso escolhe 21h
{ "id": "…", "local_time": "21:00", "days_of_week": [0,1,2,3,4,5,6], "valid_from": "2026-12-05", "changed": true, "today_time": "20:00" }
```

Cria uma nova versão da agenda (`created_by_device` = o dispositivo) e avisa a família com `wake_time_set`. **Idempotente:** se a versão mais recente já tem o mesmo `local_time` e os mesmos dias, não cria versão nem alerta e responde 200 com a versão existente e `changed: false`; repetir a mesma requisição nunca duplica nada. Sem consentimento: 403 `consent_required`; dias fora de 0 a 6 ou hora inválida: 422.

`valid_from`: enquanto nenhuma versão vale hoje (a primeira hora e as correções dela antes do primeiro bom dia, D24), a hora vale **hoje** se ainda não passou e hoje está nos dias escolhidos; senão, amanhã. D20: toda troca vale sempre a partir de amanhã, mesmo que o novo horário ainda não tenha passado hoje e mesmo com o alarme de hoje tocando. O bom dia de hoje não muda; só a ocorrência de amanhã da versão antiga, se já existir, é cancelada. Para mudar só hoje, use a folga. Duas trocas no mesmo dia: só a última vale amanhã (D16).

`today_time` é a hora do bom dia de **hoje**, no dia do idoso, já contando esta mudança, ou `null` se hoje não há (D41). Vem também na repetição. É o que o app usa para dizer quando a hora começa, sem calcular datas.

### `PATCH /device/elder`

```json
// request: "she" (a Maria), "he" (o João) ou null (só o nome). Obrigatório; outro valor é 422
{ "pronoun": "she" }
// 200
{ "pronoun": "she" }
```

É a primeira pergunta do questionário (RF-09), antes da hora, para o aviso `wake_time_set` já sair com o artigo certo. Repetir é inofensivo. Vale para os avisos criados depois; os já criados não mudam.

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
  "answered": [ { "schedule_id": "…", "local_date": "2026-12-04", "status": "answered_ok" } ],
  "family": [ { "name": "Ana", "phone": "+55 11 98888-0000", "receives_alerts": true } ]
}
```

`schedules` fica vazio (`[]`) enquanto o idoso não escolheu a hora: é por aí que o app sabe que precisa fazer a pergunta (RF-09). Depois, traz as versões que valem hoje e, quando há troca marcada, a versão que começa depois de hoje (no máximo uma, a mais recente), para o celular agendar também o alarme de amanhã. Versões que nunca valeram (substituídas antes de começar, D16) não vêm. Sem nenhuma versão valendo hoje (1ª agenda criada depois do horário), vem só a que começa amanhã.

`family` traz todos os membros, na ordem do `family_names` (D37), com o telefone (`null` se não houver) e se recebem alertas, para o celular mostrar quem foi avisado e permitir ligar sem internet (D43). Entra no `ETag`.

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

Mensagem de dados (sem notificação visível): `{ "type": "schedule_changed" }` → o app chama `GET /device/schedule` e reagenda o próximo alarme. Enviado quando a família cria/cancela folga ou envia reação (`{ "type": "reaction" }`).

## Erros

```json
{ "error": { "code": "pairing_code_expired", "message": "Código expirado. Peça um novo ao familiar." } }
```

Códigos: `unauthorized`, `forbidden`, `not_found`, `pairing_code_invalid`, `pairing_code_expired`, `pairing_code_used`, `device_revoked`, `consent_required`, `validation_error`.
