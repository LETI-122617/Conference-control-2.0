# US-08: Sala de Equipa (Aprovação com `#`, Conferência e Encerramento) - Acceptance Criteria e Definition of Done

**Sprint:** Sprint 2 | **Código:** `scripts/app.py` (`ksr_resume_team_invite`, `_close_team_room`, `BYE`) | **Evidências:** `tests/sprint2/Teste US-07_US-08_team_approval_flow.pcapng`

**User Story:** Como Chefe de Equipa, quero aprovar a entrada de colaboradores na sala de equipa carregando na tecla `#` para estabelecer a conferência multiponto no SEMS, e encerrar a sala ao sair por último.

**Requisito do Enunciado:**
- Quando o Chefe de Equipa aceita o pedido carregando na tecla `#`, o `INVITE` do utilizador é encaminhado para o servidor de conferências SEMS (`sip:team@sipnet.sems:5050`).
- Pedidos de fim de sessão (`BYE`) são encaminhados para o servidor de conferências, assumindo-se que o Chefe de Equipa é sempre o último a abandonar a sala.

---

## Acceptance Criteria

| # | Critério | Resultado |
| :--- | :--- | :--- |
| **AC1** | Novo `INVITE` de Bob fica suspenso (`180 Ringing`) e envia `MESSAGE` de pedido de aprovação à Alice | ✅ Validado em `t=100.19s - 100.21s` |
| **AC2** | Ao responder `#` via `MESSAGE`, o Kamailio retoma a transação (`t_continue`), encaminha `INVITE` para `sip:team@sipnet.sems:5050` e estabelece o Diálogo 2 (`200 OK` + `ACK`) | ✅ Validado em `t=111.01s - 111.05s` |
| **AC3** | Bob sai primeiro (`BYE` -> `200 OK` via `loose_route`), encerrando apenas o Diálogo 2 e decrementando `active-team-participants` | ✅ Validado em `t=126.92s` |
| **AC4** | Alice (Chefe) sai por último (`BYE` -> `200 OK`), encerrando o Diálogo 1 e marcando `team_room:open = "0"` no Redis | ✅ Validado em `t=129.15s` |

---

## Diagrama de Estados (Aprovação e Encerramento da Sala de Equipa)

```mermaid
stateDiagram-v2
    Open --> PendingApproval: Bob INVITE sip:team / 180 Ringing + t_suspend() + MESSAGE a Alice
    PendingApproval --> ActiveConference: Alice MESSAGE "#" / t_continue() -> INVITE SEMS + 200 OK + ACK
    ActiveConference --> Open: Bob BYE / 200 OK (Diálogo 2 termina; Alice continua ativa)
    Open --> Closed: Alice (Chefe) BYE / 200 OK (team_room:open=0)
    Closed --> [*]
```

---

## Diagrama de Sequência

```mermaid
sequenceDiagram
    participant Alice as UA1 Alice - Chefe (sipnet.alice:5080)
    participant Bob as UA2 Bob (sipnet.bob:5090)
    participant Kamailio as Proxy+UAC acme.operador (5060)
    participant SEMS as SEMS Focus (sipnet.sems:5050)

    Note over Alice, SEMS: === 1. PEDIDO DO BOB APROVADO COM (#) (DIÁLOGO 2) ===
    rect rgb(235, 255, 235)
        Note over Alice, SEMS: Transação 6 (INVITE suspenso e retomado para SEMS) | branches: z9hG4bK-t5a / z9hG4bK-t5b
        Bob->>Kamailio: F16: INVITE sip:team@acme.operador (SDP Bob)
        Kamailio-->>Bob: F17: 180 Ringing - Waiting for Team Leader Approval
        Kamailio->>Alice: F18: MESSAGE sip:alice@sipnet.alice:5080 (Pedido de sip:bob@acme.operador: # ou *)
        Alice-->>Kamailio: F19: 200 OK (MESSAGE)
        Alice->>Kamailio: F20: MESSAGE sip:team@acme.operador (body: "#")
        Kamailio-->>Alice: F21: 200 OK - Decision Received
        Kamailio->>SEMS: F22: INVITE sip:team@sipnet.sems:5050 (+Record-Route, via t_continue)
        SEMS-->>Kamailio: F23: 200 OK (SDP SEMS, To tag=tagST2)
        Kamailio-->>Bob: F24: 200 OK
        Bob->>Kamailio: F25: ACK sip:sipnet.sems:5050 (UDP, Route: acme.operador)
        Kamailio->>SEMS: F26: ACK sip:sipnet.sems:5050 (UDP)
    end
    Bob<<-->>SEMS: Media RTP 2 (Bob <-> SEMS sala team) [Áudio misturado Alice + Bob]

    Note over Alice, SEMS: === 2. ENCERRAMENTO (BOB SAI PRIMEIRO, CHEFE SAI POR ÚLTIMO) ===
    rect rgb(255, 245, 230)
        Bob->>Kamailio: F27: BYE sip:sipnet.sems:5050 (UDP, Route: acme.operador)
        Kamailio->>SEMS: F28: BYE sip:sipnet.sems:5050 (UDP)
        SEMS-->>Kamailio: F29: 200 OK (BYE)
        Kamailio-->>Bob: F30: 200 OK (BYE)
        Alice->>Kamailio: F31: BYE sip:sipnet.sems:5050 (UDP, Route: acme.operador | team_room:open=0)
        Kamailio->>SEMS: F32: BYE sip:sipnet.sems:5050 (UDP)
        SEMS-->>Kamailio: F33: 200 OK (BYE)
        Kamailio-->>Alice: F34: 200 OK (BYE)
    end
```

