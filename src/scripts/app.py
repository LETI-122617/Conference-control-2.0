import json
import os
import redis
import KSR as KSR


def mod_init():
    KSR.info("===== ConferenceControl 2.0 (Sprint 2): mod_init\n")
    app = kamailio()
    # Reinicia apenas métricas não persistentes e estado volátil da sala no arranque
    app.reset_volatile_state()
    return app


class kamailio:
    def __init__(self):
        self.local_domain = os.getenv("SIP_DOMAIN", "acme.operador").strip().lower()
        self.redis_host = os.getenv("REDIS_HOST", "sipnet.redis")
        self.redis_port = int(os.getenv("REDIS_PORT", "6379"))
        self.sems_host = os.getenv("SEMS_HOST", "sipnet.sems")
        self.sems_port = os.getenv("SEMS_PORT", "5050")
        self.team_leader_aor = os.getenv(
            "TEAM_LEADER_AOR", f"sip:alice@{self.local_domain}"
        ).strip().lower()
        self.valid_pin = "0000"
        self.redis_client = None

        self.common_aor = f"sip:common@{self.local_domain}"
        self.team_aor = f"sip:team@{self.local_domain}"
        self.pin_aor = f"sip:validar@{self.local_domain}"

        KSR.info(
            f"===== kamailio.__init__ domain={self.local_domain} "
            f"sems={self.sems_host}:{self.sems_port} "
            f"leader={self.team_leader_aor}\n"
        )

    def child_init(self, rank):
        KSR.info(f"===== kamailio.child_init(rank={rank})\n")
        self._connect_redis()
        return 0

    def _connect_redis(self):
        try:
            self.redis_client = redis.Redis(
                host=self.redis_host,
                port=self.redis_port,
                decode_responses=True,
                socket_connect_timeout=2,
            )
            self.redis_client.ping()
            KSR.info(f"===== Ligado ao Redis em {self.redis_host}:{self.redis_port}\n")
        except Exception as err:
            KSR.err(f"===== Erro ao ligar ao Redis: {err}\n")
            self.redis_client = None

    def _get_redis(self):
        if self.redis_client is None:
            self._connect_redis()
        return self.redis_client

    def reset_volatile_state(self):
        """Reinicia métricas não persistentes e estado volátil da sala de equipa."""
        r = self._get_redis()
        if r is None:
            return
        try:
            # Métricas não persistentes (reset a cada arranque do serviço)
            r.set("kpi:volatile:conferences_total", 0)
            r.set("kpi:volatile:conferences_failed", 0)
            r.set("kpi:volatile:conferences_rejected", 0)
            r.set("kpi:volatile:active_common", 0)
            r.set("kpi:volatile:active_team", 0)

            # Estado volátil da Sala de Equipa
            r.set("team_room:open", "0")
            r.delete("team_room:leader_contact")
            r.delete("team_room:leader_callid")
            r.delete("team_room:pending_queue")

            # Inicializa chaves persistentes se ainda não existirem (sem apagar dados antigos)
            for key in (
                "kpi:persistent:conferences_total",
                "kpi:persistent:conferences_common",
                "kpi:persistent:conferences_team",
                "kpi:persistent:conferences_failed",
                "kpi:persistent:conferences_rejected",
            ):
                r.setnx(key, 0)

            KSR.info("===== Estado volátil e KPIs inicializados no Redis\n")
        except Exception as err:
            KSR.err(f"===== Erro ao inicializar estado no Redis: {err}\n")

    # =========================================================
    # Helpers de Autenticação e KPIs
    # =========================================================
    def _is_pin_validated(self, from_uri):
        r = self._get_redis()
        if r is None:
            return False
        try:
            return r.get(f"pin_valid:{from_uri}") == "1"
        except Exception as err:
            KSR.err(f"===== Erro ao ler PIN no Redis: {err}\n")
            return False

    def _set_pin_validated(self, from_uri):
        r = self._get_redis()
        if r is None:
            return False
        try:
            r.set(f"pin_valid:{from_uri}", "1")
            return True
        except Exception as err:
            KSR.err(f"===== Erro ao gravar PIN no Redis: {err}\n")
            return False

    def _is_authorized(self, from_uri, from_domain):
        if from_domain == self.local_domain:
            return True
        if self._is_pin_validated(from_uri):
            return True
        return False

    def _incr_metric(self, key):
        r = self._get_redis()
        if r is None:
            return 0
        try:
            return r.incr(key)
        except Exception as err:
            KSR.err(f"===== Erro ao incrementar métrica {key}: {err}\n")
            return 0

    def _decr_non_negative(self, key):
        r = self._get_redis()
        if r is None:
            return 0
        try:
            val = r.decr(key)
            if val < 0:
                r.set(key, 0)
                return 0
            return val
        except Exception as err:
            KSR.err(f"===== Erro ao decrementar métrica {key}: {err}\n")
            return 0

    def _record_conference_join(self, room_type):
        """Regista entrada bem-sucedida numa sala (200 OK do SEMS)."""
        active_key = f"kpi:volatile:active_{room_type}"
        active_now = self._incr_metric(active_key)

        # Incrementa número de conferências efetuadas quando a sala inicia (0 -> 1)
        if active_now == 1:
            self._incr_metric("kpi:persistent:conferences_total")
            self._incr_metric(f"kpi:persistent:conferences_{room_type}")
            self._incr_metric("kpi:volatile:conferences_total")

    def _record_conference_failure(self):
        """Regista falha técnica (SEMS indisponível / falha de rede)."""
        self._incr_metric("kpi:persistent:conferences_failed")
        self._incr_metric("kpi:volatile:conferences_failed")

    def _record_conference_rejection(self):
        """Regista recusa por política/controlo de acesso (403, 480, 603)."""
        self._incr_metric("kpi:persistent:conferences_rejected")
        self._incr_metric("kpi:volatile:conferences_rejected")

    # =========================================================
    # Helpers da Sala de Equipa (Sprint 2)
    # =========================================================
    def _is_team_room_open(self):
        r = self._get_redis()
        if r is None:
            return False
        try:
            return r.get("team_room:open") == "1"
        except Exception:
            return False

    def _send_leader_approval_message(self, leader_contact, requester_aor):
        """Envia SIP MESSAGE ao Chefe de Equipa a pedir aprovação (# ou *)."""
        body = (
            f"Pedido de acesso a sala de equipa: {requester_aor}. "
            f"Responda # para aceitar ou * para rejeitar."
        )
        KSR.pv.sets("$uac_req(method)", "MESSAGE")
        KSR.pv.sets("$uac_req(ruri)", leader_contact)
        KSR.pv.sets("$uac_req(furi)", self.team_aor)
        KSR.pv.sets("$uac_req(turi)", self.team_leader_aor)
        KSR.pv.sets("$uac_req(hdrs)", "Content-Type: text/plain\r\n")
        KSR.pv.sets("$uac_req(body)", body)
        rc = KSR.uac.uac_req_send()
        KSR.info(
            f"[TEAM] MESSAGE enviado ao Chefe ({leader_contact}) "
            f"sobre {requester_aor} | rc={rc}\n"
        )
        return rc

    def _process_leader_decision(self, decision_char):
        """Desbloqueia a transação INVITE pendente mais antiga consoante # ou *."""
        r = self._get_redis()
        if r is None:
            return False

        raw = r.lpop("team_room:pending_queue")
        if not raw:
            KSR.info("[TEAM] Decisão recebida mas não há pedidos pendentes.\n")
            return False

        pending = json.loads(raw)
        tindex = int(pending["tindex"])
        tlabel = int(pending["tlabel"])
        caller = pending["caller"]

        action = "accept" if decision_char == "#" else "reject"
        r.setex(f"team_room:decision:{tindex}:{tlabel}", 60, action)
        KSR.info(
            f"[TEAM] Decisão '{action}' ({decision_char}) para {caller} "
            f"(tindex={tindex}, tlabel={tlabel})\n"
        )
        KSR.tmx.t_continue(tindex, tlabel, "ksr_resume_team_invite")
        return True

    def _close_team_room(self):
        """Fecha a sala de equipa e liberta eventuais pedidos ainda suspensos."""
        r = self._get_redis()
        if r is None:
            return
        r.set("team_room:open", "0")
        r.set("kpi:volatile:active_team", 0)
        r.delete("team_room:leader_callid")
        r.delete("team_room:leader_contact")

        while True:
            raw = r.lpop("team_room:pending_queue")
            if not raw:
                break
            pending = json.loads(raw)
            tindex = int(pending["tindex"])
            tlabel = int(pending["tlabel"])
            r.setex(f"team_room:decision:{tindex}:{tlabel}", 30, "closed")
            KSR.tmx.t_continue(tindex, tlabel, "ksr_resume_team_invite")

        KSR.info("[TEAM] Sala de equipa encerrada pelo Chefe de Equipa.\n")

    # =========================================================
    # Rota Principal de Pedidos SIP
    # =========================================================
    def ksr_request_route(self, msg):
        method = msg.Method
        r_uri = (KSR.pv.get("$ru") or "").strip()
        from_uri = (KSR.pv.get("$fu") or "").strip().lower()
        from_domain = (KSR.pv.get("$fd") or "").strip().lower()
        to_uri = (KSR.pv.get("$tu") or "").strip().lower()
        to_domain = (KSR.pv.get("$td") or "").strip().lower()
        call_id = (KSR.pv.get("$ci") or "").strip()

        KSR.info(f"[REQ] {method} R-URI={r_uri} | From={from_uri} | To={to_uri}\n")

        # =========================================================
        # US-01: REGISTER / DEREGISTER
        # =========================================================
        if method == "REGISTER":
            if to_domain != self.local_domain or from_domain != self.local_domain:
                KSR.info(f"[US-01] Registo rejeitado (domínio inválido): {to_uri}\n")
                KSR.sl.send_reply(403, f"Forbidden - Domain must be {self.local_domain}")
                return 1

            contact = KSR.hdr.get("Contact") or ""
            KSR.info(f"[US-01] A processar REGISTER/DEREGISTER To={to_uri} Contact={contact}\n")
            KSR.registrar.save("location", 0)
            return 1

        # =========================================================
        # US-04 (PIN) e Sprint 2 (Aprovação # / * pelo Chefe via MESSAGE)
        # =========================================================
        if method == "MESSAGE":
            body = (KSR.pv.get("$rb") or "").strip()

            # 1) Validação de PIN (US-04)
            if to_uri == self.pin_aor or r_uri.lower().startswith(self.pin_aor):
                KSR.info(f"[US-04] Pedido de validação PIN de {from_uri} | body='{body}'\n")
                if body == self.valid_pin:
                    if self._set_pin_validated(from_uri):
                        KSR.sl.send_reply(200, "OK - PIN Validated")
                    else:
                        KSR.sl.send_reply(500, "Internal Server Error - Redis Unavailable")
                    return 1
                KSR.sl.send_reply(403, "Forbidden - Invalid PIN")
                return 1

            # 2) Resposta do Chefe de Equipa (# ou *) para a Sala de Equipa
            if to_uri == self.team_aor or r_uri.lower().startswith(self.team_aor):
                if from_uri != self.team_leader_aor:
                    KSR.sl.send_reply(403, "Forbidden - Only Team Leader Can Decide")
                    return 1

                if body in ("#", "*"):
                    KSR.sl.send_reply(200, "OK - Decision Received")
                    self._process_leader_decision(body)
                    return 1

                KSR.sl.send_reply(400, "Bad Request - Reply with # or *")
                return 1

            KSR.sl.send_reply(403, "Forbidden - Unsupported MESSAGE target")
            return 1

        # =========================================================
        # Suporte opcional a DTMF via SIP INFO (# / * do Chefe)
        # =========================================================
        if method == "INFO":
            if from_uri == self.team_leader_aor:
                body = (KSR.pv.get("$rb") or "").strip()
                if "Signal=#" in body or body == "#":
                    KSR.sl.send_reply(200, "OK")
                    self._process_leader_decision("#")
                    return 1
                if "Signal=*" in body or body == "*":
                    KSR.sl.send_reply(200, "OK")
                    self._process_leader_decision("*")
                    return 1
            if KSR.rr.loose_route() > 0:
                KSR.tm.t_relay()
                return 1
            KSR.sl.send_reply(200, "OK")
            return 1

        # =========================================================
        # Pedidos in-dialog e transacionais: CANCEL, ACK, BYE
        # =========================================================
        if method == "CANCEL":
            if KSR.tm.t_check_trans() > 0:
                KSR.tm.t_relay()
            return 1

        if method in ("ACK", "BYE"):
            if method == "BYE":
                r = self._get_redis()
                leader_cid = r.get("team_room:leader_callid") if r else None

                # Chefe de equipa a encerrar a Sala de Equipa
                if (leader_cid and call_id == leader_cid) or (
                    from_uri == self.team_leader_aor and to_uri == self.team_aor
                ):
                    self._close_team_room()
                elif to_uri == self.team_aor:
                    self._decr_non_negative("kpi:volatile:active_team")
                elif to_uri == self.common_aor:
                    self._decr_non_negative("kpi:volatile:active_common")

            if KSR.rr.loose_route() > 0:
                KSR.info(f"[IN-DIALOG] {method} -> {KSR.pv.get('$du')}\n")
                KSR.tm.t_relay()
                return 1

            if method == "ACK" and KSR.tm.t_check_trans() > 0:
                KSR.tm.t_relay()
                return 1

            if KSR.registrar.lookup("location") == 1:
                KSR.tm.t_relay()
            else:
                KSR.sl.send_reply(404, "Not Found")
            return 1

        # =========================================================
        # INVITE: Sala Comum, Sala de Equipa e Chamadas 1-para-1
        # =========================================================
        if method == "INVITE":
            if KSR.rr.loose_route() > 0:
                KSR.tm.t_relay()
                return 1

            is_common = to_uri == self.common_aor or r_uri.lower().startswith(self.common_aor)
            is_team = to_uri == self.team_aor or r_uri.lower().startswith(self.team_aor)

            # Controlo de acesso (domínio acme.operador ou PIN validado)
            if not self._is_authorized(from_uri, from_domain):
                KSR.info(f"[AUTH] Acesso proibido a {from_uri} para {to_uri}\n")
                if is_common or is_team:
                    self._record_conference_rejection()
                KSR.sl.send_reply(403, "Forbidden - Unauthorized User")
                return 1

            # -----------------------------------------------------
            # US-05: Sala de Conferências Comum (sip:common)
            # -----------------------------------------------------
            if is_common:
                sems_uri = f"sip:common@{self.sems_host}:{self.sems_port}"
                KSR.info(f"[COMMON] Encaminhar {from_uri} para SEMS: {sems_uri}\n")
                KSR.pv.sets("$ru", sems_uri)
                KSR.rr.record_route()
                KSR.tm.t_on_reply("ksr_onreply_route_INVITE")
                KSR.tm.t_on_failure("ksr_failure_route_INVITE")
                KSR.tm.t_relay()
                return 1

            # -----------------------------------------------------
            # SPRINT 2: Sala de Conferências da Equipa (sip:team)
            # -----------------------------------------------------
            if is_team:
                r = self._get_redis()

                # Caso A: Chefe de Equipa abre a sala
                if from_uri == self.team_leader_aor:
                    src_ip = KSR.pv.get("$si")
                    src_port = KSR.pv.get("$sp")
                    from_user = KSR.pv.get("$fU") or "alice"
                    leader_contact = f"sip:{from_user}@{src_ip}:{src_port}"

                    if r is not None:
                        r.set("team_room:leader_contact", leader_contact)
                        r.set("team_room:leader_callid", call_id)

                    sems_uri = f"sip:team@{self.sems_host}:{self.sems_port}"
                    KSR.info(
                        f"[TEAM] Chefe ({from_uri}) a abrir Sala de Equipa -> {sems_uri} "
                        f"| contact={leader_contact}\n"
                    )
                    KSR.pv.sets("$ru", sems_uri)
                    KSR.rr.record_route()
                    KSR.tm.t_on_reply("ksr_onreply_route_INVITE")
                    KSR.tm.t_on_failure("ksr_failure_route_INVITE")
                    KSR.tm.t_relay()
                    return 1

                # Caso B: Outro utilizador autorizado -> sala ainda fechada
                if not self._is_team_room_open():
                    KSR.info(f"[TEAM] Sala fechada: a rejeitar {from_uri} com 480\n")
                    self._record_conference_rejection()
                    KSR.sl.send_reply(480, "Temporarily Unavailable - Team Room Not Open")
                    return 1

                # Caso C: Sala aberta -> suspender INVITE e pedir aprovação ao Chefe
                leader_contact = r.get("team_room:leader_contact") if r else None
                if not leader_contact:
                    self._record_conference_rejection()
                    KSR.sl.send_reply(480, "Temporarily Unavailable - Team Leader Unreachable")
                    return 1

                if KSR.tm.t_newtran() < 0:
                    KSR.sl.send_reply(500, "Internal Server Error")
                    return 1

                # Evita retransmissões do Twinkle enquanto o Chefe decide
                KSR.tm.t_reply(180, "Ringing - Waiting for Team Leader Approval")

                if KSR.tmx.t_suspend() < 0:
                    KSR.err("[TEAM] Falha ao suspender transação INVITE\n")
                    KSR.tm.t_reply(500, "Internal Server Error - Suspend Failed")
                    return 1

                tindex = KSR.pv.get("$T(id_index)")
                tlabel = KSR.pv.get("$T(id_label)")
                payload = json.dumps(
                    {"tindex": int(tindex), "tlabel": int(tlabel), "caller": from_uri}
                )
                r.rpush("team_room:pending_queue", payload)
                KSR.info(
                    f"[TEAM] INVITE de {from_uri} suspenso "
                    f"(tindex={tindex}, tlabel={tlabel})\n"
                )

                self._send_leader_approval_message(leader_contact, from_uri)
                return 1

            # -----------------------------------------------------
            # US-02: Chamada ponto-a-ponto dentro de acme.operador
            # -----------------------------------------------------
            if to_domain != self.local_domain:
                KSR.sl.send_reply(403, f"Forbidden - Cannot route outside {self.local_domain}")
                return 1

            if KSR.registrar.lookup("location") == 1:
                KSR.info(f"[US-02] Lookup sucesso: novo R-URI={KSR.pv.get('$ru')}\n")
                KSR.rr.record_route()
                KSR.tm.t_on_reply("ksr_onreply_route_INVITE")
                KSR.tm.t_on_failure("ksr_failure_route_INVITE")
                KSR.tm.t_relay()
                return 1

            KSR.info(f"[US-02] Destinatário não registado: {to_uri}\n")
            KSR.sl.send_reply(404, "Not Found")
            return 1

        KSR.sl.send_reply(403, "Forbidden Method")
        return 1

    # =========================================================
    # Retoma da Transação INVITE Suspensa (Aprovação # / *)
    # =========================================================
    def ksr_resume_team_invite(self, msg):
        r = self._get_redis()
        tindex = KSR.pv.get("$T(id_index)")
        tlabel = KSR.pv.get("$T(id_label)")
        from_uri = (KSR.pv.get("$fu") or "").strip().lower()

        decision_key = f"team_room:decision:{tindex}:{tlabel}"
        decision = r.get(decision_key) if r else None
        if r:
            r.delete(decision_key)

        KSR.info(
            f"[TEAM RESUME] {from_uri} | decision={decision} "
            f"(tindex={tindex}, tlabel={tlabel})\n"
        )

        if decision == "accept":
            sems_uri = f"sip:team@{self.sems_host}:{self.sems_port}"
            KSR.pv.sets("$ru", sems_uri)
            KSR.rr.record_route()
            KSR.tm.t_on_reply("ksr_onreply_route_INVITE")
            KSR.tm.t_on_failure("ksr_failure_route_INVITE")
            KSR.tm.t_relay()
            return 1

        if decision == "closed":
            self._record_conference_rejection()
            KSR.tm.t_reply(480, "Temporarily Unavailable - Team Room Closed")
            return 1

        # Rejeitado com '*'
        self._record_conference_rejection()
        KSR.tm.t_reply(603, "Decline - Access Denied by Team Leader")
        return 1

    # =========================================================
    # Rotas de Resposta e Falha (KPIs e Abertura da Sala)
    # =========================================================
    def ksr_reply_route(self, msg):
        status = KSR.pv.get("$rs")
        KSR.info(f"[REPLY] Status={status}\n")
        return 1

    def ksr_onreply_route_INVITE(self, msg):
        status = str(KSR.pv.get("$rs") or "")
        from_uri = (KSR.pv.get("$fu") or "").strip().lower()
        to_uri = (KSR.pv.get("$tu") or "").strip().lower()
        KSR.info(f"[ONREPLY INVITE] Status={status} From={from_uri} To={to_uri}\n")

        if status == "200":
            if to_uri == self.common_aor:
                self._record_conference_join("common")
            elif to_uri == self.team_aor:
                if from_uri == self.team_leader_aor:
                    r = self._get_redis()
                    if r is not None:
                        r.set("team_room:open", "1")
                    KSR.info("[TEAM] Sala de Equipa ABERTA (200 OK do SEMS).\n")
                self._record_conference_join("team")
        return 1

    def ksr_failure_route_INVITE(self, msg):
        if KSR.tm.t_is_canceled() > 0:
            KSR.info("[FAILURE INVITE] Transação cancelada pelo UAC\n")
            return 1

        to_uri = (KSR.pv.get("$tu") or "").strip().lower()
        KSR.info(f"[FAILURE INVITE] Falha de rede/servidor para To={to_uri}\n")

        if to_uri in (self.common_aor, self.team_aor):
            self._record_conference_failure()
        return 1

    def ksr_onsend_route(self, msg):
        KSR.info(f"[ONSEND] Type={msg.Type}\n")
        return 1