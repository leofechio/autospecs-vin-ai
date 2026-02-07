import os
import asyncio
from typing import Optional
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes
from dotenv import load_dotenv

from app.utils.sanitizer import sanitize_input, detect_input_type
from app.services.scrapers import (
    get_plate_info_oscaro, 
    vin_decoder, 
    calculate_environmental_label, 
    get_vehicle_image,
    search_market_price,
    search_parts
)

load_dotenv()

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "8194212769:AAHhNs0qOHovD9e2GCNYRAls5whWySKAPGk")

app = FastAPI(title="AutoSpecs Master API")
templates = Jinja2Templates(directory="app/templates")

# --- Telegram Bot Logic ---

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🏎️ *Bem-vindo ao AutoSpecs Master!*\n\n"
        "Envie uma *Placa Espanhola* ou um *VIN (Chassi)* para obter a ficha técnica completa.\n\n"
        "Exemplos:\n"
        "• `1234BBB` (Placa Moderna)\n"
        "• `M1234AB` (Placa Antiga)\n"
        "• `WBA...` (17 caracteres VIN)",
        parse_mode="Markdown"
    )

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_input = update.message.text
    sanitized = sanitize_input(user_input)
    input_type = detect_input_type(sanitized)

    status_msg = await update.message.reply_text("🔍 *Limpando entrada...*", parse_mode="Markdown")

    if input_type == "UNKNOWN":
        await status_msg.edit_text("❌ Formato não reconhecido. Por favor, envie uma placa espanhola ou um VIN de 17 caracteres.")
        return

    vin = None
    if input_type.startswith("PLATE"):
        await status_msg.edit_text("🛰️ *Identificando VIN via Placa...*", parse_mode="Markdown")
        # TODO: Implement multiple scraper fallbacks
        res = await get_plate_info_oscaro(sanitized)
        vin = res.get("vin")
        
        if not vin:
            await status_msg.edit_text(
                "⚠️ Não encontrei o chassi (VIN) automaticamente para esta placa.\n"
                "Por favor, envie o número do VIN manualmente."
            )
            return
    else:
        vin = sanitized

    await status_msg.edit_text("📝 *Decodificando VIN e buscado ficha técnica...*", parse_mode="Markdown")
    specs = await vin_decoder(vin)

    if not specs or not specs.get("make"):
        await status_msg.edit_text(f"❌ Não foi possível obter detalhes para o VIN: `{vin}`", parse_mode="Markdown")
        return

    # Visual Enrichment
    make = specs.get("make", "Desconhecido")
    model = specs.get("model", "Desconhecido")
    year = specs.get("year", "N/A")
    fuel = specs.get("fuel", "N/A")
    
    label_name, label_emoji = calculate_environmental_label(year, fuel)
    image_url = await get_vehicle_image(make, model, year)
    
    report = (
        f"✅ *Veículo Identificado!*\n\n"
        f"🏷️ *Marca:* {make}\n"
        f"🚘 *Modelo:* {model}\n"
        f"📅 *Ano:* {year}\n"
        f"⛽ *Combustível:* {fuel}\n"
        f"⚙️ *Motor/Potência:* {specs.get('engine_cc', 'N/A')}cc / {specs.get('hp', 'N/A')}cv\n"
        f"🕹️ *Câmbio:* {specs.get('transmission', 'N/A')}\n"
        f"🆔 *VIN:* `{vin}`\n\n"
        f"🌍 *Etiqueta Ambiental (ES):* {label_emoji} {label_name}\n"
    )

    keyboard = [
        [
            InlineKeyboardButton("🔍 Buscar Peças", url=await search_parts(make, model, year)),
            InlineKeyboardButton("💶 Preço de Mercado", url=await search_market_price(make, model, year))
        ]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await context.bot.send_photo(
        chat_id=update.effective_chat.id,
        photo=image_url,
        caption=report,
        parse_mode="Markdown",
        reply_markup=reply_markup
    )
    await status_msg.delete()

# --- FastAPI Routes ---

@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

# --- Lifecycle Management ---

# Global application object
telegram_app = None

@app.on_event("startup")
async def startup_event():
    global telegram_app
    # Telegram Bot Application
    telegram_app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
    
    telegram_app.add_handler(CommandHandler("start", start))
    telegram_app.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), handle_message))
    
    # Initialize and start the bot
    await telegram_app.initialize()
    await telegram_app.start()
    await telegram_app.updater.start_polling()

@app.on_event("shutdown")
async def shutdown_event():
    global telegram_app
    if telegram_app:
        await telegram_app.updater.stop()
        await telegram_app.stop()
        await telegram_app.shutdown()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8005)
