"use client";

import { useMutation } from "@tanstack/react-query";
import { AnimatePresence, motion } from "framer-motion";
import { Bot, ChevronDown, ExternalLink, Filter, Loader2, MessageSquare, PackageSearch, Search, Send, Sparkles } from "lucide-react";
import { FormEvent, useMemo, useState } from "react";
import { ThemeToggle } from "@/components/theme-toggle";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Product, SearchResponse, searchProducts, sendChat } from "@/lib/api";
import { cn } from "@/lib/utils";

const retailerTone: Record<string, string> = {
  Blinkit: "bg-yellow-400 text-zinc-950",
  BigBasket: "bg-emerald-600 text-white",
  DMart: "bg-sky-600 text-white",
  Zepto: "bg-violet-600 text-white",
};

export default function Home() {
  const [pincode, setPincode] = useState("");
  const [query, setQuery] = useState("");
  const [quantity, setQuantity] = useState("");
  const [result, setResult] = useState<SearchResponse | null>(null);
  const [chatInput, setChatInput] = useState("");
  const [chat, setChat] = useState<{ role: "user" | "assistant"; content: string }[]>([]);

  const searchMutation = useMutation({
    mutationFn: () => searchProducts(query, quantity, pincode),
    onSuccess: (data) => {
      setResult(data);
      if (data.status === "requires_quantity") setQuantity("");
      if (data.status === "complete") setChat([]);
    },
  });

  const chatMutation = useMutation({
    mutationFn: () => sendChat(result?.session_id ?? "", chatInput),
    onSuccess: (answer) => {
      setChat((items) => [...items, { role: "assistant", content: answer }]);
      setChatInput("");
    },
  });

  const availableCount = useMemo(() => result?.products.filter((item) => item.availability === "available").length ?? 0, [result]);

  function submitSearch(event: FormEvent) {
    event.preventDefault();
    searchMutation.mutate();
  }

  function submitChat(event: FormEvent) {
    event.preventDefault();
    if (!chatInput.trim() || !result?.session_id) return;
    setChat((items) => [...items, { role: "user", content: chatInput }]);
    chatMutation.mutate();
  }

  return (
    <main className="min-h-screen">
      <header className="border-b bg-card/80 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-4">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-md bg-primary text-primary-foreground">
              <PackageSearch className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-xl font-semibold">AI-Powered Quick Commerce Retail Comparison Automation</h1>
              <p className="text-sm text-muted-foreground">Local AI procurement workflow powered by Crawl4AI and Ollama</p>
            </div>
          </div>
          <ThemeToggle />
        </div>
      </header>

      <section className="mx-auto grid max-w-7xl gap-5 px-4 py-6 lg:grid-cols-[360px_1fr]">
        <div className="space-y-5">
          <Card className="p-4">
            <form className="space-y-3" onSubmit={submitSearch}>
              <div>
                <label className="text-sm font-medium">Pincode (Optional)</label>
                <div className="mt-2 mb-4">
                  <Input value={pincode} onChange={(event) => setPincode(event.target.value)} placeholder="Enter 6-digit Pincode" maxLength={6} />
                </div>
              </div>
              <div>
                <label className="text-sm font-medium">Product</label>
                <div className="mt-2 flex gap-2">
                  <Input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Sugar, football, laptop" />
                  <Button className="w-11 px-0" disabled={!query.trim() || searchMutation.isPending} title="Search">
                    {searchMutation.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Search className="h-4 w-4" />}
                  </Button>
                </div>
              </div>
              <AnimatePresence>
                {(quantity || result?.status === "requires_quantity") && (
                  <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }}>
                    <label className="text-sm font-medium">Quantity</label>
                    <Input className="mt-2" value={quantity} onChange={(event) => setQuantity(event.target.value)} placeholder="1 kg, 500 g, 2 l" />
                  </motion.div>
                )}
              </AnimatePresence>
              {result?.message && <p className={cn("text-sm", result.status === "invalid_product" ? "text-destructive" : "text-muted-foreground")}>{result.message}</p>}
            </form>
          </Card>

          <Card className="p-4">
            <div className="mb-3 flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-accent" />
              <h2 className="font-semibold">AI Summary</h2>
            </div>
            <p className="text-sm leading-6 text-muted-foreground">
              {result?.summary ?? "Search for a product to generate comparison reasoning, recommendations, and chat context."}
            </p>
          </Card>

          <ChatPanel
            disabled={!result?.session_id}
            chat={chat}
            input={chatInput}
            loading={chatMutation.isPending}
            setInput={setChatInput}
            onSubmit={submitChat}
          />
        </div>

        <div className="space-y-5">
          <div className="grid gap-3 sm:grid-cols-3">
            <Metric label="Products" value={String(result?.products.length ?? 0)} />
            <Metric label="Available" value={String(availableCount)} />
            <Metric label="Quantity" value={result?.quantity || "Item"} />
          </div>

          <RecommendationGrid result={result} setChatInput={setChatInput} />
          <ComparisonTable products={result?.products ?? []} />
        </div>
      </section>
    </main>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <Card className="p-4">
      <p className="text-sm text-muted-foreground">{label}</p>
      <p className="mt-1 text-2xl font-semibold">{value}</p>
    </Card>
  );
}

