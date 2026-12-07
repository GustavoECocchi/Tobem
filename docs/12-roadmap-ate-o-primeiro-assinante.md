# 12 — Roadmap até o primeiro assinante

Este documento reorganiza o `docs/10-plano-de-execucao.md` com o objetivo final de **ter uma família pagando**. O doc 10 continua valendo para o detalhe técnico de cada fase (testes do spike, critérios de pronto, ordem de commits).

Estimativas supondo ~10 h/semana. São chutes: revise ao fim de cada etapa.

## Dois marcos de "primeiro assinante"

| Marco | O que é | Quando |
|---|---|---|
| **A: primeiro pagante manual** | Uma família do beta paga por Pix/link de pagamento, com cobrança feita à mão por você | Durante o beta (etapa 5) |
| **B: primeiro assinante na loja** | Uma família assina pelo Google Play Billing, sem você intervir | Após o lançamento (etapa 7) |

O marco A responde "alguém paga por isso?" bem antes de você construir cobrança automática. O marco B responde "o negócio funciona sozinho?".

> **Atenção:** dentro do app publicado na Play, assinatura de recurso digital normalmente precisa usar o Google Play Billing. Cobrar por fora só é seguro **durante o teste fechado**. Antes de publicar em produção, confira a política de pagamentos vigente da Play.

## Visão geral

| Etapa | Nome | Duração | Porta de saída (só avança se…) |
|---|---|---|---|
| 0 | Fundação e lista de espera | 1 semana, em paralelo à etapa 1 | Nome checado, conta Play pedida, 15 famílias interessadas |
| 1 | Teste com o seu pai (sem código) | 2 semanas | ≥ 80% respondidos na 2ª semana |
| 2 | Spike técnico Android | 1 semana | Cenários críticos passam |
| 3 | Esqueleto funcional | 2–3 semanas | Critérios do doc 10, fase 2 |
| 4 | Completar a v1 | 3–4 semanas | Requisitos do doc 02 |
| 5 | Beta fechado + primeiro pagante manual | 4 semanas | Metas do doc 01 e ≥ 1 família pagou |
| 6 | Cobrança na loja | 1–2 semanas | Compra de teste funcionando ponta a ponta |
| 7 | Lançamento em produção | 1–2 semanas | Aprovado na Play, 1 assinante real |

Total aproximado: **15–19 semanas** até o marco B; o marco A cai por volta da semana **11–13**.

---

## Etapa 0: fundação e lista de espera

Roda junto com a etapa 1 (a espera do teste com o seu pai é tempo livre).

- [ ] Checar nome: Play Store, INPI (classes 9 e 42), domínio, @ no Instagram (ver D15)
- [ ] Registrar o domínio
- [ ] Pedir a **conta de desenvolvedor na Play** (US$ 25, única). A verificação de identidade pode levar dias; peça já.
- [ ] Página simples de lista de espera (uma tela: promessa, preço-hipótese, campo de WhatsApp/e-mail)
- [ ] Chamar famílias: amigos, colegas, grupos de familiares de idosos. Meta: **15–20 pessoas** com pai/mãe que usa Android e mora sozinho(a)
- [ ] Rascunhar termos de uso e política de privacidade a partir do `docs/09` (revisão jurídica antes do beta, se possível)

**Porta:** nome livre, conta pedida, ≥ 15 famílias na lista.

## Etapa 1: teste com o seu pai

Roteiro completo no doc 10, fase 0. Nada de código. Se o hábito não pega com o seu pai, pare aqui.

**Porta:** ≥ 80% respondidos na 2ª semana sem cobrança. Você mais tranquilo, e ele sem achar chato.

## Etapa 2: spike técnico Android

Doc 10, fase 1. Código descartável, 12 cenários, relatório em `docs/spike-report.md`.

**Porta:** os cenários 1–7 e 10 passam em pelo menos um aparelho de fabricante agressivo (Xiaomi/Samsung). Se algum falhar sem contorno, reavalie antes de seguir.

## Etapa 3: esqueleto funcional

Doc 10, fase 2. Fluxo de ponta a ponta, feio mas completo: pareamento, alarme, segurar, alerta por push, worker de "sem resposta".

**Porta:** todos os itens do checklist da fase 2 e você usando no celular do seu pai por 1 semana.

## Etapa 4: completar a v1

