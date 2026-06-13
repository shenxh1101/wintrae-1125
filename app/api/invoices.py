from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime

from app import models, schemas
from app.db import get_db
from app.security import get_current_user, require_permission
from app.services.invoice_service import InvoiceService

router = APIRouter()

@router.post("/upload", response_model=schemas.UploadResponse)
def upload_invoice(
    file: UploadFile = File(None),
    invoice_data: Optional[schemas.InvoiceCreate] = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    invoice_service = InvoiceService(db)
    
    if file:
        return {"success": False, "message": "文件识别功能需集成OCR服务", "invoice": None}
    
    if not invoice_data:
        raise HTTPException(status_code=400, detail="请提供发票数据或上传文件")
    
    is_duplicate, existing = invoice_service.check_duplicate(
        invoice_data.invoice_code, invoice_data.invoice_number
    )
    if is_duplicate:
        return {"success": False, "message": f"重复提交拦截：发票代码{invoice_data.invoice_code}号码{invoice_data.invoice_number}已存在", "invoice": None}
    
    is_blacklisted, reason = invoice_service.check_blacklist(
        invoice_data.sale_name, invoice_data.sale_tax_id
    )
    if is_blacklisted:
        return {"success": False, "message": f"黑名单商户提示：{reason}", "invoice": None}
    
    invoice = invoice_service.create_invoice(invoice_data, current_user.id)
    
    is_valid, title_message = invoice_service.validate_title(
        invoice_data.purchase_name or "", invoice_data.purchase_tax_id or ""
    )
    
    category = invoice_service.categorize_expense(invoice)
    invoice_service.update_invoice(invoice.id, category=category)
    
    invoice_service.create_check_record(invoice.id, "upload", "success")
    
    return {"success": True, "message": title_message, "invoice": schemas.InvoiceResponse.from_orm(invoice)}

@router.post("/{invoice_id}/verify", response_model=schemas.CheckResult)
def verify_invoice(
    invoice_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    invoice_service = InvoiceService(db)
    invoice = invoice_service.get_invoice(invoice_id)
    
    if not invoice:
        raise HTTPException(status_code=404, detail="发票不存在")
    
    is_duplicate, existing = invoice_service.check_duplicate(
        invoice.invoice_code, invoice.invoice_number, exclude_id=invoice_id
    )
    if is_duplicate:
        invoice_service.update_invoice(invoice.id, status=schemas.InvoiceStatus.DUPLICATE, status_reason="同票多次提交")
        invoice_service.create_check_record(invoice.id, "verify", "duplicate", "同票多次提交")
        return {"success": False, "invoice_id": invoice_id, "check_type": "verify", "result": "duplicate", "error_message": "同票多次提交"}
    
    is_authentic, message = invoice_service.verify_authenticity(invoice)
    
    if is_authentic:
        invoice_service.update_invoice(invoice.id, status=schemas.InvoiceStatus.VERIFIED, status_reason=message)
        invoice_service.create_check_record(invoice.id, "verify", "success")
        return {"success": True, "invoice_id": invoice_id, "check_type": "verify", "result": "verified", "error_message": None}
    else:
        invoice_service.update_invoice(invoice.id, status=schemas.InvoiceStatus.FAKE, status_reason=message)
        invoice_service.create_check_record(invoice.id, "verify", "fake", message)
        return {"success": False, "invoice_id": invoice_id, "check_type": "verify", "result": "fake", "error_message": message}

@router.post("/{invoice_id}/validate-title", response_model=schemas.CheckResult)
def validate_title(
    invoice_id: int,
    purchase_name: str,
    purchase_tax_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    invoice_service = InvoiceService(db)
    invoice = invoice_service.get_invoice(invoice_id)
    
    if not invoice:
        raise HTTPException(status_code=404, detail="发票不存在")
    
    is_valid, message = invoice_service.validate_title(purchase_name, purchase_tax_id)
    
    if is_valid:
        invoice_service.create_check_record(invoice.id, "title_validation", "success")
        return {"success": True, "invoice_id": invoice_id, "check_type": "title_validation", "result": "valid", "error_message": None}
    else:
        invoice_service.create_check_record(invoice.id, "title_validation", "failed", message)
        return {"success": False, "invoice_id": invoice_id, "check_type": "title_validation", "result": "invalid", "error_message": message}

@router.post("/{invoice_id}/categorize", response_model=schemas.InvoiceResponse)
def categorize_expense(
    invoice_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    invoice_service = InvoiceService(db)
    invoice = invoice_service.get_invoice(invoice_id)
    
    if not invoice:
        raise HTTPException(status_code=404, detail="发票不存在")
    
    category = invoice_service.categorize_expense(invoice)
    invoice = invoice_service.update_invoice(invoice.id, category=category)
    
    return schemas.InvoiceResponse.from_orm(invoice)

@router.get("/{invoice_id}", response_model=schemas.InvoiceResponse)
def get_invoice(
    invoice_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    invoice_service = InvoiceService(db)
    invoice = invoice_service.get_invoice(invoice_id)
    
    if not invoice:
        raise HTTPException(status_code=404, detail="发票不存在")
    
    return schemas.InvoiceResponse.from_orm(invoice)

@router.get("/", response_model=List[schemas.InvoiceResponse])
def list_invoices(
    skip: int = 0,
    limit: int = 100,
    status: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    invoice_service = InvoiceService(db)
    invoices = invoice_service.list_invoices(skip, limit, status)
    return [schemas.InvoiceResponse.from_orm(inv) for inv in invoices]

@router.put("/{invoice_id}", response_model=schemas.InvoiceResponse)
def update_invoice(
    invoice_id: int,
    invoice_data: schemas.InvoiceCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_permission)
):
    invoice_service = InvoiceService(db)
    invoice = invoice_service.get_invoice(invoice_id)
    
    if not invoice:
        raise HTTPException(status_code=404, detail="发票不存在")
    
    update_data = invoice_data.dict(exclude_unset=True)
    invoice = invoice_service.update_invoice(invoice_id, **update_data)
    
    return schemas.InvoiceResponse.from_orm(invoice)

@router.delete("/{invoice_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_invoice(
    invoice_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_permission)
):
    invoice_service = InvoiceService(db)
    success = invoice_service.delete_invoice(invoice_id)
    
    if not success:
        raise HTTPException(status_code=404, detail="发票不存在")

@router.get("/{invoice_id}/records", response_model=List[dict])
def get_check_records(
    invoice_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    invoice_service = InvoiceService(db)
    invoice = invoice_service.get_invoice(invoice_id)
    
    if not invoice:
        raise HTTPException(status_code=404, detail="发票不存在")
    
    records = []
    for record in invoice.check_records:
        records.append({
            "id": record.id,
            "check_type": record.check_type,
            "result": record.result,
            "error_message": record.error_message,
            "check_time": record.check_time.isoformat()
        })
    
    return records

@router.get("/month-summary/{year}/{month}", response_model=schemas.MonthSummaryResponse)
def get_month_summary(
    year: int,
    month: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_permission)
):
    invoice_service = InvoiceService(db)
    summary = invoice_service.get_month_summary(year, month)
    return summary