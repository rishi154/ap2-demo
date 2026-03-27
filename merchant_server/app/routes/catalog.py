"""Merchant product catalog — dev.ucp.shopping.catalog.search / .lookup (draft spec)

The merchant owns the product catalog. Prices here are the authoritative source —
the processor never sees product prices directly; the merchant sends the agreed
amount when it calls the processor for payment authorization.
"""
from fastapi import APIRouter
from pydantic import BaseModel
from typing import Optional, List, Dict, Any

router = APIRouter()

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _price(amount_decimal: float, currency: str = "USD") -> dict:
    return {"amount": int(round(amount_decimal * 100)), "currency": currency}


def _variant(vid: str, title: str, amount_decimal: float) -> dict:
    return {
        "id": vid,
        "title": title,
        "description": {"text": title},
        "price": _price(amount_decimal),
        "availability": {"available": True},
    }


# ---------------------------------------------------------------------------
# Product catalog — authoritative source of products and prices
# ---------------------------------------------------------------------------

PRODUCT_CATALOG = [
    {
        "id": "prod_001",
        "title": "White Running Shoes",
        "description": {"text": "Lightweight running shoes for all terrains"},
        "price_range": {"min": _price(89.99), "max": _price(89.99)},
        "categories": ["Footwear"],
        "variants": [
            _variant("prod_001_v1", "US 8",  89.99),
            _variant("prod_001_v2", "US 9",  89.99),
            _variant("prod_001_v3", "US 10", 89.99),
            _variant("prod_001_v4", "US 11", 89.99),
        ],
        "metadata": {"merchant": "SportZone", "emoji": "👟"},
    },
    {
        "id": "prod_002",
        "title": "Wireless Noise-Cancelling Headphones",
        "description": {"text": "Premium over-ear headphones with active noise cancellation"},
        "price_range": {"min": _price(149.99), "max": _price(149.99)},
        "categories": ["Electronics"],
        "variants": [
            _variant("prod_002_v1", "Black",  149.99),
            _variant("prod_002_v2", "White",  149.99),
            _variant("prod_002_v3", "Silver", 149.99),
        ],
        "metadata": {"merchant": "TechHub", "emoji": "🎧"},
    },
    {
        "id": "prod_003",
        "title": "Stainless Steel Water Bottle",
        "description": {"text": "Insulated stainless steel bottle — keeps drinks cold 24h"},
        "price_range": {"min": _price(34.99), "max": _price(34.99)},
        "categories": ["Sports"],
        "variants": [
            _variant("prod_003_v1", "500ml", 34.99),
            _variant("prod_003_v2", "750ml", 34.99),
            _variant("prod_003_v3", "1L",    34.99),
        ],
        "metadata": {"merchant": "EcoGear", "emoji": "🍶"},
    },
    {
        "id": "prod_004",
        "title": "Laptop Stand — Aluminium",
        "description": {"text": "Adjustable aluminium laptop stand for ergonomic desk setup"},
        "price_range": {"min": _price(59.99), "max": _price(59.99)},
        "categories": ["Accessories"],
        "variants": [
            _variant("prod_004_v1", "Silver",     59.99),
            _variant("prod_004_v2", "Space Grey", 59.99),
        ],
        "metadata": {"merchant": "DeskPro", "emoji": "💻"},
    },
    {
        "id": "prod_005",
        "title": "Organic Cotton T-Shirt",
        "description": {"text": "100% GOTS-certified organic cotton, ethically made"},
        "price_range": {"min": _price(29.99), "max": _price(29.99)},
        "categories": ["Apparel"],
        "variants": [
            _variant("prod_005_v1", "XS", 29.99),
            _variant("prod_005_v2", "S",  29.99),
            _variant("prod_005_v3", "M",  29.99),
            _variant("prod_005_v4", "L",  29.99),
            _variant("prod_005_v5", "XL", 29.99),
        ],
        "metadata": {"merchant": "GreenWear", "emoji": "👕"},
    },
    {
        "id": "prod_006",
        "title": "Smart Watch Fitness Tracker",
        "description": {"text": "Heart rate, GPS, sleep tracking — 7-day battery life"},
        "price_range": {"min": _price(199.99), "max": _price(199.99)},
        "categories": ["Electronics"],
        "variants": [
            _variant("prod_006_v1", "Black",     199.99),
            _variant("prod_006_v2", "Rose Gold", 199.99),
        ],
        "metadata": {"merchant": "TechHub", "emoji": "⌚"},
    },
]

_CATALOG_INDEX = {p["id"]: p for p in PRODUCT_CATALOG}
_UCP_CATALOG_META = {"version": "2026-01-23"}


# ---------------------------------------------------------------------------
# Request models
# ---------------------------------------------------------------------------

class _PriceFilter(BaseModel):
    min: Optional[int] = None
    max: Optional[int] = None


class _CatalogFilters(BaseModel):
    categories: Optional[List[str]] = None
    price: Optional[_PriceFilter] = None


class _CatalogPagination(BaseModel):
    limit: int = 20
    cursor: Optional[str] = None


class CatalogSearchRequest(BaseModel):
    query: Optional[str] = None
    filters: Optional[_CatalogFilters] = None
    pagination: Optional[_CatalogPagination] = None
    context: Optional[Dict[str, Any]] = None
    signals: Optional[Dict[str, Any]] = None


class CatalogLookupRequest(BaseModel):
    ids: List[str]
    context: Optional[Dict[str, Any]] = None
    signals: Optional[Dict[str, Any]] = None


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.post("/catalog/search")
async def catalog_search(req: CatalogSearchRequest):
    """UCP Catalog search — dev.ucp.shopping.catalog.search (draft spec)"""
    results = list(PRODUCT_CATALOG)
    pagination = req.pagination or _CatalogPagination()

    if req.query:
        q = req.query.lower()
        results = [p for p in results if q in p["title"].lower()
                   or any(q in c.lower() for c in p["categories"])]

    if req.filters:
        if req.filters.categories:
            cats = [c.lower() for c in req.filters.categories]
            results = [p for p in results if any(c.lower() in cats for c in p["categories"])]
        if req.filters.price:
            if req.filters.price.min is not None:
                results = [p for p in results if p["price_range"]["min"]["amount"] >= req.filters.price.min]
            if req.filters.price.max is not None:
                results = [p for p in results if p["price_range"]["min"]["amount"] <= req.filters.price.max]

    total = len(results)
    results = results[:pagination.limit]

    return {
        "ucp": _UCP_CATALOG_META,
        "products": results,
        "pagination": {"has_next_page": total > pagination.limit, "total_count": total},
        "messages": [],
    }


@router.post("/catalog/lookup")
async def catalog_lookup(req: CatalogLookupRequest):
    """UCP Catalog lookup — dev.ucp.shopping.catalog.lookup (draft spec)"""
    products = []
    for id_ in req.ids:
        product = _CATALOG_INDEX.get(id_)
        if product:
            products.append({**product, "inputs": [{"id": id_, "match": "exact"}]})
    return {
        "ucp": _UCP_CATALOG_META,
        "products": products,
        "messages": [],
    }
