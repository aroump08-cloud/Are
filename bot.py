import io
import os
import json
import httpx
from pypdf import PdfReader
from telegram import Update
from telegram.ext import (
ApplicationBuilder,
CommandHandler,
MessageHandler,
ContextTypes,
filters,
)
BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
OPENROUTER_API_KEY = os.environ["OPENROUTER_API_KEY"]
DEFAULT_MODEL = os.environ.get("OPENROUTER_MODEL", "openrouter/auto")
هەلگرتنا مۆدێل و مێژوویێ گفتوگۆیێ بۆ هەر چاتەکێ
CHAT_MODELS: dict[int, str] = {}
CHAT_HISTORY: dict[int, list[dict]] = {}
MAX_HISTORY = 12
PRESET_MODELS = {
"auto": "openrouter/auto",
"gpt": "openai/gpt-4o-mini",
"claude": "anthropic/claude-3.5-sonnet",
"gemini": "google/gemini-2.0-flash-001",
"deepseek": "deepseek/deepseek-chat",
"llama": "meta-llama/llama-3.3-70b-instruct",
}
def get_model(chat_id: int) -> str:
return CHAT_MODELS.get(chat_id, DEFAULT_MODEL)
def get_history(chat_id: int) -> list[dict]:
return CHAT_HISTORY.setdefault(chat_id, [])
def append_history(chat_id: int, role: str, content):
hist = get_history(chat_id)
hist.append({"role": role, "content": content})
if len(hist) > MAX_HISTORY:
del hist[: len(hist) - MAX_HISTORY]
async def call_openrouter(messages: list[dict], model: str) -> str:
url = "https://openrouter.ai/api/v1/chat/completions"
headers = {
"Authorization": f"Bearer {OPENROUTER_API_KEY}",
"Content-Type": "application/json",
"HTTP-Referer": "https://github.com",
"X-Title": "Telegram Multi-Model Bot",
}
payload = {
"model": model,
"messages": messages,
}
async with httpx.AsyncClient(timeout=90.0) as client:
res = await client.post(url, headers=headers, json=payload)
if res.status_code >= 400:
return f"هەڵە ژ OpenRouter ({res.status_code}): {res.text[:600]}"
data = res.json()
choices = data.get("choices") or []
if not choices:
return "چ بەرسڤەک ژ مۆدێلێ نەهات."
msg = choices[0].get("message", {})
content = msg.get("content", "")
if isinstance(content, list):
parts = [p.get("text", "") for p in content if isinstance(p, dict)]
return "\n".join(p for p in parts if p).strip() or "بەرسڤا دەقی نەبوو."
return str(content).strip() or "بەرسڤا بەتاڵ هات."
async def send_long_text(update: Update, text: str):
chunk_size = 3900
for i in range(0, len(text), chunk_size):
await update.message.reply_text(text[i : i + chunk_size])
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
chat_id = update.effective_chat.id
model = get_model(chat_id)
await update.message.reply_text(
f"سڵاو! بۆتێ فرەمۆدێل یێ ئامادەیە.\n"
f"مۆدێلێ نۆکە: {model}\n\n"
f"فەرمانان:\n"
f"/model <ناڤ یان کورتە> — گۆڕینا مۆدێلی (auto, gpt, claude, gemini, deepseek, llama)\n"
f"/models — نیشاندانا مۆدێلێن حازر\n"
f"/clear — ژێبرنا مێژوویێ گفتوگۆیێ\n\n"
f"دشیێ دەق، وێنە، PDF، TXT، CSV، JSON، MD یان فایلێن کۆدی بنێری.",
parse_mode="Markdown",
)
async def models_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
chat_id = update.effective_chat.id
current = get_model(chat_id)
lines = [f"مۆدێلێ چالاک: {current}", "", "کورتەیێن حازر:"]
for k, v in PRESET_MODELS.items():
lines.append(f"- {k} -> {v}")
lines.append("\nنموونە: /model gemini یان /model openai/gpt-4o-mini")
await update.message.reply_text("\n".join(lines))
async def model_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
chat_id = update.effective_chat.id
if not context.args:
await update.message.reply_text(f"مۆدێلێ نۆکە: {get_model(chat_id)}\nبکاربینە: /model <ناڤ>")
return
choice = " ".join(context.args).strip()
chosen = PRESET_MODELS.get(choice.lower(), choice)
CHAT_MODELS[chat_id] = chosen
await update.message.reply_text(f"مۆدێل هاتە گۆڕین بۆ: {chosen}")
async def clear_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
chat_id = update.effective_chat.id
CHAT_HISTORY[chat_id] = []
await update.message.reply_text("مێژوویێ گفتوگۆیێ هاتە ژێبرن.")
async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
chat_id = update.effective_chat.id
user_text = update.message.text or ""
model = get_model(chat_id)
append_history(chat_id, "user", user_text)
messages = [{"role": "system", "content": "Be helpful, accurate, clear, and concise."}] + get_history(chat_id)