function RecommendationGrid({ result, setChatInput }: { result: SearchResponse | null; setChatInput: (v: string) => void }) {
  const entries = Object.entries(result?.recommendations ?? {});
  if (!entries.length) return null;
  return (
    <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
      {entries.map(([key, rec], index) => {
        if (!rec) return null;
        const matchingProduct = result?.products.find((p) => p.id === rec.product_id);
        const url = matchingProduct?.url;

        return (
          <motion.div key={key} initial={{ y: 12, opacity: 0 }} animate={{ y: 0, opacity: 1 }} transition={{ delay: index * 0.04 }}>
            <Card className="flex h-full flex-col p-4">
              <div className="flex-1">
                <p className="text-xs font-semibold uppercase tracking-wide text-primary">{key.replaceAll("_", " ")}</p>
                <h3 className="mt-2 font-semibold">{rec.title || "No Recommendation"}</h3>
                <p className="mt-2 text-sm leading-6 text-muted-foreground">{rec.reason || ""}</p>
              </div>

              <div className="mt-4 flex items-center gap-2 border-t pt-3">
                {url && (
                  <Button variant="outline" size="sm" className="flex-1 gap-2" onClick={() => window.open(url, "_blank", "noopener,noreferrer")}>
                    View Item <ExternalLink className="h-3 w-3" />
                  </Button>
                )}
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => {
                    setChatInput(`@${rec.title} `);
                    // Focus the chat input (optional, assuming we have an ID on it or user just scrolls)
                    document.getElementById("chat-input")?.focus();
                  }}
                  title="Ask AI about this product"
                >
                  @ Mention
                </Button>
              </div>
            </Card>
          </motion.div>
        );
      })}
    </div>
  );
}

