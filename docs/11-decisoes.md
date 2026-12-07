# 11 — Registro de decisões

Formato: decisão, motivo, alternativas descartadas. Acrescente novas decisões no fim; não apague as antigas (marque como substituídas).

| # | Decisão | Motivo | Descartado | Status |
|---|---|---|---|---|
| D01 | O produto vende tranquilidade ("bom dia"), não monitoramento de saúde | É a dor real do familiar; evita prometer o que o app não faz e evita exigências regulatórias | "Monitorar o estado de saúde" | ✅ decidido |
| D02 | Começar só pelo Android | Experiência completa com 1 passo; público idoso usa muito Android; publicar é mais barato | Lançar iOS e Android juntos | ✅ decidido |
| D03 | Responder **segurando** o botão (~1 s), igual para 👍 e 👎 | Evita resposta acidental nos dois sentidos; um único gesto para aprender | Toque simples; deslizar para o 👎 | ✅ decidido |
| D04 | Nunca travar o celular; o sistema insiste e, sem resposta, alerta | Segurança (o idoso precisa do celular livre numa emergência), autonomia, política das lojas | Bloquear o celular até responder (modo quiosque, acessibilidade) | ✅ decidido |
| D05 | O servidor é a fonte da verdade; alerta por ausência de resposta | O celular falha de muitas formas sem avisar | Celular avisar a família quando falhar | ✅ decidido |
| D06 | v1 = só check-in; remédios na v2; exames na v3; mesmo alarme para tudo | Validar o hábito antes de ampliar; remédio traz dado sensível | Lançar com agenda de remédios | ✅ decidido |
| D07 | Verificação diária de permissões e sinal do celular, com alerta à família | Permissões caem sem ninguém perceber; diferencia "não respondeu" de "celular desligado" | Confiar na configuração inicial | ✅ decidido |
| D08 | Reciprocidade: o idoso recebe reação da família após o 👍 | Transformar obrigação em ritual afetivo | Check-in de mão única | ✅ decidido |
| D09 | Um app com dois perfis (Idoso / Família) | Uma só publicação na loja; código compartilhado | Dois apps separados | 🟡 proposto: confirmar |
| D10 | O idoso não tem login; o celular é pareado por código do familiar | Zero senha para o idoso | Conta própria para o idoso | 🟡 proposto: confirmar |
| D11 | Alerta para a família por push na v1; WhatsApp (API oficial) na v1.1 | Simplicidade e custo zero na v1; o familiar tem o app | WhatsApp desde a v1; APIs não oficiais (risco de banimento do número) | 🟡 proposto: confirmar |
| D12 | Agenda versionada (nunca editar horário; encerrar e criar nova) | Histórico confiável; prepara a v2 (remédios que mudam) | `UPDATE` direto na agenda | 🟡 proposto: confirmar |
| D13 | Ocorrência identificada por `(schedule_id, local_date)`; uma agenda = um horário por dia | Celular e servidor calculam a mesma chave, inclusive offline | Identificar por `due_at` | 🟡 proposto: confirmar |
| D14 | Banco acessado só pelo backend FastAPI | Superfície de segurança menor; regras de negócio num lugar só | App acessando o Supabase direto com RLS | 🟡 proposto: confirmar |
| D15 | Nome do produto: **Tobem** (lê-se "tô bem") | Pronunciável e fácil de escrever em português; é a frase que o idoso diria; evita "fell" (queda em inglês) | Fellk / "fell ok" | 🟡 proposto: confirmar após checar loja, domínio, @ e INPI |
| D16 | Quando a família troca o horário, prevalece sempre o último horário definido. Versão da agenda substituída antes de começar fica com `valid_until = (novo valid_from) − 1 dia`, ou seja, `valid_until < valid_from` (intervalo vazio: nunca valeu); toda versão que ainda valeria a partir do novo `valid_from` é encerrada assim, e só a mais recente tem `superseded_by IS NULL` | Garante no máximo uma agenda por idoso em qualquer data sem apagar nem editar versões (D12): o histórico mostra que a versão existiu e nunca foi cobrada | Apagar a versão que nunca começou (perde histórico, viola D12); `valid_until = valid_from` (a versão valeria um dia); deixar duas versões ativas | ✅ decidido |
