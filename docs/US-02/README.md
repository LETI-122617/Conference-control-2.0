# US-02: Chamadas de Voz Ponto-a-Ponto em acme.operador - Acceptance Criteria e Definition of Done

**Sprint:** Sprint 1 | **Código:** `scripts/app.py` (`ksr_request_route` -> `INVITE`, `ACK`, `BYE`) | **Evidências:** `tests/sprint1/Teste US-02*.pcapng`

**User Story:** Como colaborador registado em `acme.operador`, quero efetuar e terminar chamadas de voz 1-para-1 com outro colaborador registado no mesmo domínio, para comunicar diretamente através da rede SIP.

**Requisito do Enunciado:** Encaminhar pedidos de estabelecimento e terminação de chamadas ponto-a-ponto entre utilizadores registados no domínio `acme.operador` com recurso a `lookup("location")`, `record_route()` e `loose_route()`, devolvendo `404 Not Found` quando o destinatário não está registado.

---

## Acceptance Criteria

| # | Critério | Resultado |
| :--- | :--- | :--- |
| **AC1** | `INVITE` de Alice para Bob registado é resolvido via `lookup("location")` e encaminhado com `Record-Route` | ✅ Validado em T1 (F1-F7) |
| **AC2** | `180 Ringing` cria Early Dialog; `200 OK` + `ACK` (via `Route`/`loose_route`) confirma o diálogo e inicia RTP bidirecional direto entre UAs | ✅ Validado em T1-T2 (F4-F9) |
| **AC3** | `BYE` encaminhado via `loose_route()` seguido de `200 OK` termina o diálogo e o fluxo RTP | ✅ Validado em T3 (F10-F13) |
| **AC4** | `INVITE` para utilizador `acme.operador` não registado devolve `404 Not Found` e encerra com `ACK` na mesma transação | ✅ Validado em T4 (F14-F16) |

---

## Diagrama de Estados (Sessão de Voz 1-para-1)

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Lookup: INVITE (Alice -> Bob)
    Lookup --> Idle: Bob não registado / 404 Not Found + ACK
    Lookup --> Calling: Bob registado / Record-Route + t_relay()
    Calling --> Ringing: 180 Ringing (Early Dialog)
    Ringing --> Idle: 486 Busy / 603 Decline + ACK
    Ringing --> Active: 200 OK + ACK (Confirmed Dialog + RTP)
    Active --> Idle: BYE + 200 OK (RTP termina)
```

---

## Diagrama de Sequência

```mermaid
sequenceDiagram
    participant Alice as UA1 Alice (sipnet.alice:5080)
    participant Kamailio as Proxy Stateful+RR acme.operador (5060)
    participant Bob as UA2 Bob (sipnet.bob:5090)

    Note over Alice, Bob: === CENÁRIO A: BOB REGISTADO (CHAMADA COM SUCESSO) ===
    rect rgb(230, 245, 255)
        Note over Alice, Bob: Transação 1 (INVITE-200 OK) | branches: z9hG4bK-c1a / z9hG4bK-c1b
        Alice->>Kamailio: F1: INVITE sip:bob@acme.operador (SDP Alice)
        Kamailio-->>Alice: F2: 100 Trying
        Kamailio->>Bob: F3: INVITE sip:bob@sipnet.bob:5090 (+Via, +Record-Route)
        Bob-->>Kamailio: F4: 180 Ringing (To tag=tagB20 - Início Early Dialog)
        Kamailio-->>Alice: F5: 180 Ringing
        Bob-->>Kamailio: F6: 200 OK (SDP Bob - Confirmed Dialog)
        Kamailio-->>Alice: F7: 200 OK
    end

    rect rgb(235, 255, 235)
        Note over Alice, Bob: Transação 2 (ACK para 2xx) | branches: z9hG4bK-c2a / z9hG4bK-c2b | Via Route
        Alice->>Kamailio: F8: ACK sip:bob@sipnet.bob:5090 (Route: acme.operador)
        Kamailio->>Bob: F9: ACK sip:bob@sipnet.bob:5090 (loose_route)
    end

    Alice<<-->>Bob: Media RTP Áudio Bidirecional (sipnet.alice:8888 <-> sipnet.bob:7777)

    rect rgb(255, 245, 230)
        Note over Alice, Bob: Transação 3 (BYE-200 OK) | branches: z9hG4bK-c3a / z9hG4bK-c3b | Fim Diálogo 1
        Alice->>Kamailio: F10: BYE sip:bob@sipnet.bob:5090 (Route: acme.operador)
        Kamailio->>Bob: F11: BYE sip:bob@sipnet.bob:5090
        Bob-->>Kamailio: F12: 200 OK
        Kamailio-->>Alice: F13: 200 OK
    end

    Note over Alice, Bob: === CENÁRIO B: BOB NÃO REGISTADO ===
    rect rgb(255, 235, 235)
        Note over Alice, Kamailio: Transação 4 (INVITE não-2xx inclui ACK) | branch=z9hG4bK-c4a | Sem Diálogo
        Alice->>Kamailio: F14: INVITE sip:bob@acme.operador
        Kamailio-->>Alice: F15: 404 Not Found
        Alice->>Kamailio: F16: ACK sip:bob@acme.operador (mesmo branch z9hG4bK-c4a)
    end
