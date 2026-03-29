"use client";

import React from "react";

interface Message {
  role: "user" | "assistant";
  content: string;
}

interface ChatInterfaceProps {
  messages: Message[];
  input: string;
  loading: boolean;
  onInputChange: (value: string) => void;
  onSubmit: (e: React.FormEvent) => void;
  messagesEndRef: React.RefObject<HTMLDivElement | null>;
}

export default function ChatInterface({
  messages,
  input,
  loading,
  onInputChange,
  onSubmit,
  messagesEndRef,
}: ChatInterfaceProps) {
  return (
    <div className="flex flex-col h-[calc(100vh-180px)]">
      <div className="flex-1 overflow-y-auto space-y-4 pr-4">
        {messages.length === 0 && (
          <div className="flex items-center justify-center h-full text-gray-500">
            <div className="text-center">
              <h2 className="text-2xl font-semibold mb-2">SOVEREIGN</h2>
              <p className="text-sm">Self-owned local-first AI orchestration</p>
              <p className="text-xs mt-2">No cloud. No telemetry. Your inference.</p>
            </div>
          </div>
        )}
        {messages.map((msg, i) => (
          <div
            key={i}
            className={`p-4 rounded-lg ${
              msg.role === "user" ? "message-user" : "message-assistant"
            }`}
          >
            <div className="text-xs text-gray-400 mb-1 font-medium uppercase">
              {msg.role === "user" ? "You" : "SOVEREIGN"}
            </div>
            <div className="whitespace-pre-wrap text-sm leading-relaxed">
              {msg.content}
            </div>
          </div>
        ))}
        {loading && (
          <div className="message-assistant p-4 rounded-lg">
            <div className="text-xs text-gray-400 mb-1 font-medium uppercase">
              SOVEREIGN
            </div>
            <div className="flex items-center gap-2">
              <div className="w-2 h-2 bg-sovereign-500 rounded-full animate-pulse" />
              <div className="w-2 h-2 bg-sovereign-500 rounded-full animate-pulse delay-75" />
              <div className="w-2 h-2 bg-sovereign-500 rounded-full animate-pulse delay-150" />
            </div>
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>

      <form onSubmit={onSubmit} className="mt-4 flex gap-3">
        <input
          type="text"
          value={input}
          onChange={(e) => onInputChange(e.target.value)}
          placeholder="Ask SOVEREIGN anything..."
          className="flex-1 bg-[#1a1a1a] border border-gray-700 rounded-lg px-4 py-3 text-sm focus:outline-none focus:border-sovereign-500 transition-colors"
          disabled={loading}
        />
        <button
          type="submit"
          disabled={loading || !input.trim()}
          className="bg-sovereign-600 hover:bg-sovereign-700 disabled:bg-gray-700 disabled:text-gray-500 text-white px-6 py-3 rounded-lg text-sm font-medium transition-colors"
        >
          {loading ? "Thinking..." : "Send"}
        </button>
      </form>
    </div>
  );
}