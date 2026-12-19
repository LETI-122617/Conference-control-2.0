# US-05: Sala de Conferências Comum (sip:common@acme.operador) - Acceptance Criteria e Definition of Done

**Sprint:** Sprint 1 | **Código:** `scripts/app.py` (`is_common`, `ksr_onreply_route_INVITE`, `ksr_failure_route_INVITE`) | **Evidências:** `tests/sprint1/Teste US-05*.pcapng`

**User Story:** Como utilizador autorizado de `acme.operador`, quero entrar e sair da sala de conferências comum (`sip:common@acme.operador`) para participar em chamadas de áudio multiponto misturadas pelo servidor SEMS.

**Requisito do Enunciado:** Pedidos de início e fim de sessão para `sip:common@acme.operador` provenientes de utilizadores do domínio `acme.operador` (ou autorizados por PIN) devem ser encaminhados para o servidor de conferências SEMS (`sip:common@sipnet.sems:5050`).

---

## Acceptance Criteria

| # | Critério | Resultado |
| :--- | :--- | :--- |
| **AC1** | `INVITE` de Bob para `sip:common@acme.operador` é reescrito para `sip:common@sipnet.sems:5050` com `Record-Route` e devolve `200 OK` (SEMS porta RTP `1024`) | ✅ Validado em T1-T2 (F1-F7) |
| **AC2** | `INVITE` subsequente de Alice para `sip:common@acme.operador` estabelece um segundo diálogo independente com o SEMS (porta RTP `1026`), misturando o áudio de ambos | ✅ Validado em T3-T4 (F8-F14) |
| **AC3** | Saída de Alice (`BYE` -> `200 OK`) encerra apenas o Diálogo 2, mantendo o Diálogo 1 de Bob ativo na sala | ✅ Validado em T5 (F15-F18) |
| **AC4** | Saída de Bob (`BYE` -> `200 OK`) encerra o Diálogo 1 e liberta os recursos da sala no SEMS | ✅ Validado em T6 (F19-F22) |

---

## Diagrama de Estados (Participação na Sala Comum via SEMS)

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> CheckAuth: INVITE sip:common@acme.operador
    CheckAuth --> Idle: Não autorizado / 403 Forbidden + ACK
    CheckAuth --> ConnectingSEMS: Autorizado / $ru=sip:common@sipnet.sems:5050, record_route(), t_relay()
    ConnectingSEMS --> Idle: Timeout ou falha (failure_route) / 503 ou 408 + ACK
    ConnectingSEMS --> In_Conference: 200 OK (SEMS) + ACK (RTP ativo com SEMS)
    In_Conference --> Idle: BYE (loose_route -> SEMS) + 200 OK (RTP termina)
