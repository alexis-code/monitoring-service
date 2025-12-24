from django.db import models


class Service(models.Model):
    class ServiceType(models.TextChoices):
        INTERNET_BANKING = "INTERNET_BANKING", "Banca por Internet"
        MOBILE_BANKING = "MOBILE_BANKING", "Banca Móvil"
        API = "API", "API"
        AUTH = "AUTH", "Autenticación"
        OTHER = "OTHER", "Otro"

    class HttpMethod(models.TextChoices):
        GET = "GET", "GET"
        POST = "POST", "POST"
        PUT = "PUT", "PUT"
        PATCH = "PATCH", "PATCH"
        DELETE = "DELETE", "DELETE"

    name = models.CharField(max_length=120, unique=True)
    service_type = models.CharField(
        max_length=32, choices=ServiceType.choices, default=ServiceType.OTHER
    )

    # Endpoint config
    url = models.URLField(max_length=500)
    method = models.CharField(max_length=8, choices=HttpMethod.choices, default=HttpMethod.GET)

    # Opcional: validaciones
    expected_status_min = models.PositiveSmallIntegerField(default=200)
    expected_status_max = models.PositiveSmallIntegerField(default=399)
    expected_body_contains = models.CharField(max_length=200, blank=True, default="")

    # Scheduling & thresholds
    interval_seconds = models.PositiveIntegerField(default=60)
    timeout_seconds = models.PositiveIntegerField(default=5)
    degraded_threshold_ms = models.PositiveIntegerField(default=2000)

    enabled = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return self.name


class CheckResult(models.Model):
    class Status(models.TextChoices):
        UP = "UP", "UP"
        DEGRADED = "DEGRADED", "DEGRADED"
        DOWN = "DOWN", "DOWN"

    service = models.ForeignKey(Service, on_delete=models.CASCADE, related_name="checks")
    checked_at = models.DateTimeField(db_index=True)

    status = models.CharField(max_length=10, choices=Status.choices)
    response_time_ms = models.PositiveIntegerField(null=True, blank=True)
    http_status = models.PositiveSmallIntegerField(null=True, blank=True)

    error = models.CharField(max_length=300, blank=True, default="")

    class Meta:
        indexes = [
            models.Index(fields=["service", "checked_at"]),
            models.Index(fields=["status", "checked_at"]),
        ]
        ordering = ["-checked_at"]

    def __str__(self) -> str:
        return f"{self.service.name} {self.status} @ {self.checked_at}"
