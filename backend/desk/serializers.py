from rest_framework import serializers
from . import services
from .models import Customer, KnowledgeArticle, Macro, Message, Ticket


class CustomerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Customer
        fields = ["id", "name", "email", "city"]


class MessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Message
        fields = ["id", "kind", "author", "body", "created_at"]


class TicketListSerializer(serializers.ModelSerializer):
    customer = CustomerSerializer(read_only=True)
    preview = serializers.SerializerMethodField()
    # Assignee is a real user now; expose display name + username.
    assignee = serializers.SerializerMethodField()
    assignee_username = serializers.SerializerMethodField()
    sla = serializers.SerializerMethodField()

    class Meta:
        model = Ticket
        fields = ["id", "subject", "preview", "category", "priority", "status",
                  "sentiment", "assignee", "assignee_username", "customer",
                  "created_at", "resolved_at",
                  "predicted_category", "predicted_priority", "prediction_confidence",
                  "sla", "csat_rating", "csat_comment"]

    def get_preview(self, obj):
        return obj.body[:110]

    def get_assignee(self, obj):
        return obj.assignee_name

    def get_assignee_username(self, obj):
        return obj.assignee.username if obj.assignee_id else ""

    def get_sla(self, obj):
        return services.sla_state(obj)


class TicketDetailSerializer(TicketListSerializer):
    messages = MessageSerializer(many=True, read_only=True)
    resolution_hours = serializers.ReadOnlyField()

    class Meta(TicketListSerializer.Meta):
        fields = TicketListSerializer.Meta.fields + [
            "body", "messages", "resolution_hours",
            "ai_suggestions_generated", "ai_suggestions_used"]


class KnowledgeArticleSerializer(serializers.ModelSerializer):
    class Meta:
        model = KnowledgeArticle
        fields = ["id", "title", "category", "body", "updated_at", "indexed_at"]


class MacroSerializer(serializers.ModelSerializer):
    class Meta:
        model = Macro
        fields = ["id", "title", "body", "category", "created_at"]
