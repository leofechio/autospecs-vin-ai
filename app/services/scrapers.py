import asyncio
import httpx
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright
import random
import re

# List of common User-Agents for rotation
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/119.0",
]

async def get_plate_info_oscaro(plate: str):
    """
    Tries to get VIN and vehicle info from Oscaro.es using the plate.
    """
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(user_agent=random.choice(USER_AGENTS))
        page = await context.new_page()
        
        try:
            # Oscaro direct search URL
            await page.goto(f"https://www.oscaro.es/es/search/registration?registration={plate}", wait_until="networkidle")
            
            # Close cookies if present
            try:
                await page.click("#didomi-notice-agree-button", timeout=2000)
            except:
                pass
            
            # Wait for content
            await page.wait_for_timeout(2000)
            content = await page.content()
            
            # In Oscaro, VIN is often in the 'p-vehicule-info' or in JSON objects in the script tags
            # We use regex to find a 17-char VIN
            vin_match = re.search(r'\b[A-HJ-NPR-Z0-9]{17}\b', content)
            vin = vin_match.group(0) if vin_match else None
            
            # Extract basic info
            info = "Veículo Desconhecido"
            try:
                # Oscaro title usually contains the vehicle name
                info = await page.title()
                info = info.replace("Recambios para su ", "").replace("| Oscaro.es", "").strip()
            except:
                pass
                
            await browser.close()
            return {"vin": vin, "info": info}
        except Exception as e:
            await browser.close()
            return {"error": str(e)}

async def vin_decoder(vin: str):
    """
    Decodes VIN using NHTSA API as a fallback, but NHTSA is mainly for US.
    For EU, we should try a more global one if possible.
    """
    # Try NHTSA first
    url = f"https://vpic.nhtsa.dot.gov/api/vehicles/DecodeVinValues/{vin}?format=json"
    
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(url, timeout=10)
            if response.status_code == 200:
                data = response.json().get("Results", [{}])[0]
                # If NHTSA doesn't have it, it returns 'ErrorText'
                if data.get("Make"):
                    return {
                        "make": data.get("Make"),
                        "model": data.get("Model"),
                        "year": data.get("ModelYear"),
                        "fuel": data.get("FuelTypePrimary"),
                        "engine_cc": data.get("DisplacementCC"),
                        "hp": data.get("HorsePower"),
                        "transmission": data.get("TransmissionStyle")
                    }
        except:
            pass

    # Fallback/Manual decoding if possible
    # WMI (first 3 chars) could tell us the brand at least
    return {"make": "Desconhecido", "model": "Desconhecido", "vin": vin}

def calculate_environmental_label(year, fuel):
    """
    Calculates Spanish Environmental Label based on year and fuel.
    """
    if not year or year == "N/A":
        return "Desconhecido", "❓"
    
    try:
        year_int = int(year)
    except:
        return "Desconhecido", "❓"

    fuel = str(fuel).upper() if fuel else ""

    # DGT Logic
    if any(x in fuel for x in ["ELECTRIC", "BEV", "FCEV"]):
        return "ZERO", "🔵"
    
    if any(x in fuel for x in ["HYBRID", "PHEV", "CNG", "LPG"]):
        return "ECO", "🟢🔵"

    if "DIESEL" in fuel:
        if year_int >= 2015:
            return "C", "🟢"
        elif year_int >= 2006:
            return "B", "🟡"
        else:
            return "Sin Etiqueta", "🔴"
    else: # Petrol/Gasolina
        if year_int >= 2006:
            return "C", "🟢"
        elif year_int >= 2000:
            return "B", "🟡"
        else:
            return "Sin Etiqueta", "🔴"

async def get_vehicle_image(make, model, year):
    """
    Gets the first relevant image from DuckDuckGo search.
    """
    if make == "Desconhecido":
        return "https://via.placeholder.com/600x400.png?text=Veiculo+Nao+Encontrado"
        
    query = f"{make} {model} {year} front view"
    url = f"https://duckduckgo.com/?q={query.replace(' ', '+')}&iax=images&ia=images"
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        try:
            await page.goto(url, wait_until="networkidle")
            # DuckDuckGo images are in img tags with class 'tile--img__img'
            await page.wait_for_selector(".tile--img__img", timeout=5000)
            img_src = await page.get_attribute(".tile--img__img", "src")
            # If it's a relative URL, fix it
            if img_src and img_src.startswith("//"):
                img_src = "https:" + img_src
            await browser.close()
            return img_src or "https://via.placeholder.com/600x400.png?text=AutoSpecs"
        except:
            await browser.close()
            return "https://via.placeholder.com/600x400.png?text=AutoSpecs"

async def search_market_price(make, model, year):
    query = f"{make} {model} {year}"
    return f"https://www.wallapop.com/search?keywords={query.replace(' ', '%20')}"

async def search_parts(make, model, year):
    query = f"{make} {model} {year}"
    return f"https://www.autodoc.es/search?keyword={query.replace(' ', '+')}"
