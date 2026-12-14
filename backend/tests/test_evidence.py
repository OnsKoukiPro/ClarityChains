import json
from pathlib import Path
import sys
from unittest.mock import Mock, patch

from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIClient
import requests
from apps.procurement.models import Analysis

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'agent'))
from evidence_policy import review_analysis

REPORT = json.loads((ROOT / 'frontend/tests/fixtures/partial-licence.json').read_text(encoding='utf-8'))
WARNING = 'DEMO-303 unverified. Request the permit and check its scope and validity before award.'


class EvidencePersistenceTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('owner')
        self.other = User.objects.create_user('other')
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.analysis = Analysis.objects.create(user=self.user, status='completed', analysis_data=[
            {'offer_name': 'Offer 1', 'supplier_name': 'Fictional Bidder', 'total_weighted_score': 95, 'recommendation': 'Best Offer'},
            {'offer_name': 'Offer 2', 'supplier_name': 'Other Bidder', 'total_weighted_score': 90, 'recommendation': 'Alternative'},
        ], comparison_summary={'ai_insights': 'UNSUPPORTED COMPLIANCE CLAIM'})
        self.payload = {'analysis_id': str(self.analysis.id), 'offer_name': 'Offer 1', 'claimed_permit': 'DEMO-303', 'cn_evidence': REPORT}

    def review_response(self, url, **kwargs):
        self.assertEqual(url, 'http://offline-agent/api/review-evidence')
        data = kwargs['json']
        result = review_analysis(data['analysis'], data['comparison_summary'], data['evidence'])
        return Mock(json=Mock(return_value=result))

    @patch('apps.procurement.views.requests.post')
    def test_owned_evidence_survives_save_reload_and_chat(self, post):
        post.side_effect = self.review_response
        response = self.client.post('/api/procurement/evidence/', self.payload, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.analysis.refresh_from_db()
        self.assertIn(WARNING, self.analysis.analysis_data[0]['evidence_warnings'])
        self.assertEqual(self.analysis.analysis_data[0]['total_weighted_score'], 95)
        self.assertEqual(self.analysis.analysis_data[0]['recommendation'], 'Best Offer')
        self.assertNotIn('cn_evidence', self.analysis.analysis_data[1])
        self.assertNotIn('UNSUPPORTED COMPLIANCE CLAIM', json.dumps(self.analysis.comparison_summary))
        loaded = self.client.get('/api/procurement/analysis_results/')
        self.assertIn(WARNING, json.dumps(loaded.data))
        post.side_effect = None
        post.return_value = Mock(json=Mock(return_value={'role': 'assistant', 'content': WARNING}))
        chat = self.client.post('/api/procurement/chat/', {'analysis_id': str(self.analysis.id), 'message': 'Can I award?'}, format='json')
        self.assertEqual(chat.status_code, 200)
        self.assertEqual(post.call_args.kwargs['json']['analysis'], self.analysis.analysis_data)

    @patch('apps.procurement.views.requests.post')
    def test_other_user_cannot_modify_or_chat_with_analysis(self, post):
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.post('/api/procurement/evidence/', self.payload, format='json').status_code, 404)
        self.assertEqual(self.client.post('/api/procurement/chat/', {'analysis_id': str(self.analysis.id), 'message': 'Read it'}, format='json').status_code, 404)
        self.assertEqual(self.client.get('/api/procurement/analysis_results/').data, [])
        post.assert_not_called()

    @patch('apps.procurement.views.requests.post')
    def test_invalid_report_and_unknown_offer_rejected(self, post):
        for changes in ({'cn_evidence': {}}, {'offer_name': 'Missing'}, {'claimed_permit': ''}):
            response = self.client.post('/api/procurement/evidence/', {**self.payload, **changes}, format='json')
            self.assertEqual(response.status_code, 400)
        post.assert_not_called()

    @patch('apps.procurement.views.requests.post', side_effect=requests.exceptions.ConnectionError('offline'))
    def test_service_failure_does_not_save(self, post):
        response = self.client.post('/api/procurement/evidence/', self.payload, format='json')
        self.assertEqual(response.status_code, 502)
        self.analysis.refresh_from_db()
        self.assertNotIn('cn_evidence', self.analysis.analysis_data[0])

    @patch('apps.procurement.views.requests.post')
    def test_analyze_forwards_binding_and_saves_returned_evidence(self, post):
        item = {key: value for key, value in self.payload.items() if key != 'analysis_id'}
        reviewed = review_analysis(self.analysis.analysis_data, bindings=[item])
        post.return_value = Mock(json=Mock(return_value=reviewed))
        response = self.client.post('/api/procurement/analyze/', {'evidence': [item]}, format='json')
        self.assertEqual(response.status_code, 200, response.data)
        self.assertEqual(json.loads(post.call_args.kwargs['data']['evidence']), [item])
        self.assertIn(WARNING, json.dumps(response.data['analysis_data']))

    def test_authentication_required(self):
        self.client = APIClient()
        self.assertIn(self.client.post('/api/procurement/evidence/', self.payload, format='json').status_code, (401, 403))
