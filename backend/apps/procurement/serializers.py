# -------------------
# backend/apps/procurement/serializers.py
# -------------------
from rest_framework import serializers
from .models import Offer, OfferDocument, Analysis, ChatMessage


class EvidenceBindingSerializer(serializers.Serializer):
    offer_name = serializers.CharField(max_length=255)
    claimed_permit = serializers.CharField(max_length=255)
    cn_evidence = serializers.JSONField()

    def validate_cn_evidence(self, report):
        import json
        if not isinstance(report, dict) or not isinstance(report.get('qcc_data'), list):
            raise serializers.ValidationError('Expected a CN Evidence JSON report.')
        analysis = report.get('analysis')
        decision = analysis.get('decision') if isinstance(analysis, dict) else None
        if not isinstance(decision, dict) or not isinstance(decision.get('status'), str) or not decision['status']:
            raise serializers.ValidationError('Expected analysis.decision.status.')
        if any(not isinstance(source, dict) for source in report['qcc_data']):
            raise serializers.ValidationError('Evidence sources must be objects.')
        if len(json.dumps(report).encode('utf-8')) > 5 * 1024 * 1024:
            raise serializers.ValidationError('Report must be smaller than 5 MB.')
        return report


class EvidenceImportSerializer(EvidenceBindingSerializer):
    analysis_id = serializers.UUIDField()

class OfferDocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model = OfferDocument
        fields = ['id', 'file', 'original_filename', 'file_size', 'uploaded_at']
        read_only_fields = ['id', 'uploaded_at']

class OfferSerializer(serializers.ModelSerializer):
    documents = OfferDocumentSerializer(many=True, read_only=True)

    class Meta:
        model = Offer
        fields = ['id', 'supplier_name', 'documents', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']

class AnalysisSerializer(serializers.ModelSerializer):
    offers = OfferSerializer(many=True, read_only=True)

    class Meta:
        model = Analysis
        fields = [
            'id', 'offers', 'eval_criteria', 'weights',
            'analysis_data', 'comparison_summary', 'status',
            'error_message', 'created_at', 'updated_at', 'completed_at'
        ]
        read_only_fields = ['id', 'status', 'created_at', 'updated_at', 'completed_at']

class ChatMessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ChatMessage
        fields = ['id', 'role', 'content', 'created_at']
        read_only_fields = ['id', 'created_at']
