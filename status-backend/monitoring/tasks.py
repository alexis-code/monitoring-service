import time
import requests
from celery import shared_task
from django.utils import timezone

from .models import Service, CheckResult


def _evaluate_status(service: Service, http_status: int | None, elapsed_ms: int | None, error: str) -> str:
    """
    Reglas básicas:
    - DOWN: excepción/timeout o http_status fuera de rango esperado
    - DEGRADED: OK pero latencia supera umbral o body contiene algo inesperado (opcional futuro)
    - UP: ok dentro de umbral
    """
    if error:
        return CheckResult.Status.DOWN

    if http_status is None:
        return CheckResult.Status.DOWN

    if not (service.expected_status_min <= http_status <= service.expected_status_max):
        return CheckResult.Status.DOWN

    if elapsed_ms is not None and elapsed_ms > service.degraded_threshold_ms:
        return CheckResult.Status.DEGRADED

    return CheckResult.Status.UP


@shared_task(bind=True, autoretry_for=(), retry_backoff=False)
def run_service_check(self, service_id: int) -> dict:
    service = Service.objects.get(id=service_id, enabled=True)

    checked_at = timezone.now()
    start = time.perf_counter()

    http_status = None
    error = ""
    elapsed_ms = None

    try:
        # Por ahora soportamos GET/POST sencillo.
        method = service.method.upper()
        timeout = service.timeout_seconds

        resp = requests.request(method, service.url, timeout=timeout)
        http_status = resp.status_code

        elapsed_ms = int((time.perf_counter() - start) * 1000)

        # Validación simple de contenido si se configuró expected_body_contains
        if service.expected_body_contains:
            if service.expected_body_contains not in resp.text:
                error = f'Body no contiene "{service.expected_body_contains}"'

    except requests.exceptions.Timeout:
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        error = "Timeout"
    except requests.exceptions.RequestException as e:
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        error = f"RequestException: {str(e)[:250]}"

    status = _evaluate_status(service, http_status, elapsed_ms, error)

    CheckResult.objects.create(
        service=service,
        checked_at=checked_at,
        status=status,
        response_time_ms=elapsed_ms,
        http_status=http_status,
        error=error,
    )

    return {
        "service_id": service.id,
        "service_name": service.name,
        "checked_at": checked_at.isoformat(),
        "status": status,
        "response_time_ms": elapsed_ms,
        "http_status": http_status,
        "error": error,
    }