```

---

## Diagrama de Sequência

```mermaid
sequenceDiagram
    participant Bob as UA2 Bob (sipnet.bob:5090)
    participant Alice as UA1 Alice (sipnet.alice:5080)
    participant Kamailio as Proxy Stateful+RR acme.operador (5060)
    participant SEMS as SEMS Focus (sipnet.sems:5050)

    Note over Bob, SEMS: === BOB ENTRA NA SALA COMUM (DIÁLOGO 1) ===
    rect rgb(230, 245, 255)
        Note over Bob, SEMS: Transação 1 (INVITE-200 OK) | branches: z9hG4bK-s1a / z9hG4bK-s1b
        Bob->>Kamailio: F1: INVITE sip:common@acme.operador (SDP Bob)
        Kamailio-->>Bob: F2: 100 Trying
        Kamailio->>SEMS: F3: INVITE sip:common@sipnet.sems:5050 (+Record-Route)
        SEMS-->>Kamailio: F4: 200 OK (SDP SEMS porta 1024, To tag=tagS1)
        Kamailio-->>Bob: F5: 200 OK
    end
    rect rgb(235, 255, 235)
        Note over Bob, SEMS: Transação 2 (ACK 2xx) | branches: z9hG4bK-s2a / z9hG4bK-s2b
        Bob->>Kamailio: F6: ACK sip:sipnet.sems:5050 (UDP, Route: acme.operador)
        Kamailio->>SEMS: F7: ACK sip:sipnet.sems:5050 (UDP)
    end
    Bob<<-->>SEMS: Media RTP 1 (Bob :7777 <-> SEMS :1024)

    Note over Alice, SEMS: === ALICE ENTRA NA SALA COMUM (DIÁLOGO 2) ===
    rect rgb(230, 245, 255)
        Note over Alice, SEMS: Transação 3 (INVITE-200 OK) | branches: z9hG4bK-s3a / z9hG4bK-s3b
        Alice->>Kamailio: F8: INVITE sip:common@acme.operador (SDP Alice)
        Kamailio-->>Alice: F9: 100 Trying
        Kamailio->>SEMS: F10: INVITE sip:common@sipnet.sems:5050 (+Record-Route)
        SEMS-->>Kamailio: F11: 200 OK (SDP SEMS porta 1026, To tag=tagS2)
        Kamailio-->>Alice: F12: 200 OK
    end
    rect rgb(235, 255, 235)
        Note over Alice, SEMS: Transação 4 (ACK 2xx) | branches: z9hG4bK-s4a / z9hG4bK-s4b
        Alice->>Kamailio: F13: ACK sip:sipnet.sems:5050 (UDP, Route: acme.operador)
        Kamailio->>SEMS: F14: ACK sip:sipnet.sems:5050 (UDP)
    end
    Alice<<-->>SEMS: Media RTP 2 (Alice :8888 <-> SEMS :1026) [Áudio misturado Bob + Alice]

    Note over Alice, SEMS: === ALICE ABANDONA A SALA (FIM DO DIÁLOGO 2 | DIÁLOGO 1 CONTINUA) ===
    rect rgb(255, 245, 230)
        Note over Alice, SEMS: Transação 5 (BYE-200 OK) | branches: z9hG4bK-s5a / z9hG4bK-s5b
        Alice->>Kamailio: F15: BYE sip:sipnet.sems:5050 (UDP, Route: acme.operador)
        Kamailio->>SEMS: F16: BYE sip:sipnet.sems:5050 (UDP)
        SEMS-->>Kamailio: F17: 200 OK
        Kamailio-->>Alice: F18: 200 OK
    end

    Note over Bob, SEMS: === BOB ABANDONA A SALA (FIM DO DIÁLOGO 1) ===
    rect rgb(255, 245, 230)
        Note over Bob, SEMS: Transação 6 (BYE-200 OK) | branches: z9hG4bK-s6a / z9hG4bK-s6b
        Bob->>Kamailio: F19: BYE sip:sipnet.sems:5050 (UDP, Route: acme.operador)
        Kamailio->>SEMS: F20: BYE sip:sipnet.sems:5050 (UDP)
        SEMS-->>Kamailio: F21: 200 OK
        Kamailio-->>Bob: F22: 200 OK
    end
