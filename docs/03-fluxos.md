# 03 — Fluxos

## Tempos padrão (configuráveis por idoso)

| Parâmetro | Padrão | Onde vive |
|---|---|---|
| Horário do check-in | a hora em que o idoso acorda, escolhida por ele (D21); sem padrão | `schedules.local_time` |
| Intervalo entre tentativas no celular | 10 min | `elders.retry_interval_min` |
| Tentativas extras no celular | 2 | `elders.max_device_retries` |
| Prazo do servidor (horário + X) | 35 min | `elders.server_grace_min` |
| Janela de resposta antecipada | 180 min antes | `elders.early_window_min` |
| Celular "em silêncio" | 26 h sem sinal | constante do worker |

> O prazo do servidor (35 min) é maior que o fim da última tentativa no celular (20 min) para dar tempo de a resposta sincronizar.

## Fluxo diário (caminho feliz e alternativas)

```mermaid
sequenceDiagram
    participant W as Worker (servidor)
    participant S as API (servidor)
    participant I as Celular do idoso
    participant F as Celular do familiar

    W->>W: materializa ocorrência de hoje (status=pending)
    Note over I: alarme local agendado via setAlarmClock
    I->>I: 09:00 alarme toca em tela cheia
    alt Segurou 👍
        I->>S: POST /device/answers (ok)
        S->>S: status=answered_ok
        S-->>F: push "Maria deu bom dia 👍. Às 09:02." (canal "avisos") e ✅ no painel
        I->>I: mostra "Bom dia enviado ✓" + reação da família
    else Segurou 👎
        I->>S: POST /device/answers (not_ok)
        S->>S: status=answered_not_ok
        S->>F: push URGENTE "Maria disse que não está bem" [Ligar] (canal "alertas")
        I->>I: mostra "Avisamos Ana e João" [Ligar Ana] [Ligar 192]
    else Fechou/ignorou sem responder
        I->>I: reagenda alarme +10 min (até 2x)
        I->>S: POST /device/events (alarm_dismissed_no_answer)
    end
    W->>W: 09:35 prazo vencido e status ainda pending?
    W->>S: status=no_answer
    S->>F: push "Maria não respondeu o bom dia. Último sinal do celular: 08:12, bateria 64%"
```

## Máquina de estados da ocorrência

```mermaid
stateDiagram-v2
    [*] --> pending: worker materializa
    [*] --> skipped: dia em folga
    pending --> answered_ok: 👍 (no prazo)
    pending --> answered_not_ok: 👎 (no prazo)
    pending --> no_answer: prazo vencido (worker)
    pending --> skipped: folga ativada depois
    pending --> cancelled: agenda trocada ou removida
    pending --> cancelled: sem celular pronto no horário
    skipped --> cancelled: agenda trocada
    skipped --> pending: folga cancelada (prazo não vencido)
    skipped --> answered_ok: 👍 em dia de folga
    skipped --> answered_not_ok: 👎 em dia de folga
    cancelled --> answered_ok: 👍 de agenda trocada
    cancelled --> answered_not_ok: 👎 de agenda trocada
    no_answer --> answered_ok: 👍 atrasado (late_answer_at)
    no_answer --> answered_not_ok: 👎 atrasado (late_answer_at)
    answered_ok --> answered_not_ok: 👎 depois do 👍
    answered_not_ok --> [*]
```

Só `answered_not_ok` é final. Os demais estados (`answered_ok`, `skipped`, `cancelled`, `no_answer`) ficam como estão quando o dia passa sem nova resposta.

Regras:
- Só o **worker** move `pending → no_answer`.
- **Nenhuma resposta do idoso é recusada (D17).** Só a agenda de outro idoso dá 404. A agenda pode já não valer no dia (ex.: o celular com uma agenda desatualizada): a ocorrência é criada se preciso e respondida na mesma transação.
- Resposta a uma ocorrência `pending`, `no_answer`, `skipped` ou `cancelled` move para `answered_*`; vinda de `no_answer`, também preenche `late_answer_at`.
- **O pior estado vence.** 👎 depois de 👍 (novo `client_event_id`) vira `answered_not_ok` e avisa. Qualquer resposta depois de `answered_not_ok`, e 👍 depois de 👍, não muda nada nem cria alerta; o evento é registrado em `device_events`. O mesmo `client_event_id` é sempre idempotente.
- **Toda resposta aplicada avisa a família (D18), com um único alerta:** 👎 de qualquer estado → `not_ok` (vindo de `no_answer`, não gera `late_answer` junto); 👍 vindo de `no_answer` → `late_answer`; 👍 dos demais estados → `ok`.
- **Sem celular pronto, ninguém é cobrado (D19).** O worker não cria ocorrência sem celular pronto nem com `due_at` anterior ao "pronto desde"; e uma ocorrência `pending` que não tinha celular pronto no `due_at` (celular revogado ou trocado depois do horário) vira `cancelled` no prazo, sem alerta.
- **A troca de horário ou de dias vale a partir do dia seguinte (D20).** O bom dia de hoje não muda, nem com o alarme tocando: a ocorrência de hoje não é tocada, e só a de amanhã da versão antiga, se o worker já a criou, é cancelada. Para mudar só hoje, a folga, que vale na hora. Enquanto nenhuma versão vale hoje (nenhum bom dia começou), a hora escolhida pelo idoso, a primeira ou uma correção dela, vale hoje se o horário ainda não passou (D21, D24). O celular recebe a versão de hoje e a de amanhã em `GET /device/schedule`, e o painel mostra o horário de hoje e a troca marcada (`scheduled_change`).
- O reconhecimento ("Estou cuidando disso") não muda o status; preenche `acknowledged_by/at`.

