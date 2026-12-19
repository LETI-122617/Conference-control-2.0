# US-09: Monitorização de KPIs (Modelo YANG e Persistência Redis) - Acceptance Criteria e Definition of Done

**Sprint:** Sprint 2 | **Código:** `yang/acme-conference-kpis.yang`, `scripts/app.py`, `docker-compose.yaml` (Redis AOF) | **Evidências:** `tests/sprint2/gnmi_before_restart.json`, `tests/sprint2/gnmi_after_restart.json`

**User Story:** Como operador da rede `acme.operador`, quero modelar formalmente em YANG os indicadores de desempenho (KPIs) do serviço de conferências e garantir o armazenamento separado de métricas persistentes e não persistentes.

**Requisito do Enunciado:** Monitorizar o desempenho do serviço através de KPIs (como número total de conferências efetuadas e número de tentativas falhadas por indisponibilidade do servidor ou falha na rede), armazenados de forma persistente e não persistente, com a especificação YANG incluída na documentação.

---

## Acceptance Criteria

| # | Critério | Resultado |
| :--- | :--- | :--- |
| **AC1** | Especificação YANG 1.1 (`acme-conference-kpis.yang`) define os contentores `persistent` e `non-persistent` em modo operacional (`config false`) | ✅ Validado em `yang/acme-conference-kpis.yang` |
| **AC2** | Conferências bem-sucedidas (`common` e `team`), falhas técnicas do SEMS (`failure_route`) e recusas (`403`, `480`, `603`) atualizam corretamente os contadores no Redis | ✅ Validado (`total=3`, `common=1`, `team=2`, `failed=1`, `rejected=4`) |
| **AC3** | Após `docker compose restart kamailio`, as métricas `persistent` mantêm os valores acumulados (Redis com `--appendonly yes` e volume `redis-data`) | ✅ Validado comparando antes (`15:34:59`) e depois (`15:35:30`) |
| **AC4** | Após `docker compose restart kamailio`, as métricas `non-persistent` são reiniciadas a `0` (`team-room-open: false`) no `mod_init()` | ✅ Validado em `gnmi_after_restart.json` |

---

## Diagrama de Estados (Ciclo de Vida dos KPIs)

```mermaid
stateDiagram-v2
    [*] --> Startup: Arranca Kamailio (mod_init)
    Startup --> Monitoring: Reset kpi:volatile:* = 0 | Preserva kpi:persistent:* (setnx)
    Monitoring --> Monitoring: 200 OK SEMS (0->1) / incr conferences_total + room
    Monitoring --> Monitoring: failure_route (SEMS down) / incr conferences_failed
    Monitoring --> Monitoring: 403, 480 ou 603 / incr conferences_rejected
    Monitoring --> Startup: Reinício do serviço (docker compose restart kamailio)
```

---

## Mapeamento YANG <-> Redis

| Caminho YANG (`/conference-kpis/...`) | Tipo YANG | Chave Redis | Persistência |
| :--- | :--- | :--- | :--- |
| `persistent/total-conferences` | `yang:counter64` | `kpi:persistent:conferences_total` | Persistente (Redis AOF + volume `redis-data`) |
| `persistent/common-room-conferences` | `yang:counter64` | `kpi:persistent:conferences_common` | Persistente |
| `persistent/team-room-conferences` | `yang:counter64` | `kpi:persistent:conferences_team` | Persistente |
| `persistent/failed-conference-attempts` | `yang:counter64` | `kpi:persistent:conferences_failed` | Persistente (SEMS indisponível / falha de rede) |
| `persistent/rejected-conference-attempts` | `yang:counter64` | `kpi:persistent:conferences_rejected` | Persistente (recusas `403`, `480`, `603`) |
| `non-persistent/uptime-conferences` | `yang:gauge64` | `kpi:volatile:conferences_total` | Não persistente (reset no arranque) |
| `non-persistent/uptime-failed-attempts` | `yang:gauge64` | `kpi:volatile:conferences_failed` | Não persistente (reset no arranque) |
| `non-persistent/uptime-rejected-attempts` | `yang:gauge64` | `kpi:volatile:conferences_rejected` | Não persistente (reset no arranque) |
| `non-persistent/active-common-participants` | `uint32` | `kpi:volatile:active_common` | Não persistente (estado em tempo real) |
| `non-persistent/active-team-participants` | `uint32` | `kpi:volatile:active_team` | Não persistente (estado em tempo real) |
| `non-persistent/team-room-open` | `boolean` | `team_room:open` | Não persistente (estado volátil) |

---

## Evidência Real: Persistente vs. Não Persistente

Teste realizado simulando 1 conferência na sala comum, 2 na sala de equipa, 4 recusas e 1 falha de servidor (`docker stop sems_acme`), seguido de `docker compose restart kamailio`:

| Métrica | Antes do reinício (`15:34:59Z`) | Após reinício (`15:35:30Z`) | Verificação |
| :--- | :---: | :---: | :--- |
| `persistent/total-conferences` | `3` | `3` | Mantido |
| `persistent/common-room-conferences` | `1` | `1` | Mantido |
| `persistent/team-room-conferences` | `2` | `2` | Mantido |
| `persistent/failed-conference-attempts` | `1` | `1` | Mantido |
| `persistent/rejected-conference-attempts` | `4` | `4` | Mantido |
| `non-persistent/uptime-conferences` | `3` | `0` | Reiniciado |
| `non-persistent/uptime-failed-attempts` | `1` | `0` | Reiniciado |
| `non-persistent/uptime-rejected-attempts` | `4` | `0` | Reiniciado |
| `non-persistent/active-common-participants` | `1` | `0` | Reiniciado |
| `non-persistent/active-team-participants` | `0` | `0` | Reiniciado |
| `non-persistent/team-room-open` | `false` | `false` | Reiniciado |

*Nota sobre protocolo:* esta User Story trata da modelação de dados (YANG) e persistência em Redis, pelo que não envolve diálogos SIP nem Connection State View.
