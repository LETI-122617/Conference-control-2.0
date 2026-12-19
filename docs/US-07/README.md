# US-07: Sala de Equipa (Abertura pelo Chefe e Rejeição com `*`) - Acceptance Criteria e Definition of Done

**Sprint:** Sprint 2 | **Código:** `scripts/app.py` (`t_suspend`, `uac_req_send`, `_process_leader_decision`, `ksr_resume_team_invite`) | **Evidências:** `tests/sprint2/Teste US-07_US-08_team_approval_flow.pcapng`

**User Story:** Como Chefe de Equipa (`sip:alice@acme.operador`), quero abrir a sala de conferências da equipa ao ligar para `sip:team@acme.operador`, receber notificações escritas dos pedidos de entrada e rejeitar pedidos indesejados carregando na tecla `*`.

**Requisito do Enunciado:**
- Pedidos de início de sessão do Chefe de Equipa são encaminhados diretamente para o servidor de conferências SEMS, abrindo a sala.
- Quando outro utilizador de `acme.operador` pede acesso à sala aberta, o serviço envia uma mensagem escrita ao Chefe de Equipa identificando o AoR do requerente.
- Se o Chefe de Equipa responder com `*`, o requerente recebe uma resposta indicando que o serviço foi recusado (`603 Decline`).

---

## Acceptance Criteria

| # | Critério | Resultado |
| :--- | :--- | :--- |
| **AC1** | `INVITE` de Alice (`TEAM_LEADER_AOR`) para `sip:team@acme.operador` é encaminhado para `sip:team@sipnet.sems:5050`; ao receber `200 OK`, o Redis marca `team_room:open = "1"` | ✅ Validado em T1-T2 (t=28.33s - 28.36s) |
| **AC2** | `INVITE` de Bob com a sala aberta devolve `180 Ringing - Waiting for Team Leader Approval`, suspende a transação (`t_suspend`) e envia SIP `MESSAGE` à Alice com o AoR do Bob | ✅ Validado em T3-T4 (t=68.55s - 68.65s) |
| **AC3** | Ao receber `MESSAGE` da Alice para `sip:team@acme.operador` com corpo `*`, o Kamailio responde `200 OK - Decision Received`, retoma o `INVITE` (`t_continue`) e envia `603 Decline - Access Denied by Team Leader` ao Bob | ✅ Validado em T5 e fecho de T3 (t=89.19s - 89.20s) |
| **AC4** | A recusa incrementa o contador `rejected-conference-attempts` e mantém a conferência da Alice ativa sem interrupções | ✅ Validado na captura e no gNMI |

---

## Diagrama de Estados (Abertura e Rejeição na Sala de Equipa)

```mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Alice (Chefe) INVITE sip:team + 200 OK SEMS (team_room:open=1)
    Open --> PendingApproval: Bob INVITE sip:team / 180 Ringing + t_suspend() + MESSAGE a Alice
    PendingApproval --> Open: Alice MESSAGE "*" / t_continue() -> 603 Decline + ACK ao Bob
```

---

## Diagrama de Sequência

