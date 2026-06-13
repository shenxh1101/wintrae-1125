from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List

from app import models, schemas
from app.db import get_db
from app.security import require_permission

router = APIRouter()

@router.post("/merchants", response_model=schemas.BlacklistedMerchantResponse)
def add_blacklisted_merchant(
    merchant_data: schemas.BlacklistedMerchantCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_permission)
):
    existing = db.query(models.BlacklistedMerchant).filter(
        models.BlacklistedMerchant.merchant_name == merchant_data.merchant_name
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="商户已在黑名单中")
    
    merchant = models.BlacklistedMerchant(
        merchant_name=merchant_data.merchant_name,
        merchant_tax_id=merchant_data.merchant_tax_id,
        reason=merchant_data.reason
    )
    db.add(merchant)
    db.commit()
    db.refresh(merchant)
    return merchant

@router.get("/merchants", response_model=List[schemas.BlacklistedMerchantResponse])
def list_blacklisted_merchants(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_permission)
):
    merchants = db.query(models.BlacklistedMerchant).all()
    return merchants

@router.delete("/merchants/{merchant_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_blacklisted_merchant(
    merchant_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_permission)
):
    merchant = db.query(models.BlacklistedMerchant).filter(
        models.BlacklistedMerchant.id == merchant_id
    ).first()
    if not merchant:
        raise HTTPException(status_code=404, detail="商户不存在")
    
    db.delete(merchant)
    db.commit()

@router.get("/check/{sale_name}")
def check_blacklist(
    sale_name: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(require_permission)
):
    merchant = db.query(models.BlacklistedMerchant).filter(
        models.BlacklistedMerchant.merchant_name.ilike(f"%{sale_name}%")
    ).first()
    
    if merchant:
        return {"is_blacklisted": True, "merchant_name": merchant.merchant_name, "reason": merchant.reason}
    return {"is_blacklisted": False}