from pydantic import BaseModel, Field, EmailStr
from datetime import datetime
from typing import Optional, List, Any
from enum import Enum

class InvoiceStatus(str, Enum):
    PENDING = "pending"
    VERIFIED = "verified"
    FAKE = "fake"
    DUPLICATE = "duplicate"
    REJECTED = "rejected"

class ExpenseCategory(str, Enum):
    OFFICE = "office"
    TRAVEL = "travel"
    ENTERTAINMENT = "entertainment"
    MEAL = "meal"
    OTHER = "other"

class PermissionLevel(str, Enum):
    ADMIN = "admin"
    FINANCE = "finance"
    EMPLOYEE = "employee"

class InvoiceCreate(BaseModel):
    invoice_code: str
    invoice_number: str
    amount: float
    invoice_date: datetime
    tax_amount: Optional[float] = None
    total_amount: Optional[float] = None
    purchase_name: Optional[str] = None
    purchase_tax_id: Optional[str] = None
    purchase_address: Optional[str] = None
    purchase_phone: Optional[str] = None
    sale_name: Optional[str] = None
    sale_tax_id: Optional[str] = None
    sale_address: Optional[str] = None
    sale_phone: Optional[str] = None
    category: Optional[ExpenseCategory] = ExpenseCategory.OTHER

class InvoiceResponse(BaseModel):
    id: int
    invoice_code: str
    invoice_number: str
    amount: float
    tax_amount: Optional[float]
    total_amount: Optional[float]
    invoice_date: datetime
    purchase_name: Optional[str]
    purchase_tax_id: Optional[str]
    purchase_address: Optional[str]
    purchase_phone: Optional[str]
    sale_name: Optional[str]
    sale_tax_id: Optional[str]
    sale_address: Optional[str]
    sale_phone: Optional[str]
    category: ExpenseCategory
    status: InvoiceStatus
    status_reason: Optional[str]
    is_blacklisted: bool
    blacklist_reason: Optional[str]
    submitter_id: Optional[int]
    expense_report_id: Optional[int]
    created_at: datetime
    updated_at: datetime

class UploadResponse(BaseModel):
    success: bool
    message: str
    invoice: Optional[InvoiceResponse]

class CheckResult(BaseModel):
    success: bool
    invoice_id: int
    check_type: str
    result: str
    error_message: Optional[str]

class BatchCheckResponse(BaseModel):
    task_id: str
    status: str
    total_count: int
    success_count: int
    failed_count: int
    results: List[CheckResult]

class BlacklistedMerchantCreate(BaseModel):
    merchant_name: str
    merchant_tax_id: Optional[str] = None
    reason: Optional[str] = None

class BlacklistedMerchantResponse(BaseModel):
    id: int
    merchant_name: str
    merchant_tax_id: Optional[str]
    reason: Optional[str]
    created_at: datetime

class ExpenseReportCreate(BaseModel):
    title: str
    invoice_ids: List[int]

class ExpenseReportResponse(BaseModel):
    id: int
    report_number: str
    title: str
    creator_id: int
    total_amount: float
    status: str
    created_at: datetime
    invoice_count: int

class UserCreate(BaseModel):
    username: str
    email: Optional[EmailStr] = None
    password: str
    permission_level: Optional[PermissionLevel] = PermissionLevel.EMPLOYEE

class UserResponse(BaseModel):
    id: int
    username: str
    email: Optional[EmailStr]
    permission_level: PermissionLevel
    created_at: datetime

class LoginRequest(BaseModel):
    username: str
    password: str

class LoginResponse(BaseModel):
    access_token: str
    token_type: str
    user: UserResponse

class MonthSummaryResponse(BaseModel):
    month: str
    total_count: int
    pending_count: int
    verified_count: int
    fake_count: int
    duplicate_count: int
    total_amount: float