## Identidade da ocorrência (importante)

Cada ocorrência é identificada por **`(schedule_id, local_date)`**. O celular e o servidor calculam o mesmo `due_at` a partir de `local_date + schedule.local_time + elder.timezone`, usando a mesma função (`packages/shared`). Uma agenda = um horário por dia. Para dois horários no dia, crie duas agendas.

## Resposta antecipada

1. A tela inicial do idoso mostra "Dar bom dia" quando `agora ≥ due_at − early_window_min` e a ocorrência de hoje ainda não foi respondida.
2. Ao segurar 👍/👎: envia a resposta com `source=early` e **cancela o alarme local** daquele dia.
3. Se a resposta não sincronizar antes do horário, o alarme local já foi cancelado; a fila reenvia, e o servidor aceita respostas com `answered_at` antes do prazo.

## Modo folga

- Idoso: botão "Hoje estou com a família / viajando" → cria pausa até 23:59 local, cancela o alarme do dia.
- Familiar: pausa por período (data/hora início e fim).
- O worker materializa ocorrências de dias pausados como `skipped`. Ativar a folga com uma ocorrência `pending` muda para `skipped`.
- O painel da família mostra 🟡 "Em folga até ...".

## Sem internet no celular do idoso

1. A resposta vai para a fila local (persistida) com `answered_at` do relógio do celular.
2. O app tenta reenviar ao recuperar a conexão (e por trabalho periódico).
3. Se o servidor já marcou `no_answer`, aplica a regra de resposta atrasada (RF-24).
4. Para resistir a relógio errado no celular, o servidor guarda `answered_at` (do celular) e `received_at` (do servidor); o alerta para a família usa a hora do servidor (`received_at`, no fuso do idoso), nunca a do celular: "respondeu 👍. Recebido às 9:41."

## Pareamento e instalação

```mermaid
flowchart TD
    A[Familiar cria o idoso no app] --> B[Gera código de 6 dígitos / QR]
    B --> C[No celular do idoso: 'Este celular é de quem vai receber o bom dia']
    C --> D[Digita/lê o código]
    D --> E{Código válido?}
    E -- não --> D
    E -- sim --> F[Recebe device_token, guarda no SecureStore]
    F --> G[Tela de consentimento do idoso]
    G --> H{Aceitou?}
    H -- não --> X[Explica que sem aceite não funciona; volta]
    H -- sim --> Q[Questionário: como a família se refere ao idoso e a hora em que ele acorda - RF-09]
    Q --> I[Checklist de permissões]
    I --> J[Treino: segurar 👍 duas vezes]
    J --> K[Sincroniza agenda e agenda o próximo alarme]
    K --> L[Familiar vê 'Tudo pronto ✅' no painel]
```

**Celular pronto (D19).** O aceite do termo é o que deixa o celular pronto: "pronto desde" é o horário do servidor em que o primeiro aceite chegou. Nesse momento a família recebe o aviso `device_ready` ("O celular de Maria está pronto ✅"), uma vez por dispositivo. O corpo depende de o idoso já ter agenda, decidido nesse primeiro aceite e guardado no `payload`: sem agenda (o caso comum), "Falta escolher a hora em que Maria acorda."; com agenda (celular trocado), "O bom dia começa no próximo horário." Até lá o painel mostra `awaiting_device` e nada é cobrado. Se o celular ficar pronto depois do horário de hoje, o primeiro bom dia é o de amanhã.

**Questionário (RF-09, D21, D23).** Logo depois do termo, o celular pergunta ao idoso como a família se refere a ele (`PATCH /device/elder`, primeiro, para o aviso seguinte já sair com o artigo certo) e a que horas ele acorda (`PUT /device/checkin-schedule`). Antes da resposta o idoso não tem agenda: o painel mostra `checkin_time: null`, o `GET /device/schedule` devolve `schedules: []` (é por aí que o app sabe que precisa perguntar) e nada é cobrado. A primeira hora, e as correções dela antes do primeiro bom dia, valem hoje se ainda não passaram (D24); depois, as trocas seguem a D20. Repetir a mesma hora não muda nada nem avisa de novo.

