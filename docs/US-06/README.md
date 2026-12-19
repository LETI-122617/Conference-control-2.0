# US-06: Controlo de Acesso e Estado Fechado da Sala de Equipa - Acceptance Criteria e Definition of Done

**Sprint:** Sprint 2 | **Código:** `scripts/app.py` (`is_team`, `_is_authorized`, `_is_team_room_open`) | **Evidências:** `tests/sprint2/Teste US-06_team_closed_and_blocked.pcapng`

**User Story:** Como administrador do serviço, quero garantir que a sala de equipa (`sip:team@acme.operador`) bloqueia utilizadores fora do domínio autorizado e informa os colaboradores quando o Chefe de Equipa ainda não abriu a sala.

**Requisito do Enunciado:**
- Para utilizadores fora do domínio `acme.operador` que tentem estabelecer sessão em `sip:team@acme.operador`, enviar resposta SIP indicando serviço proibido (`403 Forbidden`).
- Caso o Chefe de Equipa ainda não tenha aberto a sala, enviar aos restantes utilizadores de `acme.operador` uma resposta SIP indicando que o serviço está temporariamente indisponível (`480 Temporarily Unavailable`).

---

## Acceptance Criteria

| # | Critério | Resultado |
| :--- | :--- | :--- |
| **AC1** | `INVITE` de Bob (`acme.operador`, não Chefe) para `sip:team@acme.operador` com `team_room:open == 0` devolve `480 Temporarily Unavailable - Team Room Not Open` | ✅ Validado em T1 (F1-F3, t=81.64s) |
| **AC2** | `INVITE` de Manel (`outro.operador`, sem PIN) para `sip:team@acme.operador` devolve `403 Forbidden - Unauthorized User` | ✅ Validado em T2 (F4-F6, t=106.41s) |
| **AC3** | Nenhuma das tentativas cria diálogo, envia pedidos ao SEMS ou inicia fluxo RTP; ambas incrementam `rejected-conference-attempts` no Redis | ✅ Validado na captura e no gNMI |

---

## Diagrama de Estados (Verificação Inicial de Acesso à Sala de Equipa)

```mermaid
stateDiagram-v2
    [*] --> Evaluating
    Evaluating --> CheckAuth: INVITE sip:team@acme.operador
    CheckAuth --> Rejected_403: Domínio != acme.operador e sem PIN / 403 Forbidden
    CheckAuth --> CheckRole: Autorizado
    CheckRole --> OpenRoom: From == Chefe de Equipa (Alice)
    CheckRole --> CheckRoomState: Colaborador (não Chefe)
    CheckRoomState --> Unavailable_480: team_room:open == 0 / 480 Temporarily Unavailable
    CheckRoomState --> WaitingApproval: team_room:open == 1 / 180 Ringing + MESSAGE
    Rejected_403 --> [*]: ACK (mesmo branch)
    Unavailable_480 --> [*]: ACK (mesmo branch)
```

---

## Diagrama de Sequência

```mermaid
sequenceDiagram
    participant Bob as UA2 Bob (sipnet.bob:5090)
    participant Kamailio as Proxy acme.operador (5060)
    participant Manel as UA3 Manel (sipnet.manel:5070)

    rect rgb(255, 245, 230)
        Note over Bob, Kamailio: Transação 1 (Sala Fechada) | branch=z9hG4bK-t1 | Sem Diálogo | Sem RTP
        Bob->>Kamailio: F1: INVITE sip:team@acme.operador (From: sip:bob@acme.operador)
        Kamailio-->>Bob: F2: 480 Temporarily Unavailable - Team Room Not Open
        Bob->>Kamailio: F3: ACK sip:team@acme.operador (branch=z9hG4bK-t1)
    end

    rect rgb(255, 235, 235)
        Note over Kamailio, Manel: Transação 2 (Externo Bloqueado) | branch=z9hG4bK-t2 | Sem Diálogo | Sem RTP
        Manel->>Kamailio: F4: INVITE sip:team@acme.operador (From: sip:manel@outro.operador)
        Kamailio-->>Manel: F5: 403 Forbidden - Unauthorized User
        Manel->>Kamailio: F6: ACK sip:team@acme.operador (branch=z9hG4bK-t2)
    end
```

---

## Transações e Diálogos

Ambas as situações correspondem a transações `INVITE` recusadas diretamente pelo Kamailio (`sl.send_reply`), sem encaminhamento para o SEMS, sem criação de diálogo e sem fluxo RTP (não se aplica Connection State View). Em ambos os casos, o `ACK` pertence à mesma transação do `INVITE` (mesmo `branch`).

| Transação | Cenário | Tempo na captura | Latência no servidor | Mensagens | Resposta Final |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **T1** | Bob tenta entrar com sala fechada | `81.64s - 81.66s` | `17.0 ms` | F1-F3 | `480 Temporarily Unavailable - Team Room Not Open` |
| **T2** | Manel (externo) tenta entrar | `106.41s - 106.42s` | `9.4 ms` | F4-F6 | `403 Forbidden - Unauthorized User` |

---

## Mensagens de Referência

```sip
F1: INVITE sip:team@acme.operador SIP/2.0
    Via: SIP/2.0/UDP sipnet.bob:5090;branch=z9hG4bK-t1
    From: <sip:bob@acme.operador>;tag=tagB60
    To: <sip:team@acme.operador>
    Call-ID: team-6001@sipnet.bob
    CSeq: 1 INVITE

F2: SIP/2.0 480 Temporarily Unavailable - Team Room Not Open
    Via: SIP/2.0/UDP sipnet.bob:5090;branch=z9hG4bK-t1
    From: <sip:bob@acme.operador>;tag=tagB60
    To: <sip:team@acme.operador>;tag=tagK60
    Call-ID: team-6001@sipnet.bob
    CSeq: 1 INVITE

F3: ACK sip:team@acme.operador SIP/2.0
    Via: SIP/2.0/UDP sipnet.bob:5090;branch=z9hG4bK-t1
    From: <sip:bob@acme.operador>;tag=tagB60
    To: <sip:team@acme.operador>;tag=tagK60
    Call-ID: team-6001@sipnet.bob
    CSeq: 1 ACK

F4: INVITE sip:team@acme.operador SIP/2.0
    Via: SIP/2.0/UDP sipnet.manel:5070;branch=z9hG4bK-t2
    From: <sip:manel@outro.operador>;tag=tagM60
    To: <sip:team@acme.operador>
    Call-ID: team-6002@sipnet.manel
    CSeq: 1 INVITE

F5: SIP/2.0 403 Forbidden - Unauthorized User
    Via: SIP/2.0/UDP sipnet.manel:5070;branch=z9hG4bK-t2
    From: <sip:manel@outro.operador>;tag=tagM60
    To: <sip:team@acme.operador>;tag=tagK61
    Call-ID: team-6002@sipnet.manel
    CSeq: 1 INVITE

F6: ACK sip:team@acme.operador SIP/2.0
    Via: SIP/2.0/UDP sipnet.manel:5070;branch=z9hG4bK-t2
    From: <sip:manel@outro.operador>;tag=tagM60
    To: <sip:team@acme.operador>;tag=tagK61
    Call-ID: team-6002@sipnet.manel
    CSeq: 1 ACK
```
