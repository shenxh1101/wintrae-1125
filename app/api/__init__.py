from fastapi import APIRouter

from app.api import auth, invoices, blacklist, expense_reports, batch, export

router = APIRouter()

router.include_router(auth.router, prefix="/auth", tags=["auth"])
router.include_router(invoices.router, prefix="/invoices", tags=["invoices"])
router.include_router(blacklist.router, prefix="/blacklist", tags=["blacklist"])
router.include_router(expense_reports.router, prefix="/expense-reports", tags=["expense-reports"])
router.include_router(batch.router, prefix="/batch", tags=["batch"])
router.include_router(export.router, prefix="/export", tags=["export"])