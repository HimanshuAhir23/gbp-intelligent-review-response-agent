"""Excel export service producing standardized response output workbooks."""

from __future__ import annotations

from io import BytesIO
from typing import Iterable

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from apps.responses.models import GeneratedResponse

EXPORT_HEADERS = [
    'Review ID',
    'Business Name',
    'Review Sentiment',
    'Generated Response',
    'Response Uniqueness Score',
    'Language',
    'Guardrail Status',
    'Approval Status',
    'Publishing Status',
    'Published Date',
    'Error Details',
]


class ExcelExportService:
    """Exports generated responses and all required status fields to .xlsx."""

    @classmethod
    def build_workbook(cls, queryset: Iterable[GeneratedResponse]) -> bytes:
        wb = Workbook()
        ws = wb.active
        ws.title = 'Review Responses'

        header_fill = PatternFill(start_color='1E293B', end_color='1E293B', fill_type='solid')
        header_font = Font(color='FFFFFF', bold=True, size=11)

        ws.append(EXPORT_HEADERS)
        for col_idx in range(1, len(EXPORT_HEADERS) + 1):
            cell = ws.cell(row=1, column=col_idx)
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(horizontal='left', vertical='center')

        for item in queryset:
            published_str = (
                item.published_at.strftime('%Y-%m-%d %H:%M:%S UTC')
                if item.published_at
                else ''
            )
            ws.append([
                item.review.external_review_id,
                item.business.business_name,
                item.sentiment,
                item.generated_response,
                round(float(item.uniqueness_score), 2),
                item.response_language,
                item.guardrail_status,
                item.approval_status,
                item.publishing_status,
                published_str,
                item.error_details or '',
            ])

        for col_idx, header in enumerate(EXPORT_HEADERS, start=1):
            col_letter = get_column_letter(col_idx)
            max_len = max(
                [len(str(ws.cell(row=r, column=col_idx).value or '')) for r in range(1, ws.max_row + 1)],
                default=len(header),
            )
            ws.column_dimensions[col_letter].width = min(max(max_len + 4, 14), 60)

        ws.freeze_panes = 'A2'

        buffer = BytesIO()
        wb.save(buffer)
        return buffer.getvalue()
