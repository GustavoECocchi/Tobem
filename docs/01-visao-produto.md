# 01 — Visão do produto

## O problema

Filhos adultos (35–55 anos) com pai ou mãe morando sozinho vivem uma preocupação de fundo: *"será que está tudo bem?"*. Uma mensagem de bom dia ou uma ligação atendida já alivia, mas depende de alguém lembrar, ter tempo e não esquecer no meio da correria.

Do lado do idoso, mandar notícia todo dia não pode virar obrigação nem "prova de vida".

## A promessa

> **O bom dia do seu pai, todo dia, sem você precisar ligar.**

O produto vende **tranquilidade**, não monitoramento de saúde. Não prometemos detectar quedas, doenças ou emergências: prometemos que a família vai saber que está tudo bem ou vai ser avisada quando não estiver.

## Para quem

| Papel | Quem é | O que quer |
|---|---|---|
| **Familiar** (quem paga) | Filho ou filha de 35–55 anos | Saber que está tudo bem sem precisar ligar todo dia; ser avisado rápido se algo der errado |
| **Idoso** (quem usa todo dia) | 60+ morando sozinho, com smartphone (muito provavelmente Android) | Dar notícias sem esforço, sem se sentir vigiado, e receber carinho de volta |

## Princípios de produto

1. **Bom dia, não prova de vida.** Todo texto, som e fluxo deve parecer carinho, nunca fiscalização.
2. **O idoso não fica preso.** O app nunca trava o celular. Ele pode fechar o alarme; o sistema só insiste (toca de novo) e, sem resposta, avisa a família.
3. **Reciprocidade.** Quem dá bom dia recebe algo de volta (❤️, mensagem curta da família). Sem isso, o hábito não pega.
4. **Exigente com a instalação, flexível com a pessoa.** Permissões e configuração são verificadas todo dia; o idoso, nunca é cobrado.
5. **Silêncio é o sinal mais importante.** Quem caiu não aperta botão nenhum. O fluxo de "sem resposta" é tão importante quanto o 👎.
6. **Simplicidade radical para o idoso.** Uma ação por tela, botões enormes, nada para aprender além de "segurar".

## Escopo por versão

| Versão | Conteúdo | Observação |
|---|---|---|
| **v1** | Check-in diário (alarme com 👍/👎), o bom dia na hora em que o idoso acorda, escolhida por ele (D21), alerta de "não estou bem", alerta de "sem resposta", toda resposta notifica a família, "Opa!" espontâneo, reações da família, modo folga, resposta antecipada, verificação diária do dispositivo, aviso de bateria acabando e de celular sem sinal | **Só Android.** Tarefas agendadas só na v2. |
| v1.1 | Foto e áudio curto nas reações; alerta também por WhatsApp (API oficial) | Depois do beta |
| v2 | Rotina configurável: tarefas por horário e dia da semana (remédio 💊, "Opa!" num horário e outras), cada uma com seu botão de segurar e notificação à família quando chega a hora e quando é feita; a mudança de horário vale a partir do dia seguinte (D29, D20) | Exige consentimento de dados de saúde (ver doc 09) |
| v3 | Exames e consultas (lembrete com antecedência, jejum etc.) | — |
| Futuro | Planos por assinatura com modos de controle (individual, responsável, o idoso decide e a família acompanha) e agente de IA de bem-estar que se adapta à rotina (D31) | Depois da v2 |
| iOS | Versão iPhone via AlarmKit (iOS 26+) | Experiência com 2–3 passos; ver doc 08 |

## Fora de escopo (não-objetivos)

- Detectar queda, monitorar sinais vitais, localização em tempo real.
- Chamar serviço de emergência automaticamente.
- Travar ou controlar o celular do idoso.
- Sequência de dias, pontuação ou qualquer mecânica que gere culpa.
- Dashboard web na v1 (a família usa o próprio app).

## Contexto de mercado (resumo da pesquisa)

- O Brasil tinha 15,6 milhões de lares com um só morador em 2025 (19,7% do total), e pessoas com 60+ ocupavam 41,2% deles — PNAD Contínua/IBGE.
- 80,3% dos brasileiros com 60+ têm celular próprio (TIC IBGE 2025). WhatsApp e YouTube são os apps mais usados por idosos, e cerca de metade relata que o excesso de funções atrapalha o uso.
- Lá fora, a ideia já foi validada: o app chinês "Are You Dead?" (Demumu) virou o pago mais baixado da China com um botão de check-in; nos EUA existem vários apps de check-in para pais idosos cobrando de US$ 3 a US$ 10/mês. Os que analisamos avisam por e-mail/push e não têm adaptação ao Brasil.
- **Diferencial:** alarme de verdade com botão de segurar, reciprocidade afetiva, insistência sem prisão, verificação diária do dispositivo, tudo em português e pensado para o Android brasileiro.

## Métricas de sucesso e critérios para desistir

| Métrica | Meta no beta | Se ficar abaixo… |
|---|---|---|
| % de check-ins respondidos (2ª semana em diante) | ≥ 85% | < 70% → o hábito não pega; rever a experiência antes de escalar |
| Alarmes falsos de "sem resposta" por família/semana | ≤ 1 | > 2 → a família perde a confiança no alerta |
| Famílias que continuam no mês 2 | ≥ 60% | < 40% → rever a proposta de valor |
| Famílias dispostas a pagar (preço hipótese R$ 19,90/mês) | ≥ 30% do beta | < 15% → rever preço/valor |
