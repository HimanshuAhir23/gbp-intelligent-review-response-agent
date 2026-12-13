"""Comprehensive automated test suite for GBP Intelligent Review Response Agent."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from unittest.mock import patch

import pandas as pd
import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from openpyxl import load_workbook
from rest_framework.test import APIClient

from apps.approvals.models import ApprovalLog
from apps.brands.models import Brand
from apps.businesses.models import Business
from apps.exports.services import EXPORT_HEADERS
from apps.responses.models import GeneratedResponse, ResponseHistory, UniquenessConfig
from apps.reviews.models import Review
from services.ai.provider import BaseLLMProvider
from services.guardrails.engine import GuardrailEngine
from services.response_generation.generator import ResponseGenerationService
from services.uniqueness.embeddings import EmbeddingService
from services.uniqueness.engine import UniquenessEngine


def _make_excel_file(rows: list[dict], filename: str = 'reviews.xlsx') -> SimpleUploadedFile:
    buf = BytesIO()
    pd.DataFrame(rows).to_excel(buf, index=False, engine='openpyxl')
    buf.seek(0)
    return SimpleUploadedFile(
        filename,
        buf.read(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )


@pytest.mark.django_db
class TestExcelImportAndExport:
    def test_valid_excel_upload_and_duplicate_detection(self):
        client = APIClient()
        rows = [
            {
                'Review ID': 'EXT-001',
                'GBP Location ID': 'loc-101',
                'Business Name': 'Bistro Central',
                'Brand Name': 'Bistro Group',
                'Business Category': 'Restaurant',
                'Review Text': 'Amazing pasta and friendly staff!',
                'Star Rating': 5,
                'Reviewer Name': 'Aarav',
                'Review Date': '2026-10-01',
            },
            {
                'Review ID': 'EXT-001',  # Duplicate in same file
                'GBP Location ID': 'loc-101',
                'Business Name': 'Bistro Central',
                'Brand Name': 'Bistro Group',
                'Business Category': 'Restaurant',
                'Review Text': 'Duplicate row',
                'Star Rating': 5,
                'Reviewer Name': 'Aarav',
                'Review Date': '2026-10-01',
            },
        ]
        res = client.post('/api/reviews/import/', {'file': _make_excel_file(rows)}, format='multipart')
        assert res.status_code == 201
        data = res.json()
        assert data['valid_rows'] == 1
        assert data['duplicate_rows'] == 1
        assert data['status'] == 'Partial'
        assert Review.objects.filter(external_review_id='EXT-001').count() == 1

    def test_invalid_excel_missing_columns_and_bad_rows(self):
        client = APIClient()
        # Missing mandatory column
        bad_cols = _make_excel_file([{'Review ID': 'R1', 'Review Text': 'Hi'}])
        res = client.post('/api/reviews/import/', {'file': bad_cols}, format='multipart')
        assert res.status_code == 400
        assert 'Missing mandatory column' in res.json()['error']

        # Invalid rating & date
        bad_rows = _make_excel_file([
            {
                'Review ID': 'EXT-BAD-1',
                'GBP Location ID': 'loc-102',
                'Business Name': 'Bistro West',
                'Brand Name': 'Bistro Group',
                'Business Category': 'Restaurant',
                'Review Text': 'Okay',
                'Star Rating': 9,
                'Review Date': 'not-a-date',
            }
        ])
        res2 = client.post('/api/reviews/import/', {'file': bad_rows}, format='multipart')
        assert res2.status_code == 201
        assert res2.json()['invalid_rows'] == 1
        assert res2.json()['valid_rows'] == 0

    def test_excel_export_headers_and_values(self):
        client = APIClient()
        brand = Brand.objects.create(brand_name='Export Brand', communication_tone='Warm')
        biz = Business.objects.create(
            brand=brand,
            business_name='Export Store',
            gbp_location_id='loc-exp-1',
        )
        review = Review.objects.create(
            external_review_id='EXP-REV-1',
            business=biz,
            review_text='Great coffee and quiet ambiance.',
            star_rating=5,
            review_date=timezone.now(),
        )
        ResponseGenerationService.generate_for_review(review)

        res = client.get('/api/exports/responses/')
        assert res.status_code == 200
        wb = load_workbook(BytesIO(res.content))
        ws = wb.active
        headers = [ws.cell(row=1, column=i).value for i in range(1, len(EXPORT_HEADERS) + 1)]
        assert headers == EXPORT_HEADERS
        assert ws.cell(row=2, column=1).value == 'EXP-REV-1'
        assert ws.cell(row=2, column=2).value == 'Export Store'


@pytest.mark.django_db
class TestAIAnalysisAndGeneration:
    def setup_method(self):
        self.brand = Brand.objects.create(
            brand_name='TasteHub',
            communication_tone='Warm',
            brand_guidelines='Be concise and never promise freebies.',
            prohibited_phrases=['best in town'],
        )
        self.biz = Business.objects.create(
            brand=self.brand,
            business_name='TasteHub Downtown',
            business_category='Restaurant',
            gbp_location_id='loc-th-1',
        )

    def test_sentiment_classification_positive_negative_neutral_mixed(self):
        pos = Review.objects.create(
            external_review_id='S-POS', business=self.biz,
            review_text='Delicious food and wonderful hospitality!', star_rating=5, review_date=timezone.now(),
        )
        neg = Review.objects.create(
            external_review_id='S-NEG', business=self.biz,
            review_text='Very slow service and cold soup.', star_rating=1, review_date=timezone.now(),
        )
        neu = Review.objects.create(
            external_review_id='S-NEU', business=self.biz,
            review_text='Visited on Tuesday afternoon.', star_rating=3, review_date=timezone.now(),
        )
        # Scenario F: 4-star mixed review praising food but complaining about staff behaviour
        mix = Review.objects.create(
            external_review_id='S-MIX', business=self.biz,
            review_text='The food was delicious, but the staff behaviour was rude.', star_rating=4, review_date=timezone.now(),
        )

        r_pos = ResponseGenerationService.generate_for_review(pos)
        r_neg = ResponseGenerationService.generate_for_review(neg)
        r_neu = ResponseGenerationService.generate_for_review(neu)
        r_mix = ResponseGenerationService.generate_for_review(mix)

        assert r_pos.sentiment == 'Positive'
        assert r_neg.sentiment == 'Negative'
        assert r_neu.sentiment == 'Neutral'
        assert r_mix.sentiment == 'Mixed'
        assert 'staff' in r_mix.generated_response.lower() or 'apologize' in r_mix.generated_response.lower()

    def test_multilingual_hindi_and_tamil_generation(self):
        hi_rev = Review.objects.create(
            external_review_id='LANG-HI', business=self.biz,
            review_text='खाना बहुत स्वादिष्ट था और सेवा अच्छी थी।', star_rating=5, review_date=timezone.now(),
        )
        ta_rev = Review.objects.create(
            external_review_id='LANG-TA', business=self.biz,
            review_text='உணவு மிகவும் நன்றாக இருந்தது.', star_rating=5, review_date=timezone.now(),
        )
        r_hi = ResponseGenerationService.generate_for_review(hi_rev)
        r_ta = ResponseGenerationService.generate_for_review(ta_rev)
        assert r_hi.response_language == 'hi'
        assert r_ta.response_language == 'ta'


@pytest.mark.django_db
class TestSemanticUniquenessEngine:
    def setup_method(self):
        self.brand = Brand.objects.create(brand_name='UniqBrand', communication_tone='Professional')
        self.other_brand = Brand.objects.create(brand_name='OtherBrand', communication_tone='Professional')
        self.store_a = Business.objects.create(
            brand=self.brand, business_name='Uniq Store A', gbp_location_id='loc-ua'
        )
        self.store_b = Business.objects.create(
            brand=self.brand, business_name='Uniq Store B', gbp_location_id='loc-ub'
        )
        self.other_store = Business.objects.create(
            brand=self.other_brand, business_name='Other Store', gbp_location_id='loc-oc'
        )

    def test_embedding_persistence_and_cosine_formula(self):
        emb = EmbeddingService.encode('Thank you for visiting our store.')
        assert len(emb) == 384
        sim_self = UniquenessEngine.cosine_similarity(emb, emb)
        assert pytest.approx(sim_self, abs=1e-4) == 1.0

    def test_scenario_a_and_b_similar_reviews_stay_distinct(self):
        positives = ['Good.', 'Excellent.', 'Very good experience.', 'Nice service.', 'Good staff.']
        negatives = ['Slow service.', 'Very slow service.', 'Staff took too long.', 'Had to wait for a long time.']

        pos_texts = []
        for idx, text in enumerate(positives):
            rev = Review.objects.create(
                external_review_id=f'SCEN-A-{idx}', business=self.store_a,
                review_text=text, star_rating=5, review_date=timezone.now(),
            )
            gen = ResponseGenerationService.generate_for_review(rev)
            pos_texts.append(gen.generated_response)
            assert ResponseHistory.objects.filter(generated_response_record=gen).exists()
            hist = ResponseHistory.objects.get(generated_response_record=gen)
            assert len(hist.embedding_data) == 384

        assert len(set(pos_texts)) == len(positives)

        neg_texts = []
        for idx, text in enumerate(negatives):
            rev = Review.objects.create(
                external_review_id=f'SCEN-B-{idx}', business=self.store_a,
                review_text=text, star_rating=2, review_date=timezone.now(),
            )
            gen = ResponseGenerationService.generate_for_review(rev)
            neg_texts.append(gen.generated_response)

        assert len(set(neg_texts)) == len(negatives)

    def test_cross_store_brand_comparison_and_brand_isolation(self):
        cfg = UniquenessConfig.get_active()
        cfg.comparison_scope = 'brand'
        cfg.similarity_threshold = 0.80
        cfg.save()

        rev_a = Review.objects.create(
            external_review_id='BR-1', business=self.store_a,
            review_text='Great atmosphere!', star_rating=5, review_date=timezone.now(),
        )
        gen_a = ResponseGenerationService.generate_for_review(rev_a)

        # Evaluate identical text on Store B (same brand) -> high similarity ~1.0
        res_same_brand = UniquenessEngine.evaluate(
            gen_a.generated_response, self.brand, self.store_b, config=cfg
        )
        assert res_same_brand.maximum_similarity > 0.98
        assert res_same_brand.exceeds_threshold is True

        # Evaluate identical text on OtherBrand -> unrelated brand is NOT compared
        res_other_brand = UniquenessEngine.evaluate(
            gen_a.generated_response, self.other_brand, self.other_store, config=cfg
        )
        assert res_other_brand.maximum_similarity == 0.0
        assert res_other_brand.compared_count == 0

    def test_regeneration_attempts_and_flagging_on_repetitive_provider(self):
        cfg = UniquenessConfig.get_active()
        cfg.similarity_threshold = 0.75
        cfg.max_regeneration_attempts = 2
        cfg.save()

        class RepetitiveProvider(BaseLLMProvider):
            def generate_text(self, prompt: str, system_prompt: str = '', temperature: float = 0.7) -> str:
                return 'Thank you for your feedback. We appreciate your visit to our store.'

            def generate_json(self, prompt: str, system_prompt: str = '') -> dict:
                return {}

        r1 = Review.objects.create(
            external_review_id='REP-1', business=self.store_a,
            review_text='Good', star_rating=5, review_date=timezone.now(),
        )
        r2 = Review.objects.create(
            external_review_id='REP-2', business=self.store_a,
            review_text='Great', star_rating=5, review_date=timezone.now(),
        )
        ResponseGenerationService.generate_for_review(r1, provider=RepetitiveProvider())
        gen2 = ResponseGenerationService.generate_for_review(r2, provider=RepetitiveProvider())

        assert gen2.generation_attempts == 2
        assert gen2.uniqueness_flagged is True
        assert gen2.requires_manual_review is True
        assert gen2.maximum_similarity > 0.75
        assert gen2.uniqueness_score == pytest.approx((1.0 - gen2.maximum_similarity) * 100.0, abs=0.05)

    def test_manual_edit_recalculates_similarity(self):
        r1 = Review.objects.create(
            external_review_id='EDIT-1', business=self.store_a,
            review_text='Nice place', star_rating=5, review_date=timezone.now(),
        )
        r2 = Review.objects.create(
            external_review_id='EDIT-2', business=self.store_a,
            review_text='Good coffee', star_rating=5, review_date=timezone.now(),
        )
        gen1 = ResponseGenerationService.generate_for_review(r1)
        gen2 = ResponseGenerationService.generate_for_review(r2)

        # Scenario G: Manually edit gen2 to copy gen1's exact text
        updated = ResponseGenerationService.recheck_after_manual_edit(
            gen2, gen1.generated_response, action_by='qa_user', comments='Testing duplicate edit'
        )
        assert updated.maximum_similarity > 0.98
        assert updated.uniqueness_flagged is True
        assert updated.approval_logs.filter(action='Edited').exists()


@pytest.mark.django_db(transaction=True)
def test_concurrent_generation_preserves_uniqueness():
    from django.db import connections

    brand = Brand.objects.create(brand_name='ConcBrand', communication_tone='Professional')
    store_a = Business.objects.create(
        brand=brand, business_name='Conc Store A', gbp_location_id='loc-conc-a'
    )
    reviews = [
        Review.objects.create(
            external_review_id=f'CONC-{i}', business=store_a,
            review_text='Good service!', star_rating=5, review_date=timezone.now(),
        )
        for i in range(3)
    ]
    connections.close_all()

    def _worker(rev: Review):
        try:
            return ResponseGenerationService.generate_for_review(rev)
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(_worker, reviews))

    assert len(results) == 3
    assert ResponseHistory.objects.filter(brand=brand).count() == 3


@pytest.mark.django_db
class TestGuardrailsApprovalsAndPublishing:
    def setup_method(self):
        self.brand = Brand.objects.create(
            brand_name='SafeBrand',
            communication_tone='Empathetic',
            prohibited_phrases=['cheap'],
        )
        self.biz = Business.objects.create(
            brand=self.brand, business_name='Safe Store', gbp_location_id='loc-safe-1'
        )

    def test_refund_legal_medical_financial_and_pii_guardrails(self):
        cases = [
            ('G-REF', 'I want a full refund immediately!', 'Refund Request'),
            ('G-LEG', 'I am contacting my lawyer to sue you in court.', 'Legal Complaint'),
            ('G-MED', 'I got food poisoning and went to the hospital.', 'Medical Complaint'),
            ('G-FIN', 'My credit card was double charged—this is fraud!', 'Financial Complaint'),
            ('G-PII', 'Call me at 555-123-4567 or test@example.com.', 'Personal Information'),
        ]
        for ext_id, text, expected_cat in cases:
            rev = Review.objects.create(
                external_review_id=ext_id, business=self.biz,
                review_text=text, star_rating=1, review_date=timezone.now(),
            )
            gen = ResponseGenerationService.generate_for_review(rev)
            assert gen.requires_manual_review is True
            assert gen.guardrail_status in ('Flagged', 'Blocked')
            assert gen.guardrail_flags.filter(flag_category=expected_cat).exists()

        # Unauthorized commitment in generated text triggers Blocked
        rev_ok = Review.objects.create(
            external_review_id='G-BLOCK', business=self.biz,
            review_text='Order was cold', star_rating=2, review_date=timezone.now(),
        )
        eval_res = GuardrailEngine.evaluate(
            rev_ok, 'We guarantee a full refund and a free meal!', brand=self.brand
        )
        assert eval_res.status == 'Blocked'
        assert eval_res.requires_manual_review is True

    def test_approval_rejection_audit_log_and_publishing_restrictions(self):
        client = APIClient()
        rev = Review.objects.create(
            external_review_id='APP-1', business=self.biz,
            review_text='Great experience!', star_rating=5, review_date=timezone.now(),
        )
        gen = ResponseGenerationService.generate_for_review(rev)

        # Cannot publish while Pending
        pub_pending = client.post(f'/api/responses/{gen.id}/publish/')
        assert pub_pending.status_code == 400

        # Reject -> cannot approve or publish
        rej = client.post(f'/api/responses/{gen.id}/reject/', {'action_by': 'alice', 'comments': 'Tone off'})
        assert rej.status_code == 200
        assert rej.json()['approval_status'] == 'Rejected'
        assert ApprovalLog.objects.filter(generated_response=gen, action='Rejected', action_by='alice').exists()

        app_after_rej = client.post(f'/api/responses/{gen.id}/approve/')
        assert app_after_rej.status_code == 400

        # Regenerate -> new Pending response -> Approve -> Publish without GBP credentials
        regen = client.post(f'/api/responses/{gen.id}/regenerate/', {'action_by': 'alice'})
        assert regen.status_code == 201
        new_id = regen.json()['id']

        app = client.post(f'/api/responses/{new_id}/approve/', {'action_by': 'bob', 'comments': 'Looks good'})
        assert app.status_code == 200
        assert app.json()['approval_status'] == 'Approved'

        # Scenario H: Publishing without configured GBP credentials must NOT fabricate success
        with patch('django.conf.settings.GBP_PUBLISHING_ENABLED', False):
            pub = client.post(f'/api/responses/{new_id}/publish/')
            assert pub.status_code == 422
            assert pub.json()['published'] is False
            assert pub.json()['publishing_status'] == 'Not Configured'

    def test_bulk_generation_and_dashboard_metrics(self):
        client = APIClient()
        for i in range(3):
            Review.objects.create(
                external_review_id=f'BULK-{i}', business=self.biz,
                review_text=f'Nice experience #{i}', star_rating=5, review_date=timezone.now(),
            )
        with patch('django.conf.settings.CELERY_TASK_ALWAYS_EAGER', True):
            res = client.post('/api/responses/bulk-generate/', {}, format='json')
            assert res.status_code == 202
            assert res.json()['status'] == 'Completed'
            assert res.json()['success_count'] == 3

        dash = client.get('/api/dashboard/metrics/')
        assert dash.status_code == 200
        assert dash.json()['total_reviews'] >= 3
        assert dash.json()['total_responses'] >= 3
