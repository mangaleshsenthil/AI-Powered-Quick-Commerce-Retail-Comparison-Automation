from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class VerifyRequest(BaseModel):
    query: str = Field(min_length=1, max_length=200)


class VerifyResponse(BaseModel):
    is_product: bool
    requires_quantity: bool
    normalized_product: str | None = None
    reason: str


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=200)
    quantity: str | None = Field(default=None, max_length=80)
    pincode: str | None = Field(default=None, max_length=10)


class RecommendationItem(BaseModel):
    product_id: int | None = None
    title: str | None = None
    reason: str | None = None


class Recommendations(BaseModel):
    best_overall: RecommendationItem | None = None
    best_budget: RecommendationItem | None = None
    highest_rated: RecommendationItem | None = None
    premium: RecommendationItem | None = None
    best_value: RecommendationItem | None = None
    soon_arrival: RecommendationItem | None = None


class ProductOut(BaseModel):
    id: int
    retailer: str
    raw_title: str | None
    brand: str | None
    product: str | None
    quantity: str | None
    availability: str | None
    price: str | None
    delivery_time: str | None
    review: str | None
    rating: float | None
    url: str | None
    timestamp: datetime
    raw: dict[str, Any]


class SearchResponse(BaseModel):
    status: str
    message: str
    session_id: str | None = None
    product: str | None = None
    quantity: str | None = None
    products: list[ProductOut] = Field(default_factory=list)
    summary: str | None = None
    recommendations: Recommendations | None = None


class ChatRequest(BaseModel):
    session_id: str = Field(min_length=1)
    message: str = Field(min_length=1, max_length=1000)


class ChatResponse(BaseModel):
    answer: str
