# US-04: Validação Alternativa por PIN (0000) via SIP MESSAGE - Acceptance Criteria e Definition of Done

**Sprint:** Sprint 1 | **Código:** `scripts/app.py` (`_set_pin_validated`, `_is_pin_validated`, `MESSAGE`) | **Evidências:** `tests/sprint1/Teste US-04*.pcapng`

**User Story:** Como utilizador externo convidado (ex.: `sip:manel@outro.operador`), quero validar o meu acesso enviando um PIN válido via SIP `MESSAGE`, para poder aceder às funcionalidades autorizadas do serviço de conferências.

**Requisito do Enunciado / Arquitetura GRL:** Disponibilizar um mecanismo alternativo de autorização por PIN (`0000`) enviado para `sip:validar@acme.operador`, guardando o estado validado no Redis (`pin_valid:<AoR> = 1`) e recusando códigos incorretos com `403 Forbidden`.

---

## Acceptance Criteria

| # | Critério | Resultado |
| :--- | :--- | :--- |
| **AC1** | `MESSAGE` para `sip:validar@acme.operador` com corpo incorreto (ex.: `1234`) devolve `403 Forbidden - Invalid PIN` e não altera o Redis | ✅ Validado em T1 (F1-F2) |
| **AC2** | `MESSAGE` para `sip:validar@acme.operador` com corpo `0000` guarda `pin_valid:sip:manel@outro.operador = "1"` no Redis e devolve `200 OK - PIN Validated` | ✅ Validado em T2 (F3-F4) |
| **AC3** | Após validação bem-sucedida, o método `_is_authorized()` permite o acesso do utilizador externo ao serviço | ✅ Validado via chave Redis |

---

## Diagrama de Estados (Estado de Autenticação PIN no Redis)

```mermaid
stateDiagram-v2
    [*] --> Unvalidated
    Unvalidated --> CheckPIN: MESSAGE para sip:validar@acme.operador
    CheckPIN --> Unvalidated: Body ($rb) != 0000 / 403 Forbidden
    CheckPIN --> Validated: Body ($rb) == 0000 / Redis SET pin_valid:AoR=1 & 200 OK
    Validated --> Validated: Acesso permitido às funcionalidades do serviço
```

---

## Diagrama de Sequência

```mermaid
sequenceDiagram
    participant Manel as UA3 Manel (sipnet.manel:5070)
    participant Kamailio as Servidor acme.operador (5060)
    participant Redis as Redis (sipnet.redis:6379)

    rect rgb(255, 235, 235)
        Note over Manel, Kamailio: Transação 1 (PIN Inválido) | branch=z9hG4bK-p1 | Sem Diálogo | Sem RTP
        Manel->>Kamailio: F1: MESSAGE sip:validar@acme.operador (body: "1234")
        Kamailio-->>Manel: F2: 403 Forbidden - Invalid PIN
    end

    rect rgb(230, 245, 255)
        Note over Manel, Redis: Transação 2 (PIN Válido) | branch=z9hG4bK-p2 | Sem Diálogo | Sem RTP
        Manel->>Kamailio: F3: MESSAGE sip:validar@acme.operador (body: "0000")
        Kamailio->>Redis: SET pin_valid:sip:manel@outro.operador "1"
        Redis-->>Kamailio: OK
        Kamailio-->>Manel: F4: 200 OK - PIN Validated
    end
```

---

## Transações e Diálogos

O método `MESSAGE` (RFC 3428) gera transações **non-INVITE** isoladas que transportam o conteúdo no corpo (`$rb`) e terminam imediatamente na resposta final (`403` ou `200 OK`), sem `ACK`, sem criação de diálogo SIP e sem fluxo RTP (não se aplica Connection State View).

| Transação | Cenário | CSeq | Branch (referência) | Mensagens | Ação Redis | Resposta Final |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **T1** | PIN inválido (`1234`) | `1 MESSAGE` | `z9hG4bK-p1` | F1-F2 | Nenhuma | `403 Forbidden - Invalid PIN` |
| **T2** | PIN válido (`0000`) | `2 MESSAGE` | `z9hG4bK-p2` | F3-F4 | `SET pin_valid:<AoR> "1"` | `200 OK - PIN Validated` |

---

## Mensagens de Referência

```sip
F1: MESSAGE sip:validar@acme.operador SIP/2.0
    Via: SIP/2.0/UDP sipnet.manel:5070;branch=z9hG4bK-p1
    From: <sip:manel@outro.operador>;tag=tagM40
    To: <sip:validar@acme.operador>
    Call-ID: pin-4001@sipnet.manel
    CSeq: 1 MESSAGE
    Content-Type: text/plain
    Content-Length: 4

    1234

F2: SIP/2.0 403 Forbidden - Invalid PIN
    Via: SIP/2.0/UDP sipnet.manel:5070;branch=z9hG4bK-p1
    From: <sip:manel@outro.operador>;tag=tagM40
    To: <sip:validar@acme.operador>;tag=tagK40
    Call-ID: pin-4001@sipnet.manel
    CSeq: 1 MESSAGE

F3: MESSAGE sip:validar@acme.operador SIP/2.0
    Via: SIP/2.0/UDP sipnet.manel:5070;branch=z9hG4bK-p2
    From: <sip:manel@outro.operador>;tag=tagM41
    To: <sip:validar@acme.operador>
    Call-ID: pin-4002@sipnet.manel
    CSeq: 2 MESSAGE
    Content-Type: text/plain
    Content-Length: 4

    0000

F4: SIP/2.0 200 OK - PIN Validated
    Via: SIP/2.0/UDP sipnet.manel:5070;branch=z9hG4bK-p2
    From: <sip:manel@outro.operador>;tag=tagM41
    To: <sip:validar@acme.operador>;tag=tagK41
    Call-ID: pin-4002@sipnet.manel
    CSeq: 2 MESSAGE
```
