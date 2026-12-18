import json
import os
import time
from concurrent import futures
import grpc
import redis

try:
    from pygnmi.spec.v080 import gnmi_pb2, gnmi_pb2_grpc
except ImportError:
    from pygnmi.spec import gnmi_pb2, gnmi_pb2_grpc


REDIS_HOST = os.getenv("REDIS_HOST", "sipnet.redis")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
GNMI_PORT = int(os.getenv("GNMI_PORT", "9339"))


class ConferenceGNMIServicer(gnmi_pb2_grpc.gNMIServicer):
    def __init__(self):
        self.redis = redis.Redis(
            host=REDIS_HOST, port=REDIS_PORT, decode_responses=True
        )

    def _get_int(self, key):
        try:
            val = self.redis.get(key)
            return int(val) if val is not None else 0
        except Exception:
            return 0

    def _read_kpis(self):
        return {
            "persistent": {
                "total-conferences": self._get_int("kpi:persistent:conferences_total"),
                "common-room-conferences": self._get_int("kpi:persistent:conferences_common"),
                "team-room-conferences": self._get_int("kpi:persistent:conferences_team"),
                "failed-conference-attempts": self._get_int("kpi:persistent:conferences_failed"),
                "rejected-conference-attempts": self._get_int("kpi:persistent:conferences_rejected"),
            },
            "non-persistent": {
                "uptime-conferences": self._get_int("kpi:volatile:conferences_total"),
                "uptime-failed-attempts": self._get_int("kpi:volatile:conferences_failed"),
                "uptime-rejected-attempts": self._get_int("kpi:volatile:conferences_rejected"),
                "active-common-participants": self._get_int("kpi:volatile:active_common"),
                "active-team-participants": self._get_int("kpi:volatile:active_team"),
                "team-room-open": self.redis.get("team_room:open") == "1",
            },
        }

    def _resolve_path(self, data, path_elems):
        elems = [e for e in path_elems if e]
        if not elems or elems == ["conference-kpis"]:
            return {"acme-conference-kpis:conference-kpis": data}

        # Remove prefixo conference-kpis se presente
        if elems[0] in ("conference-kpis", "acme-conference-kpis:conference-kpis"):
            elems = elems[1:]

        current = data
        for elem in elems:
            if isinstance(current, dict) and elem in current:
                current = current[elem]
            else:
                return None
        return current

    def _build_update(self, req_path, value):
        if isinstance(value, bool):
            typed = gnmi_pb2.TypedValue(bool_val=value)
        elif isinstance(value, int):
            typed = gnmi_pb2.TypedValue(uint_val=value)
        else:
            typed = gnmi_pb2.TypedValue(
                json_ietf_val=json.dumps(value).encode("utf-8")
            )
        return gnmi_pb2.Update(path=req_path, val=typed)

    def Capabilities(self, request, context):
        model = gnmi_pb2.ModelData(
            name="acme-conference-kpis",
            organization="ACME Operador",
            version="1.0.0",
        )
        return gnmi_pb2.CapabilityResponse(
            supported_models=[model],
            supported_encodings=[gnmi_pb2.JSON_IETF, gnmi_pb2.JSON],
            gNMI_version="0.8.0",
        )

    def Get(self, request, context):
        data = self._read_kpis()
        ts = time.time_ns()
        notifications = []

        paths = list(request.path) or [gnmi_pb2.Path()]
        for p in paths:
            elems = [e.name for e in p.elem]
            val = self._resolve_path(data, elems)
            if val is None:
                context.abort(grpc.StatusCode.NOT_FOUND, f"Path not found: /{'/'.join(elems)}")
            notifications.append(
                gnmi_pb2.Notification(
                    timestamp=ts, update=[self._build_update(p, val)]
                )
            )
        return gnmi_pb2.GetResponse(notification=notifications)

    def Subscribe(self, request_iterator, context):
        for req in request_iterator:
            if not req.HasField("subscribe"):
                continue
            sub_list = req.subscribe
            mode = sub_list.mode

            while context.is_active():
                data = self._read_kpis()
                ts = time.time_ns()
                updates = []
                for sub in sub_list.subscription:
                    elems = [e.name for e in sub.path.elem]
                    val = self._resolve_path(data, elems)
                    if val is not None:
                        updates.append(self._build_update(sub.path, val))

                yield gnmi_pb2.SubscribeResponse(
                    update=gnmi_pb2.Notification(timestamp=ts, update=updates)
                )
                if mode == gnmi_pb2.SubscriptionList.ONCE:
                    yield gnmi_pb2.SubscribeResponse(sync_response=True)
                    return
                time.sleep(3)

    def Set(self, request, context):
        context.abort(grpc.StatusCode.UNIMPLEMENTED, "KPIs are read-only (config false)")


def serve():
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    gnmi_pb2_grpc.add_gNMIServicer_to_server(ConferenceGNMIServicer(), server)
    server.add_insecure_port(f"[::]:{GNMI_PORT}")
    print(f"gNMI server listening on port {GNMI_PORT} (Redis: {REDIS_HOST}:{REDIS_PORT})")
    server.start()
    server.wait_for_termination()


if __name__ == "__main__":
    serve()