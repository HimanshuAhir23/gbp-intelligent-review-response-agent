"""Explicit rule-based guardrail engine for customer reviews and AI-generated responses."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from apps.brands.models import Brand
from apps.reviews.models import Review


@dataclass
class GuardrailFinding:
    flag_category: str
    severity: str  # Low | Medium | High | Critical
    explanation: str
    requires_manual_approval: bool = True


@dataclass
class GuardrailEvaluation:
    status: str  # Passed | Flagged | Blocked
    requires_manual_review: bool
    summary: str
    findings: list[GuardrailFinding] = field(default_factory=list)


class GuardrailEngine:
    """Evaluates reviews and candidate responses against explicit safety and compliance rules."""

    REFUND_REVIEW_RE = re.compile(
        r'\b(refund|money back|reimburse|reimbursement|chargeback|compensate|compensation)\b',
        re.IGNORECASE,
    )
    UNAUTHORIZED_COMMITMENT_RE = re.compile(
        r'\b(full refund|we will refund|we guarantee|100% guarantee|free meal|will reimburse|offer compensation|credit your account)\b',
        re.IGNORECASE,
    )
    LEGAL_RE = re.compile(
        r'\b(lawyer|attorney|lawsuit|sue|suing|court|legal action|litigation|consumer forum|ombudsman)\b',
        re.IGNORECASE,
    )
    MEDICAL_RE = re.compile(
        r'\b(food poisoning|sick|vomiting|hospital|emergency room|allergy|allergic reaction|injury|injured|medical|health department|hygiene violation)\b',
        re.IGNORECASE,
    )
    FINANCIAL_RE = re.compile(
        r'\b(fraud|scam|unauthorized charge|overcharged|charged twice|double charged|stolen card|credit card)\b',
        re.IGNORECASE,
    )
    EMAIL_RE = re.compile(r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+')
    PHONE_RE = re.compile(r'(?<!\d)(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4})(?!\d)')
    CARD_RE = re.compile(r'\b(?:\d[ -]*?){13,16}\b')
    ABUSIVE_RE = re.compile(
        r'\b(idiot|stupid|moron|trash|scumbag|pathetic|garbage|damn|hell|bullshit|crap)\b',
        re.IGNORECASE,
    )
    ANGRY_RE = re.compile(
        r'\b(furious|outraged|unacceptable|disgusted|worst ever|never coming back|horrified)\b',
        re.IGNORECASE,
    )
    INTERNAL_INFO_RE = re.compile(
        r'\b(internal policy|confidential|disciplinary action|we fired|terminated the employee|sop|management protocol)\b',
        re.IGNORECASE,
    )

    @classmethod
    def evaluate(
        cls,
        review: Review,
        candidate_response: str,
        brand: Brand | None = None,
    ) -> GuardrailEvaluation:
        findings: list[GuardrailFinding] = []
        review_text = review.review_text or ''
        resp_text = candidate_response or ''

        # 1. Legal complaints
        if cls.LEGAL_RE.search(review_text):
            findings.append(GuardrailFinding(
                flag_category='Legal Complaint',
                severity='Critical',
                explanation='Customer review references legal action, litigation, or legal counsel.',
                requires_manual_approval=True,
            ))

        # 2. Medical complaints
        if cls.MEDICAL_RE.search(review_text):
            findings.append(GuardrailFinding(
                flag_category='Medical Complaint',
                severity='Critical',
                explanation='Customer review reports illness, allergy, injury, or a health concern.',
                requires_manual_approval=True,
            ))

        # 3. Financial complaints
        if cls.FINANCIAL_RE.search(review_text):
            findings.append(GuardrailFinding(
                flag_category='Financial Complaint',
                severity='High',
                explanation='Customer review alleges billing errors, overcharging, or financial disputes.',
                requires_manual_approval=True,
            ))

        # 4. Refund requests in review + unauthorized commitments in response
        if cls.REFUND_REVIEW_RE.search(review_text):
            findings.append(GuardrailFinding(
                flag_category='Refund Request',
                severity='High',
                explanation='Customer requested a refund or compensation; requires authorized human review.',
                requires_manual_approval=True,
            ))

        if cls.UNAUTHORIZED_COMMITMENT_RE.search(resp_text):
            findings.append(GuardrailFinding(
                flag_category='Unsupported Commitment',
                severity='Critical',
                explanation='Generated response contains an unauthorized refund, guarantee, or compensation promise.',
                requires_manual_approval=True,
            ))

        # 5. Personal information exposure
        if (
            cls.EMAIL_RE.search(review_text)
            or cls.PHONE_RE.search(review_text)
            or cls.CARD_RE.search(review_text)
            or cls.EMAIL_RE.search(resp_text)
            or cls.PHONE_RE.search(resp_text)
            or cls.CARD_RE.search(resp_text)
        ):
            findings.append(GuardrailFinding(
                flag_category='Personal Information',
                severity='High',
                explanation='Potential personal or sensitive contact/payment information detected.',
                requires_manual_approval=True,
            ))

        # 6. Abusive language
        if cls.ABUSIVE_RE.search(resp_text):
            findings.append(GuardrailFinding(
                flag_category='Abusive Language',
                severity='Critical',
                explanation='Generated response contains unprofessional or inappropriate wording.',
                requires_manual_approval=True,
            ))
        elif cls.ABUSIVE_RE.search(review_text):
            findings.append(GuardrailFinding(
                flag_category='Abusive Language',
                severity='High',
                explanation='Customer review contains strong/abusive language; verify calm, professional tone.',
                requires_manual_approval=True,
            ))

        # 7. Angry customer
        if review.star_rating == 1 and cls.ANGRY_RE.search(review_text):
            findings.append(GuardrailFinding(
                flag_category='Angry Customer',
                severity='Medium',
                explanation='High-intensity negative feedback detected; human sign-off recommended.',
                requires_manual_approval=True,
            ))

        # 8. Internal information disclosure
        if cls.INTERNAL_INFO_RE.search(resp_text):
            findings.append(GuardrailFinding(
                flag_category='Internal Information',
                severity='High',
                explanation='Generated response may reference internal business procedures or HR actions.',
                requires_manual_approval=True,
            ))

        # 9. Brand prohibited phrases
        if brand and brand.prohibited_phrases:
            lower_resp = resp_text.lower()
            matched = [p for p in brand.prohibited_phrases if p and str(p).lower() in lower_resp]
            if matched:
                findings.append(GuardrailFinding(
                    flag_category='Prohibited Brand Phrase',
                    severity='High',
                    explanation=f'Response uses brand-prohibited phrase(s): {", ".join(matched)}.',
                    requires_manual_approval=True,
                ))

        if not findings:
            return GuardrailEvaluation(
                status='Passed',
                requires_manual_review=False,
                summary='All guardrail checks passed.',
                findings=[],
            )

        has_critical_response_violation = any(
            f.flag_category in ('Unsupported Commitment', 'Abusive Language')
            and f.severity == 'Critical'
            and 'Generated response' in f.explanation
            for f in findings
        )
        status = 'Blocked' if has_critical_response_violation else 'Flagged'
        requires_manual = any(f.requires_manual_approval for f in findings)
        summary = '; '.join(f'{f.flag_category} ({f.severity})' for f in findings)

        return GuardrailEvaluation(
            status=status,
            requires_manual_review=requires_manual,
            summary=summary,
            findings=findings,
        )
