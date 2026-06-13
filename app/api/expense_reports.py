from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
import uuid

from app import models, schemas
from app.db import get_db
from app.security import get_current_user, require_permission

router = APIRouter()

@router.post("/", response_model=schemas.ExpenseReportResponse)
def create_expense_report(
    report_data: schemas.ExpenseReportCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    report_number = f"ER-{uuid.uuid4().hex[:8]}"
    
    report = models.ExpenseReport(
        report_number=report_number,
        title=report_data.title,
        creator_id=current_user.id
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    
    total_amount = 0.0
    invoice_count = 0
    
    for invoice_id in report_data.invoice_ids:
        invoice = db.query(models.Invoice).filter(models.Invoice.id == invoice_id).first()
        if invoice:
            invoice.expense_report_id = report.id
            total_amount += invoice.amount or 0
            invoice_count += 1
    
    report.total_amount = total_amount
    db.commit()
    db.refresh(report)
    
    return {
        "id": report.id,
        "report_number": report.report_number,
        "title": report.title,
        "creator_id": report.creator_id,
        "total_amount": report.total_amount,
        "status": report.status,
        "created_at": report.created_at,
        "invoice_count": invoice_count
    }

@router.get("/", response_model=List[schemas.ExpenseReportResponse])
def list_expense_reports(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    reports = db.query(models.ExpenseReport).offset(skip).limit(limit).all()
    result = []
    for report in reports:
        result.append({
            "id": report.id,
            "report_number": report.report_number,
            "title": report.title,
            "creator_id": report.creator_id,
            "total_amount": report.total_amount,
            "status": report.status,
            "created_at": report.created_at,
            "invoice_count": len(report.invoices)
        })
    return result

@router.get("/{report_id}", response_model=schemas.ExpenseReportResponse)
def get_expense_report(
    report_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    report = db.query(models.ExpenseReport).filter(models.ExpenseReport.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="报销单不存在")
    
    return {
        "id": report.id,
        "report_number": report.report_number,
        "title": report.title,
        "creator_id": report.creator_id,
        "total_amount": report.total_amount,
        "status": report.status,
        "created_at": report.created_at,
        "invoice_count": len(report.invoices)
    }

@router.get("/{report_id}/invoices", response_model=List[schemas.InvoiceResponse])
def get_report_invoices(
    report_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    report = db.query(models.ExpenseReport).filter(models.ExpenseReport.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="报销单不存在")
    
    return [schemas.InvoiceResponse.from_orm(inv) for inv in report.invoices]

@router.put("/{report_id}", response_model=schemas.ExpenseReportResponse)
def update_expense_report(
    report_id: int,
    title: str = None,
    status: str = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_permission)
):
    report = db.query(models.ExpenseReport).filter(models.ExpenseReport.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="报销单不存在")
    
    if title:
        report.title = title
    if status:
        report.status = status
    
    db.commit()
    db.refresh(report)
    
    return {
        "id": report.id,
        "report_number": report.report_number,
        "title": report.title,
        "creator_id": report.creator_id,
        "total_amount": report.total_amount,
        "status": report.status,
        "created_at": report.created_at,
        "invoice_count": len(report.invoices)
    }

@router.delete("/{report_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_expense_report(
    report_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_permission)
):
    report = db.query(models.ExpenseReport).filter(models.ExpenseReport.id == report_id).first()
    if not report:
        raise HTTPException(status_code=404, detail="报销单不存在")
    
    for invoice in report.invoices:
        invoice.expense_report_id = None
    
    db.delete(report)
    db.commit()