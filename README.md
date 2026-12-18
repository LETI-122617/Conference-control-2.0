# ConferenceControl 2.0 (IGRS 2026/27)

Serviço de controlo de chamadas e conferências SIP sobre **Kamailio (KEMI Python)**, **SEMS**, **Redis** e terminais **Twinkle**, com monitorização de KPIs modelados em **YANG** e expostos via interface standard **gNMI**.

## Arquitetura e Componentes

- **Proxy / Registrar SIP (`kamailio_acme` / `acme.operador:5060`):** lógica em Python (`scripts/app.py`) para registo, chamadas 1-para-1, validação por PIN, sala comum, sala de equipa com suspensão transacional (`tmx` + `uac`) e atualização de KPIs.
- **Media Server (`sems_acme` / `sipnet.sems:5050`):** Focus/Mixer de conferência para as salas `common` e `team` (gama RTP `1024+`).
- **Base de Dados (`redis_acme` / `sipnet.redis:6379`):** armazenamento persistente (AOF em volume Docker `redis-data`) para KPIs acumulados e armazenamento volátil para o estado da sala e contadores da execução atual.
- **Servidor gNMI (`gnmi_acme` / `sipnet.gnmi:9339`):** agente gRPC/gNMI (`gnmi/gnmi_server.py`) que implementa o modelo `yang/acme-conference-kpis.yang` (`Capabilities`, `Get` e `Subscribe`).
- **Terminais SIP (`twinkle_alice`, `twinkle_bob`, `twinkle_manel`):**
  - `sip:alice@acme.operador` (Chefe de Equipa)
  - `sip:bob@acme.operador` (Colaborador)
  - `sip:manel@outro.operador` (Utilizador externo)

## Estrutura do Repositório

- `docs/grl/`: modelação de objetivos e estratégias GRL (`projeto2.jucm`).
- `docs/acceptance_criteria/`: critérios de aceitação, diagramas de estados, sequências SIP e Connection State Views (Sprint 1 e Sprint 2).
- `src/` (ou raiz do Compose): `docker-compose.yaml`, `compose-edgeshark.yaml`, `scripts/`, `config/`, `scripts_aux/` e `gnmi/`.
- `yang/`: especificação formal `acme-conference-kpis.yang`.
- `tests/sprint1/` e `tests/sprint2/`: capturas Wireshark (`.pcapng`) e evidências gNMI (`.txt` / `.json`).

## Como Executar

### 1. Pré-requisitos
- Docker Desktop e Docker Compose instalados.
- Servidor X11 ativo no host (ex.: VcXsrv / XLaunch no Windows com *Disable access control* ativado) para as janelas dos terminais Twinkle.
- Imagens base construídas (`kamailio:igrs_2026`, `ms:igrs_2026`, `twinkle:igrs_2026`).

### 2. Arrancar o Serviço
```bash
docker compose up -d --build
docker compose ps
