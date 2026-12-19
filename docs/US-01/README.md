# US-01: Registo, Deregisto e Rejeição de Domínio Externo - Acceptance Criteria e Definition of Done

**Sprint:** Sprint 1 | **Código:** `scripts/app.py` (`ksr_request_route` -> `REGISTER`) | **Evidências:** `tests/sprint1/Teste US-01*.pcapng`

**User Story:** Como colaborador da rede `acme.operador`, quero registar-me e deregistar-me no servidor SIP, garantindo que utilizadores de domínios externos são rejeitados, para poder utilizar o serviço ConferenceControl 2.0.

**Requisito do Enunciado:** Efetuar, enviando resposta SIP de sucesso, registo e deregisto de utilizadores do domínio `acme.operador`, atualizando a base de dados de registos (`usrloc`), e recusar pedidos de registo fora do domínio autorizado.

---

## Acceptance Criteria

| # | Critério | Resultado |
| :--- | :--- | :--- |
| **AC1** | `REGISTER` de utilizador `@acme.operador` com `Expires > 0` devolve `200 OK` e grava o binding na base de dados `location` | ✅ Validado em T1 (F1-F2) |
| **AC2** | `REGISTER` de utilizador já registado (refresh com `Expires > 0`) devolve `200 OK` e renova o temporizador do binding | ✅ Validado via `registrar.save("location", 0)` |
| **AC3** | `REGISTER` com `Expires: 0` de utilizador registado devolve `200 OK` e remove o binding de `location` | ✅ Validado em T2 (F3-F4) |
| **AC4** | `REGISTER` de utilizador fora de `acme.operador` (ex.: `sip:manel@outro.operador`) devolve `403 Forbidden - Domain must be acme.operador` | ✅ Validado em T3 (F5-F6) |

---

## Diagrama de Estados (Estado de Registo no Servidor)

```mermaid
stateDiagram-v2
    [*] --> Not_Registered
    Not_Registered --> ValidarDominio: REGISTER
    ValidarDominio --> Not_Registered: To != *@acme.operador / 403 Forbidden
    ValidarDominio --> VerificarExpires: To == *@acme.operador
    VerificarExpires --> Not_Registered: expires == 0 / 200 OK
    VerificarExpires --> Registered: expires > 0 / save() & 200 OK
    Registered --> VerificarExpiresAtivo: REGISTER (To == *@acme.operador)
    VerificarExpiresAtivo --> Registered: expires > 0 / refresh & 200 OK
    VerificarExpiresAtivo --> Not_Registered: expires == 0 / remove & 200 OK
```

---

## Diagrama de Sequência

```mermaid
sequenceDiagram
    participant Alice as UA1 Alice (sipnet.alice:5080)
    participant Kamailio as Proxy/Registrar acme.operador (5060)
    participant Manel as UA3 Manel (sipnet.manel:5070)

    rect rgb(230, 245, 255)
        Note over Alice, Kamailio: Transação 1 (Registo) | branch=z9hG4bK-r1 | Sem Diálogo
        Alice->>Kamailio: F1: REGISTER sip:acme.operador (Expires: 3600)
        Kamailio-->>Alice: F2: 200 OK (Contact + expires=3600)
    end

    rect rgb(240, 240, 240)
        Note over Alice, Kamailio: Transação 2 (Deregisto) | branch=z9hG4bK-r2 | Sem Diálogo
        Alice->>Kamailio: F3: REGISTER sip:acme.operador (Expires: 0)
        Kamailio-->>Alice: F4: 200 OK (0 bindings)
    end

    rect rgb(255, 235, 235)
        Note over Kamailio, Manel: Transação 3 (Rejeição) | branch=z9hG4bK-r3 | Sem Diálogo
        Manel->>Kamailio: F5: REGISTER sip:outro.operador (To: sip:manel@outro.operador)
        Kamailio-->>Manel: F6: 403 Forbidden - Domain must be acme.operador
    end
```

---

## Transações e Diálogos

Cada par `REGISTER` e resposta final forma uma transação **non-INVITE** independente, identificada pelo parâmetro `branch` do cabeçalho `Via` e pelo método em `CSeq` (RFC 3261, secção 17). O método `REGISTER` **não cria diálogos SIP** nem sessões de média RTP (não se aplica Connection State View): o `To-tag` devolvido pelo Kamailio identifica apenas a resposta da transação, sem estabelecer relação de diálogo.

| Transação | Cenário | CSeq | Branch (referência) | Mensagens | Resposta Final | Diálogo / RTP |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **T1** | Registo Alice | `1 REGISTER` | `z9hG4bK-r1` | F1-F2 | `200 OK` | Não / Não |
| **T2** | Deregisto Alice | `2 REGISTER` | `z9hG4bK-r2` | F3-F4 | `200 OK` | Não / Não |
| **T3** | Rejeição Manel | `1 REGISTER` | `z9hG4bK-r3` | F5-F6 | `403 Forbidden` | Não / Não |

*Nota sobre identificadores:* os valores `branch`, `tag` e `Call-ID` abaixo seguem a convenção simbólica da documentação de aceitação; os valores aleatórios gerados pelo Twinkle e Kamailio encontram-se na respetiva captura `.pcapng` em `tests/sprint1/`.

---

## Mensagens de Referência

```sip
F1: REGISTER sip:acme.operador SIP/2.0
    Via: SIP/2.0/UDP sipnet.alice:5080;branch=z9hG4bK-r1
    From: <sip:alice@acme.operador>;tag=tagA10
    To: <sip:alice@acme.operador>
    Call-ID: reg-1001@sipnet.alice
    CSeq: 1 REGISTER
    Contact: <sip:alice@sipnet.alice:5080>;expires=3600

F2: SIP/2.0 200 OK
    Via: SIP/2.0/UDP sipnet.alice:5080;branch=z9hG4bK-r1
    From: <sip:alice@acme.operador>;tag=tagA10
    To: <sip:alice@acme.operador>;tag=tagK10
    Call-ID: reg-1001@sipnet.alice
    CSeq: 1 REGISTER
    Contact: <sip:alice@sipnet.alice:5080>;expires=3600

F3: REGISTER sip:acme.operador SIP/2.0
    Via: SIP/2.0/UDP sipnet.alice:5080;branch=z9hG4bK-r2
    From: <sip:alice@acme.operador>;tag=tagA11
    To: <sip:alice@acme.operador>
    Call-ID: reg-1001@sipnet.alice
    CSeq: 2 REGISTER
    Contact: <sip:alice@sipnet.alice:5080>;expires=0

F5: REGISTER sip:outro.operador SIP/2.0
    Via: SIP/2.0/UDP sipnet.manel:5070;branch=z9hG4bK-r3
    From: <sip:manel@outro.operador>;tag=tagM10
    To: <sip:manel@outro.operador>
    Call-ID: reg-9001@sipnet.manel
    CSeq: 1 REGISTER

F6: SIP/2.0 403 Forbidden - Domain must be acme.operador
    Via: SIP/2.0/UDP sipnet.manel:5070;branch=z9hG4bK-r3
    From: <sip:manel@outro.operador>;tag=tagM10
    To: <sip:manel@outro.operador>;tag=tagK99
    Call-ID: reg-9001@sipnet.manel
    CSeq: 1 REGISTER
```
