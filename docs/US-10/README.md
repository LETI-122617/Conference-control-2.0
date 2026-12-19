# US-10: Interface Standard de Telemetria via gNMI - Acceptance Criteria e Definition of Done

**Sprint:** Sprint 2 | **Código:** `gnmi/gnmi_server.py`, `gnmi/Dockerfile`, `docker-compose.yaml` | **Evidências:** `tests/sprint2/gnmi_capabilities.txt`, `tests/sprint2/gnmi_before_restart.json`, `tests/sprint2/gnmi_after_restart.json`

**User Story:** Como operador de rede, quero consultar e subscrever os KPIs do ConferenceControl 2.0 através de uma interface standard gNMI, usando um cliente standard como o `gnmic`, para monitorizar o estado do serviço em tempo real.

**Requisito do Enunciado:** As métricas de desempenho persistentes e não persistentes devem poder ser acedidas através de uma interface standard baseada no protocolo gNMI.

---

## Acceptance Criteria

| # | Critério | Resultado |
| :--- | :--- | :--- |
| **AC1** | O serviço `gnmi_acme` (`sipnet.gnmi:9339`) responde ao RPC `Capabilities` anunciando o modelo `acme-conference-kpis` (`1.0.0`) e codificação `JSON_IETF` | ✅ Validado em `gnmi_capabilities.txt` |
| **AC2** | O RPC `Get` no caminho `/conference-kpis` devolve os valores em tempo real lidos do Redis em formato `JSON_IETF` estruturado segundo o modelo YANG | ✅ Validado em `gnmi_before_restart.json` e `gnmi_after_restart.json` |
| **AC3** | O RPC `Subscribe` (modos `ONCE` e `STREAM`) permite subscrição contínua das métricas, e o RPC `Set` devolve `UNIMPLEMENTED` por os KPIs serem `config false` | ✅ Implementado em `gnmi/gnmi_server.py` |

---

## Diagrama de Sequência (Telemetria gNMI)

```mermaid
sequenceDiagram
    participant Client as Cliente Standard gNMI (gnmic)
    participant GNMI as Agente gNMI (sipnet.gnmi:9339)
    participant Redis as Redis AOF (sipnet.redis:6379)

    Client->>GNMI: gNMI CapabilitiesRequest
    GNMI-->>Client: CapabilitiesResponse (gNMI 0.8.0 | acme-conference-kpis 1.0.0 | JSON_IETF)

    Client->>GNMI: gNMI GetRequest (path: /conference-kpis)
    GNMI->>Redis: GET kpi:persistent:* + kpi:volatile:* + team_room:open
    Redis-->>GNMI: Valores atuais dos contadores
    GNMI-->>Client: GetResponse (Notification JSON_IETF)
```

---

## Comandos de Validação (`gnmic`)

```bash
# 1. Consultar capacidades e modelos YANG suportados
docker run --rm --network files_to_github_sipnet ghcr.io/openconfig/gnmic -a sipnet.gnmi:9339 --insecure capabilities

# 2. Ler a árvore completa de KPIs
docker run --rm --network files_to_github_sipnet ghcr.io/openconfig/gnmic -a sipnet.gnmi:9339 --insecure get --path /conference-kpis

# 3. Subscrever atualizações periódicas em tempo real
docker run --rm --network files_to_github_sipnet ghcr.io/openconfig/gnmic -a sipnet.gnmi:9339 --insecure subscribe --path /conference-kpis
```

---

## Evidências Reais Recolhidas

### `gnmi_capabilities.txt`
```text
gNMI version: 0.8.0
supported models:
- acme-conference-kpis, ACME Operador, 1.0.0
supported encodings:
- JSON_IETF
- JSON
```

### `gnmi_before_restart.json` (antes de `docker compose restart kamailio`)
```json
[
  {
    "source": "sipnet.gnmi:9339",
    "timestamp": 1797608099842506607,
    "time": "2026-12-18T15:34:59.842506607Z",
    "updates": [
      {
        "Path": "conference-kpis",
        "values": {
          "conference-kpis": {
            "acme-conference-kpis:conference-kpis": {
              "non-persistent": {
                "active-common-participants": 1,
                "active-team-participants": 0,
                "team-room-open": false,
                "uptime-conferences": 3,
                "uptime-failed-attempts": 1,
                "uptime-rejected-attempts": 4
              },
              "persistent": {
                "common-room-conferences": 1,
                "failed-conference-attempts": 1,
                "rejected-conference-attempts": 4,
                "team-room-conferences": 2,
                "total-conferences": 3
              }
            }
          }
        }
      }
    ]
  }
]
```

### `gnmi_after_restart.json` (após `docker compose restart kamailio`)
```json
[
  {
    "source": "sipnet.gnmi:9339",
    "timestamp": 1797608130484421296,
    "time": "2026-12-18T15:35:30.484421296Z",
    "updates": [
      {
        "Path": "conference-kpis",
        "values": {
          "conference-kpis": {
            "acme-conference-kpis:conference-kpis": {
              "non-persistent": {
                "active-common-participants": 0,
                "active-team-participants": 0,
                "team-room-open": false,
                "uptime-conferences": 0,
                "uptime-failed-attempts": 0,
                "uptime-rejected-attempts": 0
              },
              "persistent": {
                "common-room-conferences": 1,
                "failed-conference-attempts": 1,
                "rejected-conference-attempts": 4,
                "team-room-conferences": 2,
                "total-conferences": 3
              }
            }
          }
        }
      }
    ]
  }
]
```
