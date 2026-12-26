"use client";

import { Bot, Loader2, MessageCircle, Send, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { sendChatMessage } from "@/lib/api";

const QUICK_PROMPTS = [
  "কোর্স কীভাবে কিনব?",
  "Instructor kivabe course banabe?",
  "How does Admin approve a course?",
];

export function AiChatbot() {
  const [open, setOpen] = useState(false);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      text: "আসসালামু আলাইকুম! আমি Shikhbe Shobai AI Assistant। বাংলা, English বা Banglish — যেভাবে খুশি প্রশ্ন করুন!",
    },
  ]);
  const endRef = useRef(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, open, loading]);

  const handleSend = async (rawText) => {
    const text = (rawText ?? input).trim();
    if (!text || loading) return;

    const nextHistory = [...messages, { role: "user", text }];
    setMessages(nextHistory);
    setInput("");
    setLoading(true);

    try {
      const res = await sendChatMessage(text, messages.slice(-8));
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          text: res?.reply || "Sorry, I could not generate a response right now.",
        },
      ]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          text:
            err.message ||
            "Unable to reach the assistant right now. Please make sure the backend server is running.",
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed bottom-5 right-5 z-[9999] flex flex-col items-end gap-3">
      {open && (
        <div
          role="dialog"
          aria-label="Shikhbe Shobai AI Chatbot"
          className="w-[340px] sm:w-[380px] h-[500px] max-h-[80vh] rounded-2xl bg-surface-container-lowest shadow-2xl border border-surface-container flex flex-col overflow-hidden"
        >
          {/* Header */}
          <div className="px-4 py-3 bg-primary-container text-on-primary flex items-center justify-between gap-2 shrink-0">
            <div className="flex items-center gap-2.5 min-w-0">
              <div className="w-8 h-8 rounded-full bg-white/15 flex items-center justify-center shrink-0">
                <Bot className="w-5 h-5" aria-hidden="true" />
              </div>
              <div className="min-w-0">
                <p className="font-title-md text-sm font-bold leading-tight truncate">
                  Shikhbe Shobai AI
                </p>
                <p className="text-[11px] opacity-85 truncate">
                  বাংলা • English • Banglish
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => setOpen(false)}
              aria-label="Close chatbot"
              className="p-1.5 rounded-lg hover:bg-white/15 transition-colors"
            >
              <X className="w-4 h-4" aria-hidden="true" />
            </button>
          </div>

          {/* Messages */}
          <div className="flex-1 overflow-y-auto p-3.5 space-y-3 bg-surface-container-low/40">
            {messages.map((msg, idx) => (
              <div
                key={idx}
                className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}
              >
                <div
                  className={`max-w-[85%] px-3.5 py-2.5 rounded-2xl font-body-sm text-sm whitespace-pre-wrap leading-relaxed shadow-sm ${
                    msg.role === "user"
                      ? "bg-primary-container text-on-primary rounded-br-sm"
                      : "bg-surface-container-lowest text-on-surface rounded-bl-sm"
                  }`}
                >
                  {msg.text}
                </div>
              </div>
            ))}

            {loading && (
              <div className="flex justify-start">
                <div className="px-3.5 py-2.5 rounded-2xl rounded-bl-sm bg-surface-container-lowest text-on-surface-variant shadow-sm flex items-center gap-2 text-sm">
                  <Loader2 className="w-4 h-4 animate-spin text-primary" aria-hidden="true" />
                  <span>Thinking...</span>
                </div>
              </div>
            )}

            {messages.length === 1 && !loading && (
              <div className="flex flex-wrap gap-1.5 pt-1">
                {QUICK_PROMPTS.map((prompt) => (
                  <button
                    key={prompt}
                    type="button"
                    onClick={() => handleSend(prompt)}
                    className="text-xs px-2.5 py-1.5 rounded-full bg-surface-container text-on-surface hover:bg-surface-container-high transition-colors"
                  >
                    {prompt}
                  </button>
                ))}
              </div>
            )}
            <div ref={endRef} />
          </div>

          {/* Input */}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              handleSend();
            }}
            className="p-3 bg-surface-container-lowest border-t border-surface-container flex items-center gap-2 shrink-0"
          >
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Write in বাংলা, English, or Banglish..."
              className="flex-1 px-3 py-2 rounded-xl bg-surface-container-low text-on-surface text-sm focus:outline-none focus:ring-2 focus:ring-primary-container/25"
            />
            <button
              type="submit"
              disabled={loading || !input.trim()}
              aria-label="Send message"
              className="w-9 h-9 rounded-xl bg-primary-container text-on-primary flex items-center justify-center hover:bg-primary transition-colors disabled:opacity-50 shrink-0"
            >
              <Send className="w-4 h-4" aria-hidden="true" />
            </button>
          </form>
        </div>
      )}

      <button
        type="button"
        onClick={() => setOpen((prev) => !prev)}
        aria-label={open ? "Close AI Assistant" : "Open AI Assistant"}
        className="w-14 h-14 rounded-full bg-primary-container hover:bg-primary text-on-primary shadow-xl flex items-center justify-center transition-transform hover:scale-105"
      >
        {open ? (
          <X className="w-6 h-6" aria-hidden="true" />
        ) : (
          <MessageCircle className="w-6 h-6" aria-hidden="true" />
        )}
      </button>
    </div>
  );
}