São três telas (D41). **Pronome:** "Ela", "Ele" e "Só o meu nome: {nome}", nenhum pré-escolhido. **Hora:** começa em 7h, com o período ("da manhã"), e muda por quatro botões (1 hora e 15 minutos, antes e depois). **Confirmação:** "Anotado: você acorda às 7h30.", com "Continuar" e "Mudar a hora", e uma das frases, pelo `today_time`:

- a hora escolhida: "O bom dia começa hoje."
- `null`: "O bom dia começa amanhã."
- outra hora: "Hoje o bom dia ainda é às 20h. A nova hora vale a partir de amanhã."

## Verificação diária do dispositivo

```mermaid
flowchart LR
    A[WorkManager periódico + cada alarme + abrir o app] --> B[Coleta permissões, bateria, versões]
    B --> C[POST /device/heartbeat]
    C --> D{Mudou algo crítico?}
    D -- permissão caiu --> E[Alerta permission_lost para a família]
    D -- não --> F[Atualiza last_seen_at]
    G[Worker a cada minuto] --> H{last_seen_at > 26h?}
    H -- sim --> I[Alerta device_silent, no máx. 1/dia]
```

## Alertas para a família (catálogo)

Canais do Android (D18): **alertas** (prioridade alta) para `not_ok`, `no_answer`, `device_silent`, `permission_lost` e `elder_left`; **avisos** (prioridade normal) para os demais. Assim o familiar pode silenciar os avisos sem perder os alertas.

| Tipo | Quando | Canal | Texto base |
|---|---|---|---|
| `not_ok` | 👎 aplicado, de qualquer estado | alertas | "{nome} disse que não está bem. Toque para ligar." |
| `no_answer` | prazo vencido | alertas | "{nome} ainda não deu bom dia. Último sinal do celular: {hora}, bateria {n}%." |
| `ok` | 👍 vindo de `pending`, `skipped` ou `cancelled` | avisos | "{nome} deu bom dia 👍. Às {hora}." (hora de recebimento no servidor, no fuso do idoso) |
| `late_answer` | 👍 vindo de `no_answer` | avisos | "{nome} respondeu 👍. Recebido às {hora}. O bom dia chegou com atraso." |
| `permission_lost` | heartbeat com permissão crítica desligada | alertas | "O alarme de {nome} pode não tocar: {permissão} foi desligada." |
| `device_silent` | 26 h sem sinal | alertas | "Não recebemos sinal do celular de {nome} desde {data/hora}." |
| `device_ready` | 1º consentimento de um dispositivo | avisos | "O celular de {nome} está pronto ✅." Corpo sem agenda: "Falta escolher a hora em que {referência} acorda."; com agenda (celular trocado): "O bom dia começa no próximo horário." |
| `wake_time_set` | o idoso escolheu ou mudou a hora em que acorda (D21). `first_today`/`first_tomorrow`: ainda não há bom dia hoje (a primeira hora ou uma correção dela, D24); `change`: já há bom dia hoje | avisos | `first_today`: "Hoje {referência} vai acordar às 7h30. É o primeiro bom dia com o Tobem." · `first_tomorrow`: "Amanhã {referência} vai acordar às 7h30. É o primeiro bom dia com o Tobem." · `change`: "A partir de amanhã, {referência} vai acordar às 7h30. O bom dia de hoje não muda." |
| `elder_left` | o idoso disse não ao termo ou parou de usar (D38); o celular é desconectado | alertas | `declined` (nunca aceitou o termo): "{nome} preferiu não usar o Tobem. O bom dia não vai começar. Se um dia mudar de ideia, é só gerar um código novo." · `stopped`: "{nome} parou de usar o Tobem. O bom dia não toca mais, e o Tobem deixa de avisar a família. Para voltar, é só gerar um código novo." |
| `acknowledged` | membro assumiu | avisos | "{membro} está cuidando disso." |

**Como o aviso se refere ao idoso (D23).** `{referência}` é "a Maria" (`elders.pronoun = she`), "o João" (`he`) ou só "Maria" (nulo, o padrão): o artigo depende do gênero e o app nunca o deduz pelo nome, só vale o que o idoso escolheu. Cada alerta guarda o pronome do momento em que nasceu, então uma escolha nova vale só para os avisos criados depois. A hora nos avisos novos é falada: "7h", "7h30", "0h05", "12h" (os avisos antigos mantêm "9:02"). O corpo do `not_ok` usa o pronome: "Ligue agora para saber como ela está." (`she`), "…como ele está." (`he`) ou "…como Maria está." (nulo). Os outros avisos continuam só com o nome, sem artigo ("Maria deu bom dia 👍").
