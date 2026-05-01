"""Brand endpoints — derived brand profiles."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.workers.tasks import store

router = APIRouter(prefix="/api", tags=["brands"])


@router.get("/brands")
async def list_brands():
    return list(store.brands.values())


@router.get("/brands/{brand_id}")
async def get_brand(brand_id: str):
    brand = store.brands.get(brand_id)
    if not brand:
        raise HTTPException(404, "Brand not found")
    return brand