function ComparisonTable({ products }: { products: Product[] }) {
  const [show, setShow] = useState(false);
  const [selectedRetailers, setSelectedRetailers] = useState<string[]>([]);

  if (!products.length) return null;

  const availableRetailers = Array.from(new Set(products.map((p) => p.retailer)));
  const activeRetailers = selectedRetailers.length > 0 ? selectedRetailers : availableRetailers;
  const filteredProducts = products.filter((p) => activeRetailers.includes(p.retailer));

  return (
    <Card className="overflow-hidden mt-2">
      <div className="flex items-center justify-between border-b p-4">
        <h2 className="font-semibold text-lg">Comparison Table</h2>
        <Button variant="outline" size="sm" onClick={() => setShow(!show)}>
          {show ? "Hide Table" : "Show Table"}
        </Button>
      </div>
      {show && (
        <div className="p-4">
          <div className="mb-4 flex flex-wrap gap-2">
            {availableRetailers.map((r) => {
              const isSelected = activeRetailers.includes(r);
              return (
                <Button
                  key={r}
                  variant={isSelected ? "default" : "secondary"}
                  size="sm"
                  onClick={() => {
                    if (selectedRetailers.length === 1 && selectedRetailers[0] === r) {
                      setSelectedRetailers([]);
                    } else {
                      setSelectedRetailers([r]);
                    }
                  }}
                >
                  {r}
                </Button>
              );
            })}
            {selectedRetailers.length > 0 && (
              <Button variant="ghost" size="sm" onClick={() => setSelectedRetailers([])}>
                Clear Filter
              </Button>
            )}
          </div>
          <div className="overflow-x-auto rounded-md border">
            <table className="w-full min-w-[800px] text-left text-sm">
              <thead className="bg-muted/70 text-muted-foreground border-b">
                <tr>
                  {["Retailer", "Brand", "Product", "Qty", "Price", "Delivery Time", "Rating", "Availability", "Link"].map((head) => (
                    <th key={head} className="px-4 py-3 font-medium">{head}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {filteredProducts.map((item) => (
                  <tr key={item.id} className="border-t transition-colors hover:bg-muted/50">
                    <td className="px-4 py-3"><RetailerBadge retailer={item.retailer} /></td>
                    <td className="px-4 py-3">{item.brand ?? "-"}</td>
                    <td className="px-4 py-3 font-medium">{item.raw_title ?? item.product ?? "-"}</td>
                    <td className="px-4 py-3 whitespace-nowrap">{item.quantity ?? "-"}</td>
                    <td className="px-4 py-3 font-semibold text-primary">{item.price ?? "-"}</td>
                    <td className="px-4 py-3 whitespace-nowrap text-muted-foreground">{item.delivery_time ?? "-"}</td>
                    <td className="px-4 py-3">{item.rating ?? "-"}</td>
                    <td className="px-4 py-3">{item.availability ?? "unknown"}</td>
                    <td className="px-4 py-3">
                      {item.url ? (
                        <a href={item.url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-xs font-medium text-primary hover:underline whitespace-nowrap">
                          Open <ExternalLink className="h-3 w-3" />
                        </a>
                      ) : (
                        "-"
                      )}
                    </td>
                  </tr>
                ))}
                {!filteredProducts.length && (
                  <tr>
                    <td className="px-4 py-8 text-center text-muted-foreground" colSpan={8}>No products match the selected filters.</td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </Card>
  );
}

function ChatPanel({ disabled, chat, input, loading, setInput, onSubmit }: {
  disabled: boolean;
  chat: { role: "user" | "assistant"; content: string }[];
  input: string;
  loading: boolean;
  setInput: (value: string) => void;
  onSubmit: (event: FormEvent) => void;
}) {
  return (
    <Card className="p-4">
      <div className="mb-3 flex items-center gap-2">
        <MessageSquare className="h-4 w-4 text-primary" />
        <h2 className="font-semibold">Chat</h2>
      </div>
      <div className="h-48 space-y-3 overflow-y-auto rounded-md border bg-background p-3">
        {chat.length === 0 && <p className="text-sm text-muted-foreground">Ask follow-ups after a comparison completes.</p>}
        {chat.map((turn, index) => (
          <div key={index} className={cn("rounded-md p-3 text-sm", turn.role === "user" ? "ml-8 bg-primary text-primary-foreground" : "mr-8 bg-muted")}>
            {turn.role === "assistant" && <Bot className="mb-2 h-4 w-4" />}
            {turn.content}
          </div>
        ))}
      </div>
      <form className="mt-3 flex gap-2" onSubmit={onSubmit}>
        <Input id="chat-input" disabled={disabled || loading} value={input} onChange={(event) => setInput(event.target.value)} placeholder="Show only in-stock products" />
        <Button className="w-11 px-0" disabled={disabled || loading || !input.trim()} title="Send">
          {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
        </Button>
      </form>
    </Card>
  );
}

function RetailerBadge({ retailer }: { retailer: string }) {
  return <span className={cn("inline-flex rounded px-2 py-1 text-xs font-semibold", retailerTone[retailer] ?? "bg-muted")}>{retailer}</span>;
}

function Info({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-md bg-muted p-3">
      <p className="text-xs text-muted-foreground">{label}</p>
      <p className="mt-1 font-medium">{value}</p>
    </div>
  );
}