```

---

## Transações e Diálogos

### Diálogos Independentes com o Focus SEMS

Numa conferência centralizada (RFC 4353), cada participante mantém um diálogo SIP independente com o Focus (`sipnet.sems:5050`):

| Diálogo | Participante | Call-ID (ref.) | From tag | To tag (SEMS) | Duração |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Diálogo 1** | Bob <-> SEMS | `conf-5001@sipnet.bob` | `tagB50` | `tagS1` | F4/F5 (`200 OK`) até F21/F22 (`200 OK` ao `BYE`) |
| **Diálogo 2** | Alice <-> SEMS | `conf-5002@sipnet.alice` | `tagA50` | `tagS2` | F11/F12 (`200 OK`) até F17/F18 (`200 OK` ao `BYE`) |

### Transações

| Transação | Cenário | Mensagens | Branch UA <-> Proxy | Branch Proxy <-> SEMS |
| :--- | :--- | :--- | :--- | :--- |
| **T1** | Entrada de Bob (`INVITE` -> `200 OK`) | F1-F5 | `z9hG4bK-s1a` | `z9hG4bK-s1b` |
| **T2** | Confirmação de Bob (`ACK` ao `200 OK`) | F6-F7 | `z9hG4bK-s2a` | `z9hG4bK-s2b` |
| **T3** | Entrada de Alice (`INVITE` -> `200 OK`) | F8-F12 | `z9hG4bK-s3a` | `z9hG4bK-s3b` |
| **T4** | Confirmação de Alice (`ACK` ao `200 OK`) | F13-F14 | `z9hG4bK-s4a` | `z9hG4bK-s4b` |
| **T5** | Saída de Alice (`BYE` -> `200 OK`) | F15-F18 | `z9hG4bK-s5a` | `z9hG4bK-s5b` |
| **T6** | Saída de Bob (`BYE` -> `200 OK`) | F19-F22 | `z9hG4bK-s6a` | `z9hG4bK-s6b` |

---

## Connection State View (CSV)

Diagrama visual: `../acceptance_criteria/csv_us05.png` (fonte editável em `csv_us05.drawio`).

| Fase | Momento SIP | Estado das Legs (CS Common / CSA Conferência) | Média RTP (SEMS Mixer) |
| :--- | :--- | :--- | :--- |
| **1. Entrada de Bob** | F1-F7 | `Mixer SEMS (R)` `[joined]`, `Bob (p1)` `[joined]` | Bob `:7777 <->` SEMS `:1024` (PCMA, codec 8) |
| **2. Stable M-Party** | F8-F14 | `Mixer SEMS (R)` `[joined]`, `Bob (p1)` `[joined]`, `Alice (p2)` `[joined]` | Bob `:7777 <-> :1024` e Alice `:8888 <-> :1026` misturados no SEMS |
| **3. Saída de Alice** | F15-F18 | `DisconnectLeg(Alice)`; permanecem `Mixer SEMS (R)` e `Bob (p1)` `[joined]` | Apenas fluxo RTP de Bob ativo |
| **4. Terminação** | F19-F22 | `DisconnectLeg(Bob)`; CS Common e CSA Conferência encerrados | Todos os fluxos RTP terminados |

---

## Mensagens de Referência

```sip
F1: INVITE sip:common@acme.operador SIP/2.0
    Via: SIP/2.0/UDP sipnet.bob:5090;branch=z9hG4bK-s1a
    From: <sip:bob@acme.operador>;tag=tagB50
    To: <sip:common@acme.operador>
    Contact: <sip:bob@sipnet.bob:5090>
    Call-ID: conf-5001@sipnet.bob
    CSeq: 1 INVITE
    <SDP Bob: m=audio 7777 RTP/AVP 8 0 101>

F4: SIP/2.0 200 OK
    Via: SIP/2.0/UDP acme.operador:5060;branch=z9hG4bK-s1b
    Via: SIP/2.0/UDP sipnet.bob:5090;branch=z9hG4bK-s1a
    Record-Route: <sip:acme.operador:5060;lr>
    From: <sip:bob@acme.operador>;tag=tagB50
    To: <sip:common@acme.operador>;tag=tagS1
    Contact: <sip:sipnet.sems:5050;transport=udp>
    Call-ID: conf-5001@sipnet.bob
    CSeq: 1 INVITE
    <SDP SEMS: m=audio 1024 RTP/AVP 8 0 101>

F11: SIP/2.0 200 OK
    From: <sip:alice@acme.operador>;tag=tagA50
    To: <sip:common@acme.operador>;tag=tagS2
    Contact: <sip:sipnet.sems:5050;transport=udp>
    Call-ID: conf-5002@sipnet.alice
    CSeq: 1 INVITE
    <SDP SEMS: m=audio 1026 RTP/AVP 8 0 101>
```
