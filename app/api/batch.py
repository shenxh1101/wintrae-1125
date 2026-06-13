from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from datetime import datetime

from app import models, schemas
from app.db import get_db
from app.security import get_current_user, require_permission
from app.services.invoice_service import InvoiceService, BatchTaskService

router = APIRouter()

@router.post("/verify", response_model=schemas.BatchCheckResponse)
def batch_verify(
    invoice_ids: List[int],
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    invoice_service = InvoiceService(db)
    batch_service = BatchTaskService(db)
    
    task = batch_service.create_task()
    results = []
    success_count = 0
    failed_count = 0
    
    for invoice_id in invoice_ids:
        invoice = invoice_service.get_invoice(invoice_id)
        if not invoice:
            results.append({
                "success": False,
                "invoice_id": invoice_id,
                "check_type": "verify",
                "result": "not_found",
                "error_message": "发票不存在"
            })
            failed_count += 1
            continue
        
        is_duplicate, existing = invoice_service.check_duplicate(
            invoice.invoice_code, invoice.invoice_number, exclude_id=invoice_id
        )
        if is_duplicate:
            invoice_service.update_invoice(invoice.id, status=schemas.InvoiceStatus.DUPLICATE, status_reason="同票多次提交")
            invoice_service.create_check_record(invoice.id, "verify", "duplicate", "同票多次提交")
            results.append({
                "success": False,
                "invoice_id": invoice_id,
                "check_type": "verify",
                "result": "duplicate",
                "error_message": "同票多次提交"
            })
            failed_count += 1
            continue
        
        is_authentic, message = invoice_service.verify_authenticity(invoice)
        
        if is_authentic:
            invoice_service.update_invoice(invoice.id, status=schemas.InvoiceStatus.VERIFIED, status_reason=message)
            invoice_service.create_check_record(invoice.id, "verify", "success")
            results.append({
                "success": True,
                "invoice_id": invoice_id,
                "check_type": "verify",
                "result": "verified",
                "error_message": None
            })
            success_count += 1
        else:
            invoice_service.update_invoice(invoice.id, status=schemas.InvoiceStatus.FAKE, status_reason=message)
            invoice_service.create_check_record(invoice.id, "verify", "fake", message)
            results.append({
                "success": False,
                "invoice_id": invoice_id,
                "check_type": "verify",
                "result": "fake",
                "error_message": message
            })
            failed_count += 1
    
    batch_service.update_task(
        task.task_id,
        status="completed",
        total_count=len(invoice_ids),
        success_count=success_count,
        failed_count=failed_count,
        completed_at=datetime.utcnow()
    )
    
    return {
        "task_id": task.task_id,
        "status": "completed",
        "total_count": len(invoice_ids),
        "success_count": success_count,
        "failed_count": failed_count,
        "results": results
    }

@router.post("/upload", response_model=schemas.BatchCheckResponse)
def batch_upload(
    invoices: List[schemas.InvoiceCreate],
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    invoice_service = InvoiceService(db)
    batch_service = BatchTaskService(db)
    
    task = batch_service.create_task()
    results = []
    success_count = 0
    failed_count = 0
    
    for invoice_data in invoices:
        is_duplicate, existing = invoice_service.check_duplicate(
            invoice_data.invoice_code, invoice_data.invoice_number
        )
        if is_duplicate:
            results.append({
                "success": False,
                "invoice_id": 0,
                "check_type": "upload",
                "result": "duplicate",
                "error_message": f"重复提交拦截：发票代码{invoice_data.invoice_code}号码{invoice_data.invoice_number}已存在"
            })
            failed_count += 1
            continue
        
        is_blacklisted, reason = invoice_service.check_blacklist(
            invoice_data.sale_name, invoice_data.sale_tax_id
        )
        if is_blacklisted:
            results.append({
                "success": False,
                "invoice_id": 0,
                "check_type": "upload",
                "result": "blacklisted",
                "error_message": f"黑名单商户提示：{reason}"
            })
            failed_count += 1
            continue
        
        invoice = invoice_service.create_invoice(invoice_data, current_user.id)
        category = invoice_service.categorize_expense(invoice)
        invoice_service.update_invoice(invoice.id, category=category)
        invoice_service.create_check_record(invoice.id, "upload", "success")
        
        results.append({
            "success": True,
            "invoice_id": invoice.id,
            "check_type": "upload",
            "result": "created",
            "error_message": None
        })
        success_count += 1
    
    batch_service.update_task(
        task.task_id,
        status="completed",
        total_count=len(invoices),
        success_count=success_count,
        failed_count=failed_count,
        completed_at=datetime.utcnow()
    )
    
    return {
        "task_id": task.task_id,
        "status": "completed",
        "total_count": len(invoices),
        "success_count": success_count,
        "failed_count": failed_count,
        "results": results
    }

@router.get("/tasks/{task_id}", response_model=schemas.BatchCheckResponse)
def get_batch_task(
    task_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    batch_service = BatchTaskService(db)
    task = batch_service.get_task(task_id)
    
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    
    return {
        "task_id": task.task_id,
        "status": task.status,
        "total_count": task.total_count,
        "success_count": task.success_count,
        "failed_count": task.failed_count,
        "results": []
    }

@router.get("/tasks", response_model=List[dict])
def list_batch_tasks(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_permission)
):
    tasks = db.query(models.BatchTask).offset(skip).limit(limit).all()
    result = []
    for task in tasks:
        result.append({
            "task_id": task.task_id,
            "status": task.status,
            "total_count": task.total_count,
            "success_count": task.success_count,
            "failed_count": task.failed_count,
            "created_at": task.created_at.isoformat(),
            "completed_at": task.completed_at.isoformat() if task.completed_at else None
        })
    return result