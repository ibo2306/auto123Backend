from typing import Optional
import uvicorn
from fastapi import FastAPI
from pymongo import MongoClient
from bson import ObjectId
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
from pathlib import Path
env_path = Path(__file__).parent / ".env"
load_dotenv(env_path)
import os
import re
from datetime import datetime, timedelta
from passlib.context import CryptContext
from jose import jwt, JWTError
from fastapi import HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, EmailStr

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
security = HTTPBearer()

JWT_SECRET = os.getenv("JWT_SECRET", "change_me")
JWT_ALG = os.getenv("JWT_ALGORITHM", "HS256")
JWT_EXPIRES_MIN = int(os.getenv("JWT_EXPIRES_MINUTES", "60"))

def hash_password(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(password: str, password_hash: str) -> bool:
    return pwd_context.verify(password, password_hash)

def create_access_token(user_id: str, email: str) -> str:
    exp = datetime.utcnow() + timedelta(minutes=JWT_EXPIRES_MIN)
    payload = {"sub": user_id, "email": email, "exp": exp}
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALG)

def get_current_user(creds: HTTPAuthorizationCredentials = Depends(security)) -> dict:
    token = creds.credentials
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALG])
        user_id = payload.get("sub")
        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid token")
        user = users_collection.find_one({"_id": ObjectId(user_id)})
        if not user:
            raise HTTPException(status_code=401, detail="User not found")
        return {"id": str(user["_id"]), "email": user["email"]}
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid token")


class RegisterBody(BaseModel):
    email: EmailStr
    password: str

class LoginBody(BaseModel):
    email: EmailStr
    password: str


from auto123 import car
from auto123.car import CarModel

MONGO_URL = "mongodb://localhost:27017"
client = MongoClient(MONGO_URL)
db = client["auto123"]
car_collection = db["cars"]
users_collection = db["users"]


def card_doc_to_dict(doc) -> dict:
        return {
            "id": str(doc["_id"]),
            "title": doc["title"],
            "subtitle": doc["subtitle"],
            "text": doc["text"],
            "imageUrl":doc["imageUrl"],
            "brand": doc["brand"],
            "model": doc["model"],
            "price":doc["price"],
            "colour":doc["colour"],
            "first_registration":doc["first_registration"],
            "city":doc["city"],
            "type": doc.get("type")
        }

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

API_KEY = os.getenv("OPENROUTER_API_KEY")
print("API KEY:", os.getenv("OPENROUTER_API_KEY"))

from openai import OpenAI

client_ai = OpenAI(
    api_key=API_KEY,
    base_url="https://openrouter.ai/api/v1",
    default_headers={"HTTP-Referer": "http://localhost:8000"}
)


def ci_equals(value: str):
    # case-insensitive exakt matchen
    return {"$regex": f"^{re.escape(value)}$", "$options": "i"}

@app.get("/cards")
def read_cards(
    brand: Optional[str] = None,
    model: Optional[str] = None,
    city: Optional[str] = None,
    colour: Optional[str] = None,
    price_max: Optional[int] = None,
    reg_min: Optional[int] = None,
    type: Optional[str] = None,
    limit: int = 60
):
    query: dict = {}

    # Textfilter (case-insensitive)
    if brand:
        query["brand"] = ci_equals(brand)
    if model:
        query["model"] = ci_equals(model)
    if city:
        query["city"] = ci_equals(city)
    if colour:
        query["colour"] = ci_equals(colour)
    if type:
        query["type"] = ci_equals(type)


    if price_max is not None:
        query["price"] = {"$lte": int(price_max)}

    if reg_min is not None:
        reg_min_int = int(reg_min)

        query["$expr"] = {
            "$gte": [
                {"$toInt": {"$substrBytes": ["$first_registration", 3, 4]}},
                reg_min_int
            ]
        }

    cars_cursor = car_collection.find(query).limit(limit)

    result = []
    for car in cars_cursor:
        result.append(card_doc_to_dict(car))
    return result


@app.get("/brands")
def get_brands():

    brands = car_collection.distinct("brand")
    return sorted([b for b in brands if b])


@app.get("/models")
def get_models(brand: Optional[str] = None):

    if brand:
        models = car_collection.distinct("model", {"brand": ci_equals(brand)})
    else:
        models = car_collection.distinct("model")
    return sorted([m for m in models if m])


@app.get("/card/{card_id}")
def get_card(card_id: str):

    try:
        car = car_collection.find_one({"_id": ObjectId(card_id)})
        if not car:
            raise HTTPException(status_code=404, detail="Auto nicht gefunden")
        return card_doc_to_dict(car)
    except Exception:
        raise HTTPException(status_code=404, detail="Auto nicht gefunden")


@app.post("/card")
def create_card(car: CarModel):
    doc = {
        "id": car.id,
        "title": car.title,
        "subtitle":car.subtitle,
        "text": car.text,
        "imageUrl": car.imageUrl,
        "brand": car.brand,
        "model": car.model,
        "price": car.price,
        "colour": car.colour,
        "first_registration": car.first_registration,
        "city": car.city,
        "type": car.type
    }
    result = car_collection.insert_one(doc)
    saved = car_collection.find_one({"_id": result.inserted_id})
    return card_doc_to_dict(saved)


