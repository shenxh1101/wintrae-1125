from sqlalchemy import Column, Integer, String, DateTime, Float, Boolean, Text, ForeignKey, Enum
from sqlalchemy.orm import relationship
from datetime import datetime
from enum import Enum as PyEnum
from app.db import Base

class InvoiceStatus(PyEnum):
    PENDING = "pending"
    VERIFIED = "verified"
    FAKE = "fake"
    DUPLICATE = "duplicate"
    REJECTED = "rejected"

class ExpenseCategory(PyEnum):
    OFFICE = "office"
    TRAVEL = "travel"
    ENTERTAINMENT = "entertainment"
    MEAL = "meal"
    OTHER = "other"

class PermissionLevel(PyEnum):
    ADMIN = "admin"
    FINANCE = "finance"
    EMPLOYEE = "employee"

class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True, nullable=False)
    email = Column(String, unique=True, index=True)
    hashed_password = Column(String, nullable=False)
    permission_level = Column(Enum(PermissionLevel), default=PermissionLevel.EMPLOYEE)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    invoices = relationship("Invoice", back_populates="submitter")
    expense_reports = relationship("ExpenseReport", back_populates="creator")

class Invoice(Base):
    __tablename__ = "invoices"
    
    id = Column(Integer, primary_key=True, index=True)
    invoice_code = Column(String, index=True, nullable=False)
    invoice_number = Column(String, index=True, nullable=False)
    amount = Column(Float, nullable=False)
    tax_amount = Column(Float)
    total_amount = Column(Float)
    invoice_date = Column(DateTime, nullable=False)
    purchase_name = Column(String)
    purchase_tax_id = Column(String)
    purchase_address = Column(String)
    purchase_phone = Column(String)
    sale_name = Column(String)
    sale_tax_id = Column(String)
    sale_address = Column(String)
    sale_phone = Column(String)
    category = Column(Enum(ExpenseCategory), default=ExpenseCategory.OTHER)
    status = Column(Enum(InvoiceStatus), default=InvoiceStatus.PENDING)
    status_reason = Column(Text)
    is_blacklisted = Column(Boolean, default=False)
    blacklist_reason = Column(Text)
    submitter_id = Column(Integer, ForeignKey("users.id"))
    expense_report_id = Column(Integer, ForeignKey("expense_reports.id"))
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    submitter = relationship("User", back_populates="invoices")
    expense_report = relationship("ExpenseReport", back_populates="invoices")
    check_records = relationship("CheckRecord", back_populates="invoice")

class CheckRecord(Base):
    __tablename__ = "check_records"
    
    id = Column(Integer, primary_key=True, index=True)
    invoice_id = Column(Integer, ForeignKey("invoices.id"))
    check_type = Column(String, nullable=False)
    result = Column(String)
    error_message = Column(Text)
    check_time = Column(DateTime, default=datetime.utcnow)
    
    invoice = relationship("Invoice", back_populates="check_records")

class ExpenseReport(Base):
    __tablename__ = "expense_reports"
    
    id = Column(Integer, primary_key=True, index=True)
    report_number = Column(String, unique=True, index=True, nullable=False)
    title = Column(String, nullable=False)
    creator_id = Column(Integer, ForeignKey("users.id"))
    total_amount = Column(Float)
    status = Column(String, default="draft")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    creator = relationship("User", back_populates="expense_reports")
    invoices = relationship("Invoice", back_populates="expense_report")

class BlacklistedMerchant(Base):
    __tablename__ = "blacklisted_merchants"
    
    id = Column(Integer, primary_key=True, index=True)
    merchant_name = Column(String, unique=True, index=True, nullable=False)
    merchant_tax_id = Column(String)
    reason = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class BatchTask(Base):
    __tablename__ = "batch_tasks"
    
    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(String, unique=True, index=True, nullable=False)
    status = Column(String, default="processing")
    total_count = Column(Integer, default=0)
    success_count = Column(Integer, default=0)
    failed_count = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime)

class CompanyTitle(Base):
    __tablename__ = "company_titles"
    
    id = Column(Integer, primary_key=True, index=True)
    company_name = Column(String, unique=True, index=True, nullable=False)
    tax_id = Column(String, unique=True, index=True)
    address = Column(String)
    phone = Column(String)
    bank_account = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)