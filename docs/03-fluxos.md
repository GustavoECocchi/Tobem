# 03 — Fluxos

## Tempos padrão (configuráveis por idoso)

| Parâmetro | Padrão | Onde vive |
|---|---|---|
| Horário do check-in | 09:00 local | `schedules.local_time` |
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
        S-->>F: (sem notificação; aparece ✅ no painel)
        I->>I: mostra "Bom dia enviado ✓" + reação da família
    else Segurou 👎
        I->>S: POST /device/answers (not_ok)
        S->>S: status=answered_not_ok
        S->>F: push URGENTE "Maria disse que não está bem" [Ligar]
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
    skipped --> cancelled: agenda trocada
    skipped --> pending: folga cancelada (prazo não vencido)
    no_answer --> answered_ok: 👍 atrasado (late_answer_at)
    no_answer --> answered_not_ok: 👎 atrasado (late_answer_at)
    answered_ok --> [*]
    answered_not_ok --> [*]
    skipped --> [*]
    cancelled --> [*]
```

Regras:
- Só o **worker** move `pending → no_answer`.
- Uma resposta que chega para uma ocorrência `no_answer` move para `answered_*`, preenche `late_answer_at` e dispara o alerta `late_answer` para a família.
- `answered_*` é final: uma segunda resposta para a mesma ocorrência é ignorada (idempotência), mas registrada em `device_events`.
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
4. Para resistir a relógio errado no celular, o servidor guarda `answered_at` (do celular) e `received_at` (do servidor); o alerta para a família usa linguagem neutra: "respondeu 👍 (recebido às 9:41)".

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
    H -- sim --> I[Checklist de permissões]
    I --> J[Treino: segurar 👍 duas vezes]
    J --> K[Sincroniza agenda e agenda o próximo alarme]
    K --> L[Familiar vê 'Tudo pronto ✅' no painel]
```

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

| Tipo | Quando | Prioridade | Texto base |
|---|---|---|---|
| `not_ok` | 👎 recebido | Urgente | "{nome} disse que não está bem. Toque para ligar." |
| `no_answer` | prazo vencido | Alta | "{nome} ainda não deu bom dia. Último sinal do celular: {hora}, bateria {n}%." |
| `late_answer` | resposta após `no_answer` | Normal | "{nome} respondeu {emoji} (recebido às {hora})." |
| `permission_lost` | heartbeat com permissão crítica desligada | Normal | "O alarme de {nome} pode não tocar: {permissão} foi desligada." |
| `device_silent` | 26 h sem sinal | Normal | "Não recebemos sinal do celular de {nome} desde {data/hora}." |
| `acknowledged` | membro assumiu | Normal | "{membro} está cuidando disso." |