---

## Transações e Diálogos

| Transação | Cenário | Tempo na captura | Mensagens | Resposta Final | Notas Técnicas |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **T6** | Pedido de Bob aprovado (`INVITE` -> SEMS) | `100.19s` -> `111.04s` | F16, F17, F22-F24 | `200 OK` (SEMS) | Retomado via `t_continue()` criando o **Diálogo 2** (`Bob <-> SEMS`) |
| **T7** | Notificação UAC + Decisão `#` (`MESSAGE`) | `100.20s` / `111.01s` | F18-F21 | `200 OK` | Duas transações non-INVITE de controlo entre Kamailio e Alice |
| **T8** | Confirmação do Bob (`ACK` ao `200 OK`) | `111.05s` | F25-F26 | N/A | Nova transação `ACK` via `Route` / `loose_route` |
| **T9** | Saída do Bob (`BYE`) | `126.92s` | F27-F30 | `200 OK` | Encerra **Diálogo 2** mantendo a sala aberta |
| **T10** | Saída da Alice (`BYE` do Chefe) | `129.15s` | F31-F34 | `200 OK` | Encerra **Diálogo 1** e executa `_close_team_room()` (`team_room:open=0`) |

---

## Connection State View (CSV)

Diagrama visual: `../acceptance_criteria/csv_team_room.png` (fonte editável em `csv_team_room.drawio`).

| Fase | Momento SIP | Estado das Legs (CS Team / CSA Conferência) | Comportamento da Sala |
| :--- | :--- | :--- | :--- |
| **1. Abertura pelo Chefe** | F1-F7 (US-07) | `Mixer SEMS (R)` `[joined]`, `Alice (p1)` `[joined]` | Sala `team` aberta no SEMS e Redis |
| **2. Pedido Pendente** | F16-F19 | `Mixer SEMS (R)` `[joined]`, `Alice (p1)` `[joined]`, `Bob (p2)` `[pending]` (tracejada) | Transação de Bob suspensa a aguardar `#` ou `*` |
| **3. Stable M-Party** | F20-F26 | `Mixer SEMS (R)`, `Alice (p1)` e `Bob (p2)` todos `[joined]` | Áudio misturado na sala `team` (isolada da sala `common`) |
| **4. Terminação** | F27-F34 | `DisconnectLeg(Bob)` seguido de `DisconnectLeg(Alice)`; CS Team e CSA encerrados | `team_room:open = 0`; Mixer SEMS libertado |

---

## Mensagens de Referência

```sip
F20: MESSAGE sip:team@acme.operador SIP/2.0
     Via: SIP/2.0/UDP sipnet.alice:5080;branch=z9hG4bK-m3
     From: <sip:alice@acme.operador>;tag=tagA71
     To: <sip:team@acme.operador>
     Call-ID: dec-7002@sipnet.alice
     CSeq: 2 MESSAGE
     Content-Type: text/plain

     #

F22: INVITE sip:team@sipnet.sems:5050 SIP/2.0
     Via: SIP/2.0/UDP acme.operador:5060;branch=z9hG4bK-t5b
     Via: SIP/2.0/UDP sipnet.bob:5090;branch=z9hG4bK-t5a
     Record-Route: <sip:acme.operador:5060;lr>
     From: <sip:bob@acme.operador>;tag=tagB71
     To: <sip:team@acme.operador>
     Call-ID: team-7002@sipnet.bob
     CSeq: 1 INVITE
     <SDP Bob>

F31: BYE sip:sipnet.sems:5050;transport=udp SIP/2.0
     Via: SIP/2.0/UDP sipnet.alice:5080;branch=z9hG4bK-t6a
     Route: <sip:acme.operador:5060;lr>
     From: <sip:alice@acme.operador>;tag=tagA70
     To: <sip:team@acme.operador>;tag=tagST1
     Call-ID: team-7000@sipnet.alice
     CSeq: 2 BYE
```
