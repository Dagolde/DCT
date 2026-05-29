from rest_framework.views import APIView
from rest_framework.response import Response
from django.db.models import Count, Max, Q
from django.db.models.functions import TruncDate, TruncWeek, TruncMonth
from common.permissions import IsOrgAdminOrUser, HasRolePermission


class AdminAnalyticsView(APIView):
    """GET /api/admin/analytics/ — summary counters from Redis cache or DB."""
    permission_classes = [IsOrgAdminOrUser, HasRolePermission("analytics")]

    def get(self, request):
        from django.core.cache import cache
        from apps.submissions.models import FormSubmission
        org = request.user.organization
        cache_key = f"analytics_summary_{org.id}"
        cached = cache.get(cache_key)
        if cached:
            summary = dict(cached)
        else:
            qs = FormSubmission.objects.filter(organization=org, is_archived=False)
            counts = {row["status"]: row["total"] for row in qs.values("status").annotate(total=Count("id"))}
            summary = {
                "total_submissions": sum(counts.values()),
                "accepted": counts.get("accepted", 0),
                "rejected": counts.get("rejected", 0),
                "pending": counts.get("synced", 0),
            }
            cache.set(cache_key, summary, timeout=120)
        summary["total_agents"] = org.users.filter(user_type="agent").count()
        summary["active_agents"] = org.users.filter(user_type="agent", is_active=True).count()
        summary["total_forms"] = org.forms.count()
        return Response(summary)


class PerFormAnalyticsView(APIView):
    """GET /api/admin/analytics/per-form/"""
    permission_classes = [IsOrgAdminOrUser, HasRolePermission("analytics")]

    def get(self, request):
        from apps.submissions.models import FormSubmission
        org = request.user.organization
        data = (
            FormSubmission.objects.filter(organization=org, is_archived=False)
            .values("form__id", "form__title")
            .annotate(
                total=Count("id"),
                accepted=Count("id", filter=Q(status="accepted")),
            )
        )
        result = []
        for row in data:
            total = row["total"] or 0
            accepted = row["accepted"] or 0
            result.append({
                "form_id": str(row["form__id"]),
                "form_title": row["form__title"],
                "total": total,
                "accepted": accepted,
                "acceptance_rate": round((accepted / total * 100), 1) if total > 0 else 0.0,
            })
        return Response(result)


class PerAgentAnalyticsView(APIView):
    """GET /api/admin/analytics/per-agent/"""
    permission_classes = [IsOrgAdminOrUser, HasRolePermission("analytics")]

    def get(self, request):
        from apps.submissions.models import FormSubmission
        org = request.user.organization
        data = (
            FormSubmission.objects.filter(organization=org, is_archived=False)
            .values("agent__id", "agent__first_name", "agent__last_name")
            .annotate(total=Count("id"), last_activity=Max("submitted_at"))
        )
        result = [
            {
                "agent_id": str(row["agent__id"]),
                "agent_name": f"{row['agent__first_name']} {row['agent__last_name']}",
                "total": row["total"],
                "last_activity": row["last_activity"],
            }
            for row in data
        ]
        return Response(result)


class TimeSeriesAnalyticsView(APIView):
    """GET /api/admin/analytics/time-series/?granularity=daily|weekly|monthly"""
    permission_classes = [IsOrgAdminOrUser, HasRolePermission("analytics")]

    def get(self, request):
        from apps.submissions.models import FormSubmission
        org = request.user.organization
        qs = FormSubmission.objects.filter(
            organization=org, is_archived=False, submitted_at__isnull=False
        )
        p = request.query_params
        if p.get("form_id"):   qs = qs.filter(form_id=p["form_id"])
        if p.get("agent_id"):  qs = qs.filter(agent_id=p["agent_id"])
        if p.get("date_from"): qs = qs.filter(submitted_at__date__gte=p["date_from"])
        if p.get("date_to"):   qs = qs.filter(submitted_at__date__lte=p["date_to"])
        if p.get("status"):    qs = qs.filter(status=p["status"])
        granularity = p.get("granularity", "daily")
        trunc_fn = {"daily": TruncDate, "weekly": TruncWeek, "monthly": TruncMonth}.get(granularity, TruncDate)
        data = (
            qs.annotate(period=trunc_fn("submitted_at"))
            .values("period")
            .annotate(count=Count("id"))
            .order_by("period")
        )
        return Response([{"period": row["period"], "count": row["count"]} for row in data])
