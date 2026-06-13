from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
import pandas as pd
from io import BytesIO

from app import models
from app.db import get_db
from app.security import require_permission
from app.services.invoice_service import InvoiceService

router = APIRouter()

@router.get("/invoices")
def export_invoices(
    status: str = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_permission)
):
    invoice_service = InvoiceService(db)
    invoices = invoice_service.export_invoices(status)
    
    if not invoices:
        raise HTTPException(status_code=404, detail="没有可导出的发票数据")
    
    df = pd.DataFrame(invoices)
    
    output = BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name='发票数据')
    
    output.seek(0)
    
    return StreamingResponse(
        output,
        media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        headers={'Content-Disposition': 'attachment; filename=invoices.xlsx'}
    )

@router.get("/month-summary/{year}/{month}")
def export_month_summary(
    year: int,
    month: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_permission)
):
    invoice_service = InvoiceService(db)
    summary = invoice_service.get_month_summary(year, month)
    
    df = pd.DataFrame([summary])
    
    output = BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df.to_excel(writer, index=False, sheet_name=f'{year}年{month}月汇总')
    
    output.seek(0)
    
    return StreamingResponse(
        output,
        media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        headers={'Content-Disposition': f'attachment; filename={year}_{month}_summary.xlsx'}
    )