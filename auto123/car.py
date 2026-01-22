from typing import Optional
from pydantic import BaseModel

class CarModel(BaseModel):
    """Wird zur Kommunikation mit MongoDB benutzt"""
    id: Optional[str] = None
    title: str
    subtitle: str
    text: str
    imageUrl: str
    brand: str
    model: str
    price: float
    colour: Optional[str] = None
    first_registration: str
    city: str
    type: Optional[str] = None  # Kleinwagen, Limousine, Kombi, SUV, Van, Transporter, Coupe, Cabrio

