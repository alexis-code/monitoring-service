from rest_framework.routers import DefaultRouter
from django.urls import path, include
from .views import ServiceViewSet, CheckResultViewSet, StatusAPIView, RunCheckAPIView

router = DefaultRouter()
router.register(r"services", ServiceViewSet, basename="service")
router.register(r"check-results", CheckResultViewSet, basename="checkresult")

urlpatterns = [
    path("", include(router.urls)),
    path("status/", StatusAPIView.as_view(), name="status"),
    path("services/<int:service_id>/run-check/", RunCheckAPIView.as_view(), name="run-check"),
]