def get_car_context(limit: int = 5) -> str:
    cars = car_collection.find().limit(limit)

    if not cars:
        return "Es sind aktuell keine Autos in der Datenbank."

    context_lines = ["Aktuell verfügbare Autos:"]

    for car in cars:
        line = (
            f"- {car['brand']} {car['model']}, "
            f"{car['first_registration']}, "
            f"Farbe: {car['colour']}, "
            f"Preis: {car['price']} €, "
            f"Ort: {car['city']}"
        )
        context_lines.append(line)

    return "\n".join(context_lines)

def get_distinct_values(field: str) -> list[str]:
    return [
        str(v).lower()
        for v in car_collection.distinct(field)
        if v
    ]

def get_filtered_cars(user_message: str, limit: int = 5):
    filters = extract_filters(user_message)
    cars = car_collection.find(filters).limit(limit)
    return list(cars)

def build_car_context(cars: list) -> str:
    if not cars:
        return "Es wurden keine passenden Autos gefunden."

    lines = ["Passende Autos aus der Datenbank:"]

    for car in cars:
        lines.append(
            f"- {car['brand']} {car['model']}, "
            f"{car['first_registration']}, "
            f"Farbe: {car['colour']}, "
            f"Preis: {car['price']} €, "
            f"Stadt: {car['city']}"
        )

    return "\n".join(lines)

def extract_filters(text: str) -> dict:
    filters = {}
    text_lower = text.lower()

    price_match = re.search(r"(\d{4,6})\s*€?", text_lower)
    if price_match:
        filters["price"] = {"$lte": int(price_match.group(1))}

    brands = get_distinct_values("brand")
    for brand in brands:
        if brand in text_lower:
            filters["brand"] = {"$regex": f"^{brand}$", "$options": "i"}
            break

    models = get_distinct_values("model")
    for model in models:
        if model.lower() in text_lower:
            filters["model"] = {"$regex": f"^{model}$", "$options": "i"}
            break

    cities = get_distinct_values("city")
    for city in cities:
        if city.lower() in text_lower:
            filters["city"] = {"$regex": f"^{city}$", "$options": "i"}
            break

    colours = get_distinct_values("colour")
    for colour in colours:
        if colour.lower() in text_lower:
            filters["colour"] = {"$regex": f"^{colour}$", "$options": "i"}
            break

    year_match = re.search(r"(19\d{2}|20\d{2})", text_lower)
    if year_match:
        filters["first_registration"] = {"$gte": year_match.group(1)}

    return filters


@app.post("/chat")
def chat(message: dict):
    user_msg = message.get("message", "")

    if not user_msg:
        return {"error": "message field is required"}

    cars = get_filtered_cars(user_msg)

    car_context = build_car_context(cars)

    system_prompt = f"""
Du bist ein Auto-Berater.
Nutze ausschließlich die folgenden Autos.
Wenn keine Autos vorhanden sind, sage das ehrlich.

{car_context}
"""

    response = client_ai.chat.completions.create(
        model="meta-llama/llama-3.2-3b-instruct:free",
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_msg}
        ]
    )

    reply = response.choices[0].message.content
    return {"reply": reply}


@app.post("/auth/register")
def register(body: RegisterBody):
    email = body.email.lower().strip()

    if users_collection.find_one({"email": email}):
        raise HTTPException(status_code=409, detail="Email already registered")

    if len(body.password) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters")

    doc = {
        "email": email,
        "password_hash": hash_password(body.password),
        "created_at": datetime.utcnow()
    }

    result = users_collection.insert_one(doc)

    token = create_access_token(str(result.inserted_id), email)
    return {
        "token": token,
        "user": {"id": str(result.inserted_id), "email": email}
    }

@app.post("/auth/login")
def login(body: LoginBody):
    email = body.email.lower().strip()

    user = users_collection.find_one({"email": email})
    if not user or not verify_password(body.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    token = create_access_token(str(user["_id"]), user["email"])
    return {
        "token": token,
        "user": {"id": str(user["_id"]), "email": user["email"]}
    }


@app.get("/me")
def me(current_user: dict = Depends(get_current_user)):
    return current_user


@app.get("/favorites")
def get_favorites(current_user: dict = Depends(get_current_user)):
    user = users_collection.find_one({"_id": ObjectId(current_user["id"])})
    favorite_ids = user.get("favorites", [])


    cars = []
    for car_id in favorite_ids:
        try:
            car = car_collection.find_one({"_id": ObjectId(car_id)})
            if car:
                cars.append(card_doc_to_dict(car))
        except:
            pass
    return cars


@app.post("/favorites/{car_id}")
def add_favorite(car_id: str, current_user: dict = Depends(get_current_user)):

    car = car_collection.find_one({"_id": ObjectId(car_id)})
    if not car:
        raise HTTPException(status_code=404, detail="Auto nicht gefunden")


    users_collection.update_one(
        {"_id": ObjectId(current_user["id"])},
        {"$addToSet": {"favorites": car_id}}
    )
    return {"message": "Zu Favoriten hinzugefügt"}


@app.delete("/favorites/{car_id}")
def remove_favorite(car_id: str, current_user: dict = Depends(get_current_user)):

    users_collection.update_one(
        {"_id": ObjectId(current_user["id"])},
        {"$pull": {"favorites": car_id}}
    )
    return {"message": "Aus Favoriten entfernt"}


@app.get("/favorites/check/{car_id}")
def check_favorite(car_id: str, current_user: dict = Depends(get_current_user)):

    user = users_collection.find_one({"_id": ObjectId(current_user["id"])})
    favorites = user.get("favorites", [])
    return {"isFavorite": car_id in favorites}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)