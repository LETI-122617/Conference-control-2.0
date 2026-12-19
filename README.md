# ConferenceControl 2.0 (IGRS 2026/27)

Serviço de controlo de chamadas e conferências SIP sobre **Kamailio (KEMI Python)**, **SEMS**, **Redis (AOF)** e terminais **Twinkle**, com monitorização de KPIs modelados em **YANG** e expostos através de uma interface standard **gNMI**.

---

## Índice de User Stories (Documentação e Evidências)

| Sprint | US | Descrição | Documentação (AC & DoD) | Evidências de Teste |
| :---: | :---: | :--- | :--- | :--- |
| **Sprint 1** | **US-01** | Registo, deregisto e rejeição de domínio externo (`REGISTER`) | [docs/US-01/README.md](docs/US-01/README.md) | `tests/sprint1/` |
| **Sprint 1** | **US-02** | Chamadas de voz ponto-a-ponto 1-para-1 (`INVITE`, `BYE`, `404` + CSV) | [docs/US-02/README.md](docs/US-02/README.md) | `tests/sprint1/` + [csv_us02.png](docs/acceptance_criteria/csv_us02.png) |
| **Sprint 1** | **US-03** | Bloqueio de utilizadores fora do domínio `acme.operador` (`403 Forbidden`) | [docs/US-03/README.md](docs/US-03/README.md) | `tests/sprint1/` |
| **Sprint 1** | **US-04** | Validação alternativa por PIN (`0000`) via SIP `MESSAGE` + Redis | [docs/US-04/README.md](docs/US-04/README.md) | `tests/sprint1/` |
| **Sprint 1** | **US-05** | Sala de conferências comum (`sip:common@acme.operador` + CSV) | [docs/US-05/README.md](docs/US-05/README.md) | `tests/sprint1/` + [csv_us05.png](docs/acceptance_criteria/csv_us05.png) |
| **Sprint 2** | **US-06** | Controlo de acesso e estado fechado da Sala de Equipa (`480` e `403`) | [docs/US-06/README.md](docs/US-06/README.md) | `tests/sprint2/Teste US-06_team_closed_and_blocked.pcapng` |
| **Sprint 2** | **US-07** | Abertura da Sala de Equipa pelo Chefe, suspensão (`t_suspend`) e rejeição (`*` → `603`) | [docs/US-07/README.md](docs/US-07/README.md) | `tests/sprint2/Teste US-07_US-08_team_approval_flow.pcapng` |
| **Sprint 2** | **US-08** | Aprovação (`#`), conferência multiponto na sala `team` e encerramento (+ CSV) | [docs/US-08/README.md](docs/US-08/README.md) | `tests/sprint2/` + [csv_team_room.png](docs/acceptance_criteria/csv_team_room.png) |
| **Sprint 2** | **US-09** | Modelo YANG (`acme-conference-kpis.yang`) e KPIs persistentes vs. não persistentes | [docs/US-09/README.md](docs/US-09/README.md) | [yang/acme-conference-kpis.yang](yang/acme-conference-kpis.yang) + `tests/sprint2/gnmi_*.json` |
| **Sprint 2** | **US-10** | Interface standard gNMI (`Capabilities`, `Get` e `Subscribe`) | [docs/US-10/README.md](docs/US-10/README.md) | `tests/sprint2/gnmi_capabilities.txt` + `gnmi_*.json` |

---

## Arquitetura e Componentes

| Entidade | Nome DNS (`sipnet`) | Porto | Função | AoR / Endpoint |
| :--- | :--- | :--- | :--- | :--- |
| **Proxy / Registrar (Kamailio)** | `acme.operador` | `5060` (UDP) | Lógica SIP em Python (`scripts/app.py`), controlo de acesso, suspensão transacional (`tmx`/`uac`) e KPIs | Proxy central |
| **Media Server (SEMS Focus)** | `sipnet.sems` | `5050` (SIP) / `1024+` (RTP) | Focus/Mixer multiponto para as salas `common` e `team` | `sip:common@sipnet.sems:5050` / `sip:team@sipnet.sems:5050` |
| **Base de Dados (Redis AOF)** | `sipnet.redis` | `6379` (TCP) | Estado da sala, PINs validados e KPIs persistentes (volume `redis-data`) e voláteis | Interno (`sipnet`) |
| **Agente gNMI** | `sipnet.gnmi` | `9339` (gRPC) | Servidor gNMI (`gnmi/gnmi_server.py`) sobre o modelo `acme-conference-kpis` | `/conference-kpis` |
| **UA1 (Alice - Chefe de Equipa)** | `sipnet.alice` | `5080` (SIP) / `8888` (RTP) | Terminal Twinkle (abre/fecha a sala `team` e aprova `#` / rejeita `*`) | `sip:alice@acme.operador` |
| **UA2 (Bob - Colaborador)** | `sipnet.bob` | `5090` (SIP) / `7777` (RTP) | Terminal Twinkle (colaborador do domínio `acme.operador`) | `sip:bob@acme.operador` |
| **UA3 (Manel - Externo)** | `sipnet.manel` | `5070` (SIP) / `6666` (RTP) | Terminal Twinkle (utilizador externo, acesso sujeito a PIN `0000`) | `sip:manel@outro.operador` |

---

## Estrutura do Repositório

- `docs/grl/`: modelação de objetivos e estratégias GRL (`projeto2.jucm`).
- `docs/US-01/` a `docs/US-10/`: documentação detalhada de Acceptance Criteria e Definition of Done por User Story.
- `docs/acceptance_criteria/`: documentos consolidados e diagramas **Connection State View (CSV)** em `.png` e `.drawio`.
- `scripts/`, `config/`, `scripts_aux/`, `gnmi/` e `docker-compose.yaml`: infraestrutura Docker, configuração do Kamailio (`app.cfg` + `app.py`), SEMS, Twinkle e servidor gNMI.
- `yang/`: especificação formal [`acme-conference-kpis.yang`](yang/acme-conference-kpis.yang).
- `tests/sprint1/` e `tests/sprint2/`: capturas Wireshark (`.pcapng`) e evidências gNMI (`.txt` e `.json`).

---

## Como Executar

### 1. Pré-requisitos
- **Docker Desktop** e **Docker Compose** instalados.
- Servidor **X11** ativo no host (ex.: VcXsrv / XLaunch no Windows com *Disable access control* ativado) para abrir as janelas dos terminais Twinkle.
- Imagens base construídas (`kamailio:igrs_2026`, `ms:igrs_2026`, `twinkle:igrs_2026`).

### 2. Arrancar o Ambiente
```bash
docker compose up -d --build
docker compose ps
```

### 3. Validação Rápida das Funcionalidades
- **Registo e Chamada 1-para-1 (US-01, US-02):** apenas utilizadores `@acme.operador` podem registar-se; utilizadores externos recebem `403 Forbidden`.
- **Bloqueio Externo e Validação por PIN (US-03, US-04):** enviar SIP `MESSAGE` para `sip:validar@acme.operador` com corpo `0000` (outros valores devolvem `403 Forbidden`).
- **Sala Comum (US-05):** ligar para `sip:common@acme.operador` (acesso direto para utilizadores autorizados).
- **Sala de Equipa (US-06, US-07, US-08):**
  1. Com a sala fechada, colaboradores recebem `480 Temporarily Unavailable` e externos `403 Forbidden`.
  2. A Alice (`sip:alice@acme.operador`) liga para `sip:team@acme.operador` para abrir a sala.
  3. O Bob liga para `sip:team@acme.operador` e fica em `180 Ringing` enquanto a Alice recebe um `MESSAGE` de pedido de acesso: responder `*` devolve `603 Decline`; responder `#` encaminha o Bob para a conferência no SEMS.
  4. Quando a Alice termina (`BYE`), a sala é encerrada.

### 4. Consultar KPIs via gNMI (US-09, US-10)
Substituir `<rede_compose>` pelo nome da rede Docker `sipnet` (por exemplo, `files_to_github_sipnet`):

```bash
# Verificar capacidades e modelo YANG suportado
docker run --rm --network <rede_compose> ghcr.io/openconfig/gnmic -a sipnet.gnmi:9339 --insecure capabilities

# Ler todos os KPIs (persistentes e não persistentes)
docker run --rm --network <rede_compose> ghcr.io/openconfig/gnmic -a sipnet.gnmi:9339 --insecure get --path /conference-kpis

# Subscrição em tempo real (stream)
docker run --rm --network <rede_compose> ghcr.io/openconfig/gnmic -a sipnet.gnmi:9339 --insecure subscribe --path /conference-kpis
```

Para validar a persistência, basta correr `docker compose restart kamailio` e repetir o comando `get`: os contadores em `persistent` mantêm os valores acumulados (via Redis AOF), enquanto os de `non-persistent` reiniciam a `0`.
