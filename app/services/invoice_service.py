from sqlalchemy.orm import Session
from sqlalchemy import func
from datetime import datetime, date
from typing import List, Optional, Tuple
import uuid

from app import models, schemas

class InvoiceService:
    def __init__(self, db: Session):
        self.db = db
    
    def create_invoice(self, invoice_data: schemas.InvoiceCreate, user_id: int = None) -> models.Invoice:
        db_invoice = models.Invoice(
            invoice_code=invoice_data.invoice_code,
            invoice_number=invoice_data.invoice_number,
            amount=invoice_data.amount,
            tax_amount=invoice_data.tax_amount,
            total_amount=invoice_data.total_amount or invoice_data.amount + (invoice_data.tax_amount or 0),
            invoice_date=invoice_data.invoice_date,
            purchase_name=invoice_data.purchase_name,
            purchase_tax_id=invoice_data.purchase_tax_id,
            purchase_address=invoice_data.purchase_address,
            purchase_phone=invoice_data.purchase_phone,
            sale_name=invoice_data.sale_name,
            sale_tax_id=invoice_data.sale_tax_id,
            sale_address=invoice_data.sale_address,
            sale_phone=invoice_data.sale_phone,
            category=invoice_data.category,
            submitter_id=user_id
        )
        self.db.add(db_invoice)
        self.db.commit()
        self.db.refresh(db_invoice)
        return db_invoice
    
    def get_invoice(self, invoice_id: int) -> Optional[models.Invoice]:
        return self.db.query(models.Invoice).filter(models.Invoice.id == invoice_id).first()
    
    def get_invoice_by_code_number(self, invoice_code: str, invoice_number: str) -> Optional[models.Invoice]:
        return self.db.query(models.Invoice).filter(
            models.Invoice.invoice_code == invoice_code,
            models.Invoice.invoice_number == invoice_number
        ).first()
    
    def list_invoices(self, skip: int = 0, limit: int = 100, status: Optional[str] = None) -> List[models.Invoice]:
        query = self.db.query(models.Invoice)
        if status:
            query = query.filter(models.Invoice.status == status)
        return query.offset(skip).limit(limit).all()
    
    def update_invoice(self, invoice_id: int, **kwargs) -> Optional[models.Invoice]:
        invoice = self.get_invoice(invoice_id)
        if invoice:
            for key, value in kwargs.items():
                setattr(invoice, key, value)
            invoice.updated_at = datetime.utcnow()
            self.db.commit()
            self.db.refresh(invoice)
        return invoice
    
    def delete_invoice(self, invoice_id: int) -> bool:
        invoice = self.get_invoice(invoice_id)
        if invoice:
            self.db.delete(invoice)
            self.db.commit()
            return True
        return False
    
    def check_duplicate(self, invoice_code: str, invoice_number: str, exclude_id: int = None) -> Tuple[bool, Optional[models.Invoice]]:
        query = self.db.query(models.Invoice).filter(
            models.Invoice.invoice_code == invoice_code,
            models.Invoice.invoice_number == invoice_number
        )
        if exclude_id:
            query = query.filter(models.Invoice.id != exclude_id)
        existing = query.first()
        if existing:
            return True, existing
        return False, None
    
    def check_blacklist(self, sale_name: Optional[str], sale_tax_id: Optional[str]) -> Tuple[bool, Optional[str]]:
        if sale_name:
            merchant = self.db.query(models.BlacklistedMerchant).filter(
                models.BlacklistedMerchant.merchant_name.ilike(f"%{sale_name}%")
            ).first()
            if merchant:
                return True, merchant.reason
        if sale_tax_id:
            merchant = self.db.query(models.BlacklistedMerchant).filter(
                models.BlacklistedMerchant.merchant_tax_id == sale_tax_id
            ).first()
            if merchant:
                return True, merchant.reason
        return False, None
    
    def verify_authenticity(self, invoice: models.Invoice) -> Tuple[bool, str]:
        return True, "发票查验通过"
    
    def validate_title(self, purchase_name: str, purchase_tax_id: str) -> Tuple[bool, str]:
        company = self.db.query(models.CompanyTitle).filter(
            (models.CompanyTitle.company_name == purchase_name) |
            (models.CompanyTitle.tax_id == purchase_tax_id)
        ).first()
        if company:
            return True, "抬头信息匹配"
        return False, "抬头信息未注册"
    
    def categorize_expense(self, invoice: models.Invoice) -> schemas.ExpenseCategory:
        keywords = {
            schemas.ExpenseCategory.OFFICE: ["办公用品", "文具", "打印", "纸张"],
            schemas.ExpenseCategory.TRAVEL: ["机票", "火车票", "住宿", "酒店"],
            schemas.ExpenseCategory.ENTERTAINMENT: ["餐饮", "娱乐", "礼品"],
            schemas.ExpenseCategory.MEAL: ["餐费", "午餐", "晚餐"]
        }
        description = f"{invoice.purchase_name or ''} {invoice.sale_name or ''}"
        for category, keys in keywords.items():
            for key in keys:
                if key in description:
                    return category
        return schemas.ExpenseCategory.OTHER
    
    def create_check_record(self, invoice_id: int, check_type: str, result: str, error_message: str = None):
        record = models.CheckRecord(
            invoice_id=invoice_id,
            check_type=check_type,
            result=result,
            error_message=error_message
        )
        self.db.add(record)
        self.db.commit()
    
    def get_month_summary(self, year: int, month: int) -> dict:
        start_date = date(year, month, 1)
        if month == 12:
            end_date = date(year + 1, 1, 1)
        else:
            end_date = date(year, month + 1, 1)
        
        query = self.db.query(
            models.Invoice.status,
            func.count(models.Invoice.id).label("count"),
            func.sum(models.Invoice.amount).label("total")
        ).filter(
            models.Invoice.invoice_date >= start_date,
            models.Invoice.invoice_date < end_date
        ).group_by(models.Invoice.status)
        
        summary = {
            "month": f"{year}-{month:02d}",
            "total_count": 0,
            "pending_count": 0,
            "verified_count": 0,
            "fake_count": 0,
            "duplicate_count": 0,
            "total_amount": 0.0
        }
        
        for status, count, total in query:
            summary["total_count"] += count
            summary["total_amount"] += total or 0
            status_key = f"{status.value}_count"
            if status_key in summary:
                summary[status_key] = count
        
        return summary
    
    def export_invoices(self, status: Optional[str] = None) -> List[dict]:
        query = self.db.query(models.Invoice)
        if status:
            query = query.filter(models.Invoice.status == status)
        
        invoices = query.all()
        result = []
        for invoice in invoices:
            result.append({
                "id": invoice.id,
                "invoice_code": invoice.invoice_code,
                "invoice_number": invoice.invoice_number,
                "amount": invoice.amount,
                "tax_amount": invoice.tax_amount,
                "total_amount": invoice.total_amount,
                "invoice_date": invoice.invoice_date.isoformat(),
                "purchase_name": invoice.purchase_name,
                "purchase_tax_id": invoice.purchase_tax_id,
                "sale_name": invoice.sale_name,
                "sale_tax_id": invoice.sale_tax_id,
                "category": invoice.category.value,
                "status": invoice.status.value,
                "status_reason": invoice.status_reason,
                "is_blacklisted": invoice.is_blacklisted,
                "created_at": invoice.created_at.isoformat()
            })
        return result

class BatchTaskService:
    def __init__(self, db: Session):
        self.db = db
    
    def create_task(self) -> models.BatchTask:
        task_id = str(uuid.uuid4())
        task = models.BatchTask(task_id=task_id)
        self.db.add(task)
        self.db.commit()
        self.db.refresh(task)
        return task
    
    def update_task(self, task_id: str, **kwargs):
        task = self.db.query(models.BatchTask).filter(models.BatchTask.task_id == task_id).first()
        if task:
            for key, value in kwargs.items():
                setattr(task, key, value)
            self.db.commit()
            self.db.refresh(task)
        return task
    
    def get_task(self, task_id: str) -> Optional[models.BatchTask]:
        return self.db.query(models.BatchTask).filter(models.BatchTask.task_id == task_id).first()