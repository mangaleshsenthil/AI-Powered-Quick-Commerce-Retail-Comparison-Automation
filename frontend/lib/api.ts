export type Product = {
  id: number;
  retailer: string;
  raw_title: string | null;
  brand: string | null;
  product: string | null;
  quantity: string | null;
  availability: string | null;
  price: string | null;
  delivery_time: string | null;
  review: string | null;
  rating: number | null;
  url: string | null;
  timestamp: string;
};

export type Recommendation = {
  product_id: number | null;
  title: string;
  reason: string;
};

export type SearchResponse = {
  status: "invalid_product" | "requires_quantity" | "complete";
  message: string;
  session_id: string | null;
  product: string | null;
  quantity: string | null;
  products: Product[];
  summary: string | null;
  recommendations: Record<string, Recommendation> | null;
};

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

export async function searchProducts(query: string, quantity?: string, pincode?: string): Promise<SearchResponse> {
  const response = await fetch(`${API_BASE}/api/search`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query, quantity: quantity || null, pincode: pincode || null }),
  });
  if (!response.ok) throw new Error("Search failed");
  return response.json();
}

export async function sendChat(sessionId: string, message: string): Promise<string> {
  const response = await fetch(`${API_BASE}/api/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ session_id: sessionId, message }),
  });
  if (!response.ok) throw new Error("Chat failed");
  const data = await response.json();
  return data.answer;
}
