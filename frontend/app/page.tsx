"use client";

import { useState, useRef, useEffect } from "react";
import ChatInterface from "@/components/ChatInterface";
import EvaluationScore from "@/components/EvaluationScore";
import ProvenancePanel from "@/components/ProvenancePanel";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

interface Message {
  role: "user" | "assistant";
  content: string;
  evaluation?: {
    composite_score: number;
    grounding_score: number;
    coherence_score: number;
    hallucination_penalty: number;
  };
  provenance?: {
    source_documents: string[];
    activated_personas: string[];
    flagged_claims: string[];
  };
}

export default function Home() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [sessionId] = useState(() => crypto.randomUUID());
  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || loading) return;

    const userMessage: Message = { role: "user", content: input };
    setMessages((prev) => [...prev, userMessage]);
    setInput("");
    setLoading(true);

    try {
      const response = await fetch(`${API_BASE}/query`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query: input, session_id: sessionId }),
      });

      if (!response.ok) throw new Error(`HTTP ${response.status}`);

      const data = await response.json();
      const assistantMessage: Message = {
        role: "assistant",
        content: data.response || "No response generated.",
        evaluation: data.evaluation,
        provenance: data.provenance,
      };
      setMessages((prev) => [...prev, assistantMessage]);
    } catch (err) {
      const errorMessage: Message = {
        role: "assistant",
        content: `Error: ${err instanceof Error ? err.message : "Connection failed. Ensure SOVEREIGN API is running on port 8000."}`,
      };
      setMessages((prev) => [...prev, errorMessage]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
      <div className="lg:col-span-3">
        <ChatInterface
          messages={messages}
          input={input}
          loading={loading}
          onInputChange={setInput}
          onSubmit={handleSubmit}
          messagesEndRef={messagesEndRef}
        />
      </div>
      <div className="space-y-4">
        {messages.length > 0 && messages[messages.length - 1].evaluation && (
          <EvaluationScore evaluation={messages[messages.length - 1].evaluation!} />
        )}
        {messages.length > 0 && messages[messages.length - 1].provenance && (
          <ProvenancePanel provenance={messages[messages.length - 1].provenance!} />
        )}
      </div>
    </div>
  );
}