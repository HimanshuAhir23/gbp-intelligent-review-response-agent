"""Excel review upload parsing, validation, and batch persistence service."""

from __future__ import annotations

import logging
from io import BytesIO
from typing import Any

import pandas as pd
from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime

from apps.brands.models import Brand
from apps.businesses.models import Business
from apps.imports.models import ImportBatch
from apps.reviews.models import Review
from common.sanitization import sanitize_text

logger = logging.getLogger(__name__)

MANDATORY_COLUMNS = [
    'Review ID',
    'GBP Location ID',
    'Business Name',
    'Brand Name',
    'Business Category',
    'Review Text',
    'Star Rating',
    'Review Date',
]

OPTIONAL_COLUMNS = ['Reviewer Name']


class ExcelValidationError(Exception):
    """Raised when the uploaded Excel file is structurally invalid."""


class ExcelImportService:
    """Validates and ingests bulk customer reviews from .xlsx and .xls files."""

    ALLOWED_EXTENSIONS = ('.xlsx', '.xls')

    @classmethod
    def _normalize_columns(cls, df: pd.DataFrame) -> pd.DataFrame:
        canonical_map = {col.lower(): col for col in MANDATORY_COLUMNS + OPTIONAL_COLUMNS}
        renamed = {}
        for raw_col in df.columns:
            key = str(raw_col).strip().lower()
            if key in canonical_map:
                renamed[raw_col] = canonical_map[key]
        return df.rename(columns=renamed)

    @classmethod
    def _parse_review_date(cls, raw_value: Any):
        if pd.isna(raw_value):
            return None
        if isinstance(raw_value, pd.Timestamp):
            dt = raw_value.to_pydatetime()
            return timezone.make_aware(dt) if timezone.is_naive(dt) else dt
        text = str(raw_value).strip()
        if not text:
            return None
        dt = parse_datetime(text)
        if dt is not None:
            return timezone.make_aware(dt) if timezone.is_naive(dt) else dt
        d = parse_date(text)
        if d is not None:
            return timezone.make_aware(timezone.datetime.combine(d, timezone.datetime.min.time()))
        try:
            ts = pd.to_datetime(text)
            dt = ts.to_pydatetime()
            return timezone.make_aware(dt) if timezone.is_naive(dt) else dt
        except Exception:
            return None

    @classmethod
    def import_file(cls, uploaded_file) -> ImportBatch:
        """Read, validate, and store reviews from an uploaded Excel file."""
        filename = getattr(uploaded_file, 'name', 'upload.xlsx')
        lower_name = filename.lower()
        if not lower_name.endswith(cls.ALLOWED_EXTENSIONS):
            raise ExcelValidationError('Unsupported file format. Only .xlsx and .xls files are accepted.')

        raw_bytes = uploaded_file.read()
        if not raw_bytes:
            raise ExcelValidationError('Uploaded file is empty.')

        engine = 'openpyxl' if lower_name.endswith('.xlsx') else 'xlrd'
        try:
            df = pd.read_excel(BytesIO(raw_bytes), engine=engine)
        except Exception as exc:
            raise ExcelValidationError(f'Unable to parse Excel file: {exc}') from exc

        df = cls._normalize_columns(df)
        missing_cols = [col for col in MANDATORY_COLUMNS if col not in df.columns]
        if missing_cols:
            raise ExcelValidationError(
                f'Missing mandatory column(s): {", ".join(missing_cols)}'
            )

        batch = ImportBatch.objects.create(
            filename=sanitize_text(filename, max_length=255),
            status='Processing',
            total_rows=len(df),
        )

        existing_ids = set(
            Review.objects.values_list('external_review_id', flat=True)
        )
        seen_in_file: set[str] = set()
        errors: list[dict[str, Any]] = []
        valid_count = 0
        invalid_count = 0
        duplicate_count = 0

        for idx, row in df.iterrows():
            row_num = int(idx) + 2  # Excel 1-indexed + header row
            review_id = sanitize_text(
                '' if pd.isna(row.get('Review ID')) else str(row.get('Review ID')),
                max_length=150,
            )
            gbp_location_id = sanitize_text(
                '' if pd.isna(row.get('GBP Location ID')) else str(row.get('GBP Location ID')),
                max_length=150,
            )
            business_name = sanitize_text(
                '' if pd.isna(row.get('Business Name')) else str(row.get('Business Name')),
                max_length=255,
            )
            brand_name = sanitize_text(
                '' if pd.isna(row.get('Brand Name')) else str(row.get('Brand Name')),
                max_length=255,
            )
            business_category = sanitize_text(
                '' if pd.isna(row.get('Business Category')) else str(row.get('Business Category')),
                max_length=150,
            )
            review_text = sanitize_text(
                '' if pd.isna(row.get('Review Text')) else str(row.get('Review Text')),
            )
            reviewer_name = sanitize_text(
                'Anonymous'
                if pd.isna(row.get('Reviewer Name')) or not str(row.get('Reviewer Name')).strip()
                else str(row.get('Reviewer Name')),
                max_length=255,
            )

            # Row-level validation
            row_errors: list[str] = []
            if not review_id:
                row_errors.append('Review ID is required.')
            if not gbp_location_id:
                row_errors.append('GBP Location ID is required.')
            if not business_name:
                row_errors.append('Business Name is required.')
            if not brand_name:
                row_errors.append('Brand Name is required.')
            if not review_text:
                row_errors.append('Review Text is required.')

            raw_rating = row.get('Star Rating')
            star_rating = None
            if pd.isna(raw_rating):
                row_errors.append('Star Rating is required.')
            else:
                try:
                    star_rating = int(float(raw_rating))
                    if star_rating < 1 or star_rating > 5:
                        row_errors.append('Star Rating must be between 1 and 5.')
                except (ValueError, TypeError):
                    row_errors.append('Star Rating must be an integer between 1 and 5.')

            review_date = cls._parse_review_date(row.get('Review Date'))
            if review_date is None:
                row_errors.append('Review Date is invalid or missing.')

            if row_errors:
                invalid_count += 1
                errors.append({
                    'row': row_num,
                    'review_id': review_id,
                    'type': 'validation_error',
                    'messages': row_errors,
                })
                continue

            # Duplicate check
            if review_id in existing_ids or review_id in seen_in_file:
                duplicate_count += 1
                errors.append({
                    'row': row_num,
                    'review_id': review_id,
                    'type': 'duplicate',
                    'messages': [f'Duplicate Review ID "{review_id}".'],
                })
                continue

            seen_in_file.add(review_id)

            with transaction.atomic():
                existing_biz = Business.objects.select_related('brand').filter(
                    gbp_location_id=gbp_location_id
                ).first()
                if existing_biz is not None:
                    if existing_biz.brand.brand_name.strip().lower() != brand_name.strip().lower():
                        invalid_count += 1
                        errors.append({
                            'row': row_num,
                            'review_id': review_id,
                            'type': 'validation_error',
                            'messages': [
                                f'Brand Name "{brand_name}" does not match existing brand '
                                f'"{existing_biz.brand.brand_name}" for GBP Location ID "{gbp_location_id}".'
                            ],
                        })
                        continue
                    business = existing_biz
                else:
                    brand, _ = Brand.objects.get_or_create(
                        brand_name=brand_name,
                        defaults={'communication_tone': 'Professional', 'preferred_language': 'en'},
                    )
                    business = Business.objects.create(
                        gbp_location_id=gbp_location_id,
                        brand=brand,
                        business_name=business_name,
                        business_category=business_category,
                    )
                Review.objects.create(
                    external_review_id=review_id,
                    business=business,
                    import_batch=batch,
                    reviewer_name=reviewer_name,
                    review_text=review_text,
                    star_rating=star_rating,
                    review_date=review_date,
                )
                valid_count += 1

        if valid_count == 0 and (invalid_count > 0 or duplicate_count > 0):
            final_status = 'Failed'
        elif invalid_count > 0 or duplicate_count > 0:
            final_status = 'Partial'
        else:
            final_status = 'Completed'

        batch.status = final_status
        batch.valid_rows = valid_count
        batch.invalid_rows = invalid_count
        batch.duplicate_rows = duplicate_count
        batch.error_report = errors
        batch.save()

        logger.info(
            'ImportBatch #%s completed: total=%s valid=%s invalid=%s duplicate=%s',
            batch.pk,
            batch.total_rows,
            valid_count,
            invalid_count,
            duplicate_count,
        )
        return batch
