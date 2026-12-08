import uuid
from datetime import datetime, timezone
from datetime import time as dtime

from fastapi.testclient import TestClient
from sqlmodel import Session

from app.core import clock
from app.models import Elder
from app.services import occurrences

LOCAL_DATE = "2026-12-04"  # "hoje" nos testes (08:00 em São Paulo)


def at(hour: int, minute: int = 0, day: int = 4) -> datetime:
    """Instante UTC de 2026-12-<day> às hour:minute UTC."""
    return datetime(2026, 12, day, hour, minute, tzinfo=timezone.utc)


def fam(user_id: uuid.UUID) -> dict:
    return {"Authorization": f"Bearer dev:{user_id}"}


def dev(token: str) -> dict:
    return {"Authorization": f"Device {token}"}


class FakeSender:
    def __init__(self, fail: bool = False):
        self.sent: list[dict] = []
        self.fail = fail

    def send(self, token, title, body, data, urgent):
        if self.fail:
            raise RuntimeError("rede fora do ar")
        self.sent.append({"token": token, "title": title, "body": body, "data": data, "urgent": urgent})


class World:
    """Uma família (Ana, admin) e um idoso (Maria) com check-in às 09:00 em São Paulo.

    A família não escolhe o horário (D21): a primeira agenda é criada direto pelo serviço, como se o idoso
    a tivesse escolhido (mesma regra de `valid_from`, sem alerta, sem celular). `checkin_time=None` cria o
    idoso sem agenda, como ele fica até responder o questionário.
    """

    def __init__(self, client: TestClient, checkin_time: str | None = "09:00", name: str = "Maria"):
        self.client = client
        self.ana = uuid.uuid4()
        r = client.post("/v1/family/profile", json={"display_name": "Ana"}, headers=fam(self.ana))
        assert r.status_code == 200, r.text
        client.put("/v1/family/push-token", json={"push_token": "ExponentPushToken[ana]"}, headers=fam(self.ana))
        r = client.post("/v1/family/elders", json={"display_name": name}, headers=fam(self.ana))
        assert r.status_code == 201, r.text
        self.elder_id = r.json()["id"]
        self.schedule_id: str | None = None
        if checkin_time is not None:
            self.schedule_id = self._first_schedule(checkin_time)
        self.token: str | None = None

    def _first_schedule(self, checkin_time: str) -> str:
        with Session(self.client.app.state.test_engine) as session:
            schedule = occurrences.replace_checkin_schedule(
                session,
                session.get(Elder, uuid.UUID(self.elder_id)),
                local_time=dtime.fromisoformat(checkin_time),
                days_of_week=occurrences.ALL_DAYS,
                user_id=self.ana,
                now=clock.utcnow(),
            )
            session.commit()
            return str(schedule.id)

    def pair(self, accept_terms: bool = True) -> str:
        code = self.client.post(f"/v1/family/elders/{self.elder_id}/pairing-codes", headers=fam(self.ana)).json()["code"]
        r = self.client.post("/v1/device/pair", json={"code": code, "platform": "android", "model": "SM-A145M"})
        assert r.status_code == 200, r.text
        self.token = r.json()["device_token"]
        if accept_terms:
            self.consent()
        return self.token

    def consent(self) -> None:
        r = self.client.post(
            "/v1/device/consent",
            json={"terms_version": "2026-12-01", "text_hash": "abcdef1234567890", "accepted_at": clock.utcnow().isoformat()},
            headers=dev(self.token),
        )
        assert r.status_code == 204, r.text

    def set_pronoun(self, pronoun: str | None):
        return self.client.patch("/v1/device/elder", json={"pronoun": pronoun}, headers=dev(self.token))

    def set_wake_time(self, local_time: str, **extra):
        """O idoso escolhe ou muda a hora em que acorda, pelo celular."""
        return self.client.put(
            "/v1/device/checkin-schedule", json={"local_time": local_time, **extra}, headers=dev(self.token)
        )

    def answer(self, answer: str = "ok", event_id: uuid.UUID | None = None, **extra):
        body = {
            "client_event_id": str(event_id or uuid.uuid4()),
            "schedule_id": self.schedule_id,
            "local_date": LOCAL_DATE,
            "answer": answer,
            "answered_at": clock.utcnow().isoformat(),
            "source": "alarm",
            "attempt": 1,
            **extra,
        }
        return self.client.post("/v1/device/answers", json=body, headers=dev(self.token))

    def today(self) -> dict:
        r = self.client.get(f"/v1/family/elders/{self.elder_id}", headers=fam(self.ana))
        assert r.status_code == 200, r.text
        return r.json()["today"]
