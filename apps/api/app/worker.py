"""Worker: roda a cada 60 s (processo separado). Todas as etapas são idempotentes."""
import logging
import time

from sqlmodel import Session

from app.core.clock import utcnow
from app.core.config import get_settings
from app.core.db import engine
from app.services import alerts, health, occurrences

log = logging.getLogger("tobem.worker")


def run_once(session: Session, sender: alerts.PushSender | None = None) -> dict:
    now = utcnow()
    sender = sender or alerts.default_sender()
    result = {}
    # Cada etapa tem a própria transação: uma falha não impede as outras.
    for name, step in (
        ("materialized", lambda: occurrences.materialize(session, now)),
        ("escalated", lambda: occurrences.escalate_overdue(session, now)),
        ("silent_devices", lambda: health.detect_silent_devices(session, now)),
        ("alerts_sent", lambda: alerts.dispatch_pending(session, sender, now)),
    ):
        try:
            result[name] = step()
            session.commit()
        except Exception:  # noqa: BLE001
            session.rollback()
            log.exception("etapa %s falhou", name)
            result[name] = "erro"
    return result


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    get_settings().assert_safe()
    interval = get_settings().worker_interval_s
    log.info("worker iniciado (a cada %s s)", interval)
    while True:
        with Session(engine) as session:
            log.info("ciclo: %s", run_once(session))
        time.sleep(interval)


if __name__ == "__main__":
    main()
