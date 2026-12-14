# -------------------
# backend/apps/procurement/views.py
# -------------------
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.utils import timezone
from django.conf import settings
import requests
import logging
import json
from django.db import transaction

from .models import Offer, OfferDocument, Analysis, ChatMessage
from .serializers import (
    OfferSerializer, AnalysisSerializer, ChatMessageSerializer,
    EvidenceBindingSerializer, EvidenceImportSerializer,
)

logger = logging.getLogger(__name__)

class ProcurementViewSet(viewsets.ViewSet):
    """Procurement operations viewset"""
    permission_classes = [IsAuthenticated]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.agent_url = settings.AGENT_API_URL

    @action(detail=False, methods=['post'])
    def add_offer(self, request):
        """Add an offer with files"""
        try:
            files = request.FILES.getlist('files')

            if not files:
                return Response(
                    {'error': 'No files provided'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Create offer
            offer = Offer.objects.create(user=request.user)

            # Save documents
            for file in files:
                OfferDocument.objects.create(
                    offer=offer,
                    file=file,
                    original_filename=file.name,
                    file_size=file.size
                )

            # Forward to agent API for staging
            agent_files = []
            for doc in offer.documents.all():
                agent_files.append(('files', (doc.original_filename, doc.file.open('rb'))))

            try:
                agent_response = requests.post(
                    f"{self.agent_url}/api/add-offer",
                    files=agent_files,
                    timeout=60
                )
                agent_response.raise_for_status()
            except Exception as e:
                logger.error(f"Agent API error: {str(e)}")
                # Continue even if agent staging fails
            finally:
                # Close file handles
                for _, (_, file_handle) in agent_files:
                    file_handle.close()

            serializer = OfferSerializer(offer)
            return Response(serializer.data, status=status.HTTP_201_CREATED)

        except Exception as e:
            logger.error(f"Error adding offer: {str(e)}")
            return Response(
                {'error': str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    @action(detail=False, methods=['post'])
    def analyze(self, request):
        """Analyze staged offers"""
        evidence = EvidenceBindingSerializer(data=request.data.get('evidence', []), many=True)
        evidence.is_valid(raise_exception=True)
        names = [item['offer_name'] for item in evidence.validated_data]
        if len(set(names)) != len(names):
            return Response({'error': 'Evidence requires a unique offer_name.'}, status=400)
        try:
            eval_criteria = request.data.get('eval_criteria', '')
            weights = {
                'tco_weight': request.data.get('tco_weight', 25),
                'payment_terms_weight': request.data.get('payment_terms_weight', 10),
                'price_stability_weight': request.data.get('price_stability_weight', 5),
                'lead_time_weight': request.data.get('lead_time_weight', 20),
                'tech_spec_weight': request.data.get('tech_spec_weight', 25),
                'certifications_weight': request.data.get('certifications_weight', 5),
                'incoterms_weight': request.data.get('incoterms_weight', 5),
                'warranty_weight': request.data.get('warranty_weight', 5),
                'delivery_risk_weight': request.data.get('delivery_risk_weight', 10),
                'financial_risk_weight': request.data.get('financial_risk_weight', 10),
                'technical_risk_weight': request.data.get('technical_risk_weight', 10),
                'quality_risk_weight': request.data.get('quality_risk_weight', 10),
                'hse_compliance_risk_weight': request.data.get('hse_compliance_risk_weight', 10),
                'geopolitical_supply_risk_weight': request.data.get('geopolitical_supply_risk_weight', 10),
                'esg_reputation_risk_weight': request.data.get('esg_reputation_risk_weight', 10),
            }

            # Create analysis record
            analysis = Analysis.objects.create(
                user=request.user,
                eval_criteria=eval_criteria,
                weights=weights,
                status='processing'
            )

            # Call agent API
            agent_data = {
                'eval_criteria': eval_criteria,
                'evidence': json.dumps(evidence.validated_data),
                **weights
            }

            try:
                agent_response = requests.post(
                    f"{self.agent_url}/api/analyze",
                    data=agent_data,
                    timeout=300  # 5 minutes for analysis
                )
                agent_response.raise_for_status()
                result = agent_response.json()

                # Update analysis with results
                analysis.analysis_data = result.get('analysis', [])
                analysis.comparison_summary = result.get('comparison_summary', {})
                analysis.status = 'completed'
                analysis.completed_at = timezone.now()
                analysis.save()

                serializer = AnalysisSerializer(analysis)
                return Response(serializer.data, status=status.HTTP_200_OK)

            except requests.exceptions.RequestException as e:
                analysis.status = 'failed'
                analysis.error_message = str(e)
                analysis.save()

                return Response(
                    {'error': f'Agent API error: {str(e)}'},
                    status=400 if e.response is not None and e.response.status_code == 400 else 502
                )

        except Exception as e:
            logger.error(f"Error during analysis: {str(e)}")
            return Response(
                {'error': str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    @action(detail=False, methods=['get'])
    def analysis_results(self, request):
        """Get user's analysis results"""
        analyses = Analysis.objects.filter(user=request.user)
        serializer = AnalysisSerializer(analyses, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=['post'])
    def evidence(self, request):
        """Review and persist evidence against one offer in the caller's analysis."""
        serializer = EvidenceImportSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = dict(serializer.validated_data)
        analysis_id = values.pop('analysis_id')
        with transaction.atomic():
            analysis = Analysis.objects.select_for_update().filter(id=analysis_id, user=request.user, status='completed').first()
            if analysis is None:
                return Response({'error': 'Completed analysis not found.'}, status=404)
            offers = analysis.analysis_data
            if not isinstance(offers, list) or sum(offer.get('offer_name') == values['offer_name'] for offer in offers if isinstance(offer, dict)) != 1:
                return Response({'error': 'Evidence must identify exactly one offer.'}, status=400)
            try:
                response = requests.post(
                    f'{self.agent_url}/api/review-evidence',
                    json={'analysis': offers, 'comparison_summary': analysis.comparison_summary, 'evidence': [values]},
                    timeout=30,
                )
                response.raise_for_status()
                reviewed = response.json()
                analysis.analysis_data = reviewed['analysis']
                analysis.comparison_summary = reviewed['comparison_summary']
                analysis.save(update_fields=['analysis_data', 'comparison_summary', 'updated_at'])
                return Response(AnalysisSerializer(analysis).data)
            except requests.exceptions.RequestException as error:
                return Response({'error': 'Evidence review service unavailable; evidence was not saved.'}, status=400 if error.response is not None and error.response.status_code == 400 else 502)

    @action(detail=False, methods=['post'])
    def chat(self, request):
        """Chat with AI about analysis"""
        try:
            message = request.data.get('message', '')
            analysis_id = request.data.get('analysis_id')

            analysis = None
            if analysis_id:
                analysis = Analysis.objects.filter(id=analysis_id, user=request.user, status='completed').first()
                if analysis is None:
                    return Response({'error': 'Completed analysis not found.'}, status=404)

            if not message:
                return Response(
                    {'error': 'Message is required'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Call agent API
            agent_response = requests.post(
                f"{self.agent_url}/api/chat",
                json={'message': message, 'analysis': analysis.analysis_data if analysis else []},
                timeout=60
            )
            agent_response.raise_for_status()
            result = agent_response.json()

            # Save chat messages if analysis_id provided
            if analysis_id:
                try:
                    analysis = Analysis.objects.get(id=analysis_id, user=request.user)
                    ChatMessage.objects.create(
                        analysis=analysis,
                        role='user',
                        content=message
                    )
                    ChatMessage.objects.create(
                        analysis=analysis,
                        role='assistant',
                        content=result.get('content', '')
                    )
                except Analysis.DoesNotExist:
                    pass

            return Response(result, status=status.HTTP_200_OK)

        except Exception as e:
            logger.error(f"Chat error: {str(e)}")
            return Response(
                {'error': str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    @action(detail=False, methods=['delete'])
    def clear_offers(self, request):
        """Clear agent's staged offers"""
        try:
            requests.delete(f"{self.agent_url}/api/clear-offers", timeout=30)
            return Response({'message': 'Offers cleared'}, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @action(detail=False, methods=['get'])
    def staged_offers(self, request):
        """Get agent's staged offers"""
        try:
            response = requests.get(f"{self.agent_url}/api/staged-offers", timeout=30)
            response.raise_for_status()
            return Response(response.json(), status=status.HTTP_200_OK)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
