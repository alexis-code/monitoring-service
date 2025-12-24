from datetime import datetime
from django.utils import timezone
from django.utils.timezone import make_aware
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from .tasks import run_service_check

from .models import Service, CheckResult
from .serializers import ServiceSerializer, CheckResultSerializer


class ServiceViewSet(viewsets.ModelViewSet):
    queryset = Service.objects.all().order_by("name")
    serializer_class = ServiceSerializer

    @action(detail=True, methods=["get"])
    def checks(self, request, pk=None):
        service = self.get_object()
        qs = service.checks.all()

        # filtros opcionales: ?from=2025-12-01T00:00:00&to=...
        from_ts = request.query_params.get("from")
        to_ts = request.query_params.get("to")
        if from_ts:
            qs = qs.filter(checked_at__gte=make_aware(datetime.fromisoformat(from_ts)))
        if to_ts:
            qs = qs.filter(checked_at__lte=make_aware(datetime.fromisoformat(to_ts)))

        qs = qs.order_by("-checked_at")[:1000]
        return Response(CheckResultSerializer(qs, many=True).data)


class CheckResultViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = CheckResult.objects.select_related("service").all()
    serializer_class = CheckResultSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        service_id = self.request.query_params.get("service_id")
        if service_id:
            qs = qs.filter(service_id=service_id)
        return qs

class RunCheckAPIView(APIView):
    """
    Ejecuta un check manual para un servicio.
    POST /api/v1/services/{id}/run-check/
    """
    def post(self, request, service_id: int):
        # Ejecuta sync (para pruebas). Luego lo haremos async con delay().
        result = run_service_check(service_id)
        return Response(result)


class StatusAPIView(APIView):
    """
    Vista tipo status page:
    GET /api/v1/status/
    Devuelve el último estado de cada servicio (si existe).
    """
    def get(self, request):
        services = Service.objects.filter(enabled=True).order_by("name")
        data = []

        global_status = "UP"

        for s in services:
            last_check = s.checks.order_by("-checked_at").first()
            if last_check:
                st = last_check.status
                if st == "DOWN":
                    global_status = "DOWN"
                elif st == "DEGRADED" and global_status != "DOWN":
                    global_status = "DEGRADED"

                data.append({
                    "id": s.id,
                    "name": s.name,
                    "service_type": s.service_type,
                    "url": s.url,
                    "status": st,
                    "last_checked_at": last_check.checked_at,
                    "response_time_ms": last_check.response_time_ms,
                    "http_status": last_check.http_status,
                    "error": last_check.error,
                })
            else:
                data.append({
                    "id": s.id,
                    "name": s.name,
                    "service_type": s.service_type,
                    "url": s.url,
                    "status": "UNKNOWN",
                    "last_checked_at": None,
                })

        return Response({
            "overall_status": global_status if services.exists() else "UNKNOWN",
            "last_updated": timezone.now(),
            "services": data
        })