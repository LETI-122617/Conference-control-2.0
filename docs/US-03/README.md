# US-03: Bloqueio de Utilizadores Fora do Domínio acme.operador - Acceptance Criteria e Definition of Done

**Sprint:** Sprint 1 | **Código:** `scripts/app.py` (`_is_authorized`, `ksr_request_route` -> `INVITE`) | **Evidências:** `tests/sprint1/Teste US-03*.pcapng`

**User Story:** Como administrador do operador `acme.operador`, quero bloquear tentativas de estabelecimento de sessão originadas por utilizadores externos sem autorização, para proteger o acesso às chamadas e às salas de conferência.

**Requisito do Enunciado:** Para utilizadores que tentem estabelecer uma sessão no serviço e não pertençam ao domínio `acme.operador` (nem tenham PIN validado), deverá ser enviada uma resposta SIP indicando que o uso do serviço é proibido (`403 Forbidden`).

---

## Acceptance Criteria

| # | Critério | Resultado |
| :--- | :--- | :--- |
| **AC1** | `INVITE` de `sip:manel@outro.operador` (sem PIN no Redis) para `sip:common@acme.operador` devolve `403 Forbidden - Unauthorized User` | ✅ Validado em T1 (F1-F3) |
| **AC2** | O pedido nunca é reencaminhado para o SEMS nem cria diálogo ou fluxo RTP | ✅ Confirmado na captura Wireshark |
| **AC3** | O `ACK` de confirmação da recusa fecha a transação usando o mesmo `branch` do `INVITE` | ✅ Validado em F3 |

---

## Diagrama de Estados (Filtro de Controlo de Acesso)

```mermaid
stateDiagram-v2
    [*] --> Evaluating
    Evaluating --> CheckPolicy: Pedido SIP (INVITE de serviço)
    CheckPolicy --> Rejected: Não (Domínio != acme.operador e sem PIN) / 403 Forbidden
    CheckPolicy --> Authorized: Sim (acme.operador ou PIN validado) / Processar serviço
    Rejected --> [*]: ACK (se INVITE)
```

---

## Diagrama de Sequência

```mermaid
sequenceDiagram
    participant Manel as UA3 Manel (sipnet.manel:5070)
    participant Kamailio as Proxy acme.operador (5060)

    rect rgb(255, 235, 235)
        Note over Manel, Kamailio: Transação 1 (INVITE não-2xx inclui ACK) | branch=z9hG4bK-x1 | Sem Diálogo | Sem RTP
        Manel->>Kamailio: F1: INVITE sip:common@acme.operador (From: sip:manel@outro.operador)
        Kamailio-->>Manel: F2: 403 Forbidden - Unauthorized User
        Manel->>Kamailio: F3: ACK sip:common@acme.operador (branch=z9hG4bK-x1)
    end
```

---

## Transações e Diálogos

Existe apenas uma transação `INVITE` com resposta final negativa (`403 Forbidden`). De acordo com a RFC 3261 (secção 17.1.1.3), o `ACK` a uma resposta não-2xx reutiliza exatamente o mesmo `branch` do `INVITE` original (`z9hG4bK-x1`) e é tratado hop-by-hop dentro da mesma transação. Não há criação de diálogo nem estabelecimento de média RTP (não se aplica Connection State View).

| Transação | Cenário | CSeq | Branch (referência) | Mensagens | Resposta Final | Diálogo / RTP |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **T1** | Acesso externo bloqueado | `1 INVITE` / `1 ACK` | `z9hG4bK-x1` | F1-F3 | `403 Forbidden - Unauthorized User` | Não / Não |

---

## Mensagens de Referência

```sip
F1: INVITE sip:common@acme.operador SIP/2.0
    Via: SIP/2.0/UDP sipnet.manel:5070;branch=z9hG4bK-x1
    From: <sip:manel@outro.operador>;tag=tagM30
    To: <sip:common@acme.operador>
    Call-ID: ext-3001@sipnet.manel
    CSeq: 1 INVITE

F2: SIP/2.0 403 Forbidden - Unauthorized User
    Via: SIP/2.0/UDP sipnet.manel:5070;branch=z9hG4bK-x1
    From: <sip:manel@outro.operador>;tag=tagM30
    To: <sip:common@acme.operador>;tag=tagK30
    Call-ID: ext-3001@sipnet.manel
    CSeq: 1 INVITE

F3: ACK sip:common@acme.operador SIP/2.0
    Via: SIP/2.0/UDP sipnet.manel:5070;branch=z9hG4bK-x1
    From: <sip:manel@outro.operador>;tag=tagM30
    To: <sip:common@acme.operador>;tag=tagK30
    Call-ID: ext-3001@sipnet.manel
    CSeq: 1 ACK
```