Doc 10, fase 3, na ordem sugerida. Inclui o checklist de permissões, o heartbeat e a revisão de acessibilidade com 2–3 idosos.

Acrescente nesta etapa a **preparação para cobrança**, sem ainda cobrar:
- [ ] Campo `plan` e `trial_ends_at` por idoso/família no banco
- [ ] Tela "Seu período de teste termina em X dias" na área da família
- [ ] Regra de negócio: o que acontece quando o teste acaba sem pagamento (sugestão: o alarme do idoso continua por 7 dias, depois pausa, e a família é avisada. **Nunca corte de surpresa**, para não gerar um check-in sem alerta)

**Porta:** requisitos do doc 02 atendidos.

## Etapa 5: beta fechado e primeiro pagante manual

Doc 10, fase 4 (15–20 famílias, 14 dias contínuos com ≥ 12 testadores ativos, exigência da Play para contas pessoais novas).

**Como chegar ao marco A:**
1. Semana 1–2: grátis. Foco em funcionar e em coletar métricas.
2. Semana 3: mostrar o preço (R$ 19,90/mês, hipótese) e oferecer o plano com **desconto de fundador** para quem do beta quiser continuar (por exemplo, R$ 14,90 enquanto assinar).
3. Cobrança manual: link de pagamento (Pix ou cartão por um provedor) mandado por WhatsApp. Anote em uma planilha: família, data, valor, status.
4. Semana 4: entrevista curta com as famílias, pagantes e não pagantes. **Pergunte por que não pagou.**

**Métricas (semanais):** % de check-ins respondidos, alarmes falsos por família, tempo de resposta, permissões perdidas, famílias ativas.

**Porta:** metas do doc 01 (≥ 85% respondidos, ≤ 1 alarme falso/semana) e **pelo menos 1 família pagou** (meta: ≥ 30% do beta). Menos de 15% dispostas a pagar: reveja preço e valor antes de seguir.

## Etapa 6: cobrança na loja

- [ ] Produto de assinatura mensal no Play Console (e anual, se fizer sentido)
- [ ] Integrar o Google Play Billing (avalie uma biblioteca ou serviço que simplifique, como o RevenueCat; decida e registre no doc 11)
- [ ] Backend valida a compra com a Play Developer API e guarda o estado da assinatura (ativa, em atraso, cancelada)
- [ ] Teste com contas de testador de licença (compra, renovação, cancelamento, reembolso)
- [ ] Tela de assinatura na área da família; a tela do idoso **nunca** mostra preço nem pedido de pagamento
- [ ] Migrar as famílias que pagaram manualmente (dar o período pago como crédito)

**Porta:** compra de teste funciona ponta a ponta e o backend reflete o estado certo.

## Etapa 7: lançamento em produção

- [ ] Ficha na loja: textos, capturas de tela, ícone, categoria, política de privacidade publicada
- [ ] Formulário de segurança de dados da Play preenchido (o app trata dado sensível: seja preciso)
- [ ] Declaração das permissões especiais (alarme exato, notificação em tela cheia) com o motivo em texto claro
- [ ] Solicitar produção após os 14 dias do teste fechado
- [ ] Aguardar a revisão (pode levar dias; programe com folga)
- [ ] Convidar a lista de espera e as famílias do beta
- [ ] Monitorar de perto os 7 primeiros dias (alertas falsos, permissões, suporte)

**Porta (marco B):** 1 assinante real, vindo da loja, com a cobrança funcionando.

---

## Riscos que podem atrasar o primeiro assinante

| Risco | Mitigação |
|---|---|
| Verificação da conta Play demora ou é recusada | Pedir na etapa 0 |
| Não conseguir 12 testadores ativos por 14 dias | Lista de espera desde a etapa 0; pedir 20 para ter margem |
| Alarme falha em algum fabricante | Spike cedo (etapa 2) em Xiaomi e Samsung |
| Famílias gostam mas não pagam | Marco A cedo, antes de construir cobrança |
| Revisão da Play pede mudanças nas permissões especiais | Justificativa clara; ter o alarme funcionando sem tela cheia como degradação |
| Você se cansar no meio | Cada etapa tem uma entrega visível; comemore as portas |

## O que fazer esta semana

1. Começar o diário com o seu pai (etapa 1).
2. Fazer as checagens do nome Tobem e registrar o domínio.
3. Pedir a conta de desenvolvedor na Play.
4. Abrir a lista de espera e mandar para 5 pessoas.
