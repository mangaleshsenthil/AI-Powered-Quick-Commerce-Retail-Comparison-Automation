from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.core.config import Settings, get_settings
from backend.database.session import get_db
from backend.llm.ollama import OllamaClient
from backend.schemas.product import ChatRequest, ChatResponse, SearchRequest, SearchResponse, VerifyRequest, VerifyResponse
from backend.services.comparison import ComparisonService
from backend.services.crawler import CrawlerService
from backend.services.verification import VerificationService

router = APIRouter(prefix="/api", tags=["products"])


@router.post("/verify", response_model=VerifyResponse)
async def verify_product(payload: VerifyRequest) -> VerifyResponse:
    verifier = VerificationService(OllamaClient())
    return VerifyResponse(**await verifier.verify(payload.query))


@router.post("/search", response_model=SearchResponse)
async def search_products(
    payload: SearchRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> SearchResponse:
    llm = OllamaClient(settings)
    verifier = VerificationService(llm)
    verification = await verifier.verify(payload.query)

    if not verification["is_product"]:
        return SearchResponse(status="invalid_product", message="Please enter a valid product.")

    if verification["requires_quantity"] and not payload.quantity:
        return SearchResponse(
            status="requires_quantity",
            message="Please specify the quantity (e.g., 1 kg, 500 g, 2 kg).",
            product=verification["normalized_product"],
        )

    try:
        import sqlite3
        with sqlite3.connect(settings.sqlite_path) as conn:
            conn.execute("DELETE FROM chat_turns")
            conn.execute("DELETE FROM products")
            conn.execute("DELETE FROM crawl_results")
            conn.commit()
    except Exception as e:
        print(f"Error clearing db: {e}")

    product = verification["normalized_product"] or payload.query
    crawler = CrawlerService(settings.crawl_retailers)
    raw_results = await crawler.crawl(product, payload.quantity, payload.pincode)

    comparer = ComparisonService(db, llm)
    snapshots = await comparer.store_processed(raw_results, product=product, quantity=payload.quantity)
    comparison = await comparer.compare(snapshots, product=product, quantity=payload.quantity)
    session_id = comparer.start_session(
        product=product,
        quantity=payload.quantity,
        product_ids=[item.id for item in snapshots],
        summary=str(comparison.get("summary", "")),
        recommendations=comparison.get("recommendations", {}),
    )

    try:
        import datetime
        import shutil
        from pathlib import Path
        
        timestamp = datetime.datetime.now().strftime("%Y_%m_%d_%H_%M_%S")
        backup_dir = Path("data_stored")
        backup_dir.mkdir(parents=True, exist_ok=True)
        backup_path = backup_dir / f"data_{timestamp}.sqlite3"
        
        shutil.copy2(settings.sqlite_path, backup_path)
    except Exception as e:
        print(f"Error backing up db: {e}")

    return SearchResponse(
        status="complete",
        message="Comparison complete.",
        session_id=session_id,
        product=product,
        quantity=payload.quantity,
        products=[comparer.to_public_dict(item) for item in snapshots],
        summary=comparison.get("summary"),
        recommendations=comparison.get("recommendations"),
    )


@router.post("/chat", response_model=ChatResponse)
async def chat(payload: ChatRequest, db: Session = Depends(get_db)) -> ChatResponse:
    comparer = ComparisonService(db, OllamaClient())
    answer = await comparer.chat(session_id=payload.session_id, message=payload.message)
    return ChatResponse(answer=answer)