```mermaid
sequenceDiagram
    participant Alice as UA1 Alice - Chefe (sipnet.alice:5080)
    participant Bob as UA2 Bob (sipnet.bob:5090)
    participant Kamailio as Proxy+UAC acme.operador (5060)
    participant SEMS as SEMS Focus (sipnet.sems:5050)

    Note over Alice, SEMS: === 1. ABERTURA DA SALA PELO CHEFE DE EQUIPA (DIÁLOGO 1) ===
    rect rgb(230, 245, 255)
        Note over Alice, SEMS: Transação 1 (INVITE-200 OK) | branches: z9hG4bK-t3a / z9hG4bK-t3b
        Alice->>Kamailio: F1: INVITE sip:team@acme.operador (SDP Alice)
        Kamailio-->>Alice: F2: 100 Trying
        Kamailio->>SEMS: F3: INVITE sip:team@sipnet.sems:5050 (+Record-Route)
        SEMS-->>Kamailio: F4: 200 OK (SDP SEMS, To tag=tagST1 | team_room:open=1)
        Kamailio-->>Alice: F5: 200 OK
        Alice->>Kamailio: F6: ACK sip:sipnet.sems:5050 (UDP, Route: acme.operador)
        Kamailio->>SEMS: F7: ACK sip:sipnet.sems:5050 (UDP)
    end
    Alice<<-->>SEMS: Media RTP 1 (Alice <-> SEMS sala team)

    Note over Alice, Kamailio: === 2. PEDIDO DO BOB SUSPENSO E REJEITADO COM (*) ===
    rect rgb(255, 235, 235)
        Note over Alice, Kamailio: Transação 2 (INVITE suspenso via t_suspend) | branch=z9hG4bK-t4
        Bob->>Kamailio: F8: INVITE sip:team@acme.operador (SDP Bob)
        Kamailio-->>Bob: F9: 180 Ringing - Waiting for Team Leader Approval
        Kamailio->>Alice: F10: MESSAGE sip:alice@sipnet.alice:5080 (Pedido de sip:bob@acme.operador: # ou *)
        Alice-->>Kamailio: F11: 200 OK (MESSAGE)
        Alice->>Kamailio: F12: MESSAGE sip:team@acme.operador (body: "*")
        Kamailio-->>Alice: F13: 200 OK - Decision Received
        Kamailio-->>Bob: F14: 603 Decline - Access Denied by Team Leader (via t_continue)
        Bob->>Kamailio: F15: ACK sip:team@acme.operador (mesmo branch z9hG4bK-t4)
    end
```

*Nota observada na captura:* enquanto a Alice digita no Twinkle (`t=86.97s`), o cliente envia automaticamente uma notificação `SIP/XML` de escrita (*im-iscomposing*) para `sip:team@acme.operador`, recebendo `400 Bad Request - Reply with # or *`. Esse aviso não consome a fila de pedidos pendentes nem afeta a resposta `*` enviada em `t=89.18s`.

---

## Transações e Diálogos

| Transação | Cenário | Tempo na captura | Mensagens | Resposta Final | Notas Técnicas |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **T1** | Abertura da sala pela Alice (`INVITE`) | `28.33s - 28.36s` | F1-F5 | `200 OK` (SEMS) | Estabelece **Diálogo 1** (`Alice <-> SEMS`) e abre a sala no Redis |
| **T2** | Confirmação da Alice (`ACK` ao `200 OK`) | `28.36s` | F6-F7 | N/A | Nova transação `ACK` via `Route` / `loose_route` |
| **T3** | Pedido de Bob (`INVITE` suspenso) | `68.55s` -> `89.20s` | F8, F9, F14, F15 | `603 Decline` | Transação suspensa 20.6s com `t_suspend()` e retomada com `t_continue()` |
| **T4** | Notificação UAC para a Alice (`MESSAGE`) | `68.56s - 68.65s` | F10-F11 | `200 OK` | Transação non-INVITE originada pelo módulo `uac` do Kamailio |
| **T5** | Decisão `*` da Alice (`MESSAGE`) | `89.18s - 89.19s` | F12-F13 | `200 OK` | Despoleta `t_continue()` para responder `603 Decline` ao Bob |

---

## Mensagens de Referência

```sip
F10: MESSAGE sip:alice@sipnet.alice:5080 SIP/2.0
     Via: SIP/2.0/UDP acme.operador:5060;branch=z9hG4bK-m1
     From: <sip:team@acme.operador>;tag=tagK70
     To: <sip:alice@acme.operador>
     Call-ID: notify-7001@acme.operador
     CSeq: 10 MESSAGE
     Content-Type: text/plain

     Pedido de acesso a sala de equipa: sip:bob@acme.operador. Responda # para aceitar ou * para rejeitar.

F12: MESSAGE sip:team@acme.operador SIP/2.0
     Via: SIP/2.0/UDP sipnet.alice:5080;branch=z9hG4bK-m2
     From: <sip:alice@acme.operador>;tag=tagA70
     To: <sip:team@acme.operador>
     Call-ID: dec-7001@sipnet.alice
     CSeq: 1 MESSAGE
     Content-Type: text/plain

     *

F14: SIP/2.0 603 Decline - Access Denied by Team Leader
     Via: SIP/2.0/UDP sipnet.bob:5090;branch=z9hG4bK-t4
     From: <sip:bob@acme.operador>;tag=tagB70
     To: <sip:team@acme.operador>;tag=tagK71
     Call-ID: team-7001@sipnet.bob
     CSeq: 1 INVITE
```