```

---

## Transações e Diálogos

### Diálogo

| Diálogo | Call-ID (ref.) | From tag (Alice) | To tag (Bob) | Early Dialog | Confirmed Dialog | Terminado |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Diálogo 1** | `call-2001@sipnet.alice` | `tagA20` | `tagB20` | F4/F5 (`180 Ringing`) | F6/F7 (`200 OK`) | F12/F13 (`200 OK` ao `BYE`) |

Como o Kamailio executa `record_route()` no `INVITE` inicial (F3), os pedidos subsequentes in-dialog (F8 `ACK` e F10 `BYE`) incluem o cabeçalho `Route`, permitindo ao proxy manter-se no caminho da sinalização através de `loose_route()`.

### Transações

Sendo o Kamailio um proxy stateful (`tm`), cada transação encaminhada tem dois ramos distintos (lado servidor `Alice <-> Proxy` e lado cliente `Proxy <-> Bob`), cada um com o seu próprio `branch`:

| Transação | Cenário | Mensagens | Branch Alice <-> Proxy | Branch Proxy <-> Bob | Regra RFC 3261 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **T1** | `INVITE` -> `200 OK` | F1-F7 | `z9hG4bK-c1a` | `z9hG4bK-c1b` | Transação INVITE bem-sucedida |
| **T2** | `ACK` ao `200 OK` | F8-F9 | `z9hG4bK-c2a` | `z9hG4bK-c2b` | `ACK` a `2xx` gera uma nova transação (novo `branch`) |
| **T3** | `BYE` -> `200 OK` | F10-F13 | `z9hG4bK-c3a` | `z9hG4bK-c3b` | Transação non-INVITE in-dialog |
| **T4** | `INVITE` -> `404` + `ACK` | F14-F16 | `z9hG4bK-c4a` | N/A | `ACK` a erro (`4xx`) pertence à mesma transação do `INVITE` |

---

## Connection State View (CSV)

Diagrama visual: `../acceptance_criteria/csv_us02.png` (fonte editável em `csv_us02.drawio`).

| Fase | Momento SIP | Estado das Legs (CS 1 / CSA 1) | Fluxo de Média (RTP) |
| :--- | :--- | :--- | :--- |
| **1. Originating Setup** | Após F1-F5 (`INVITE` / `180 Ringing`) | `Alice (c)` `[joined]` (contínua), `Bob (p1)` `[pending]` (tracejada) | Oferta SDP enviada; sem RTP |
| **2. Stable 2-Party** | Após F6-F9 (`200 OK` / `ACK`) | `Alice (c)` `[joined]`, `Bob (p1)` `[joined]` | RTP direto bidirecional (`:8888 <-> :7777`) sem passar pelo Kamailio |
| **3. Terminação** | Após F10-F13 (`BYE` / `200 OK`) | `DisconnectLeg(Alice)` e `DisconnectLeg(Bob)`; CS 1 e CSA 1 encerrados | Sessão RTP terminada |

---

## Mensagens de Referência

```sip
F1: INVITE sip:bob@acme.operador SIP/2.0
    Via: SIP/2.0/UDP sipnet.alice:5080;branch=z9hG4bK-c1a
    From: <sip:alice@acme.operador>;tag=tagA20
    To: <sip:bob@acme.operador>
    Contact: <sip:alice@sipnet.alice:5080>
    Call-ID: call-2001@sipnet.alice
    CSeq: 1 INVITE
    Content-Type: application/sdp
    <SDP Alice: m=audio 8888 RTP/AVP 0 8>

F3: INVITE sip:bob@sipnet.bob:5090 SIP/2.0
    Via: SIP/2.0/UDP acme.operador:5060;branch=z9hG4bK-c1b
    Via: SIP/2.0/UDP sipnet.alice:5080;branch=z9hG4bK-c1a
    Record-Route: <sip:acme.operador:5060;lr>
    From: <sip:alice@acme.operador>;tag=tagA20
    To: <sip:bob@acme.operador>
    Call-ID: call-2001@sipnet.alice
    CSeq: 1 INVITE
    <SDP Alice>

F6: SIP/2.0 200 OK
    Via: SIP/2.0/UDP acme.operador:5060;branch=z9hG4bK-c1b
    Via: SIP/2.0/UDP sipnet.alice:5080;branch=z9hG4bK-c1a
    Record-Route: <sip:acme.operador:5060;lr>
    From: <sip:alice@acme.operador>;tag=tagA20
    To: <sip:bob@acme.operador>;tag=tagB20
    Contact: <sip:bob@sipnet.bob:5090>
    Call-ID: call-2001@sipnet.alice
    CSeq: 1 INVITE
    <SDP Bob: m=audio 7777 RTP/AVP 0 8>

F8: ACK sip:bob@sipnet.bob:5090 SIP/2.0
    Via: SIP/2.0/UDP sipnet.alice:5080;branch=z9hG4bK-c2a
    Route: <sip:acme.operador:5060;lr>
    From: <sip:alice@acme.operador>;tag=tagA20
    To: <sip:bob@acme.operador>;tag=tagB20
    Call-ID: call-2001@sipnet.alice
    CSeq: 1 ACK

F10: BYE sip:bob@sipnet.bob:5090 SIP/2.0
    Via: SIP/2.0/UDP sipnet.alice:5080;branch=z9hG4bK-c3a
    Route: <sip:acme.operador:5060;lr>
    From: <sip:alice@acme.operador>;tag=tagA20
    To: <sip:bob@acme.operador>;tag=tagB20
    Call-ID: call-2001@sipnet.alice
    CSeq: 2 BYE
```
