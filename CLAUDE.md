# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Car marketplace/recommendation backend with AI-powered chat. Built with FastAPI, MongoDB, and OpenRouter LLM integration.

## Development Commands

```bash
# Activate virtual environment
.venv\Scripts\activate  # Windows
source .venv/bin/activate  # Unix

# Run the server
python server/server.py
# or with hot reload
uvicorn server.server:app --reload

# MongoDB must be running locally on mongodb://localhost:27017
```

## Architecture

**Entry Point**: `server/server.py` (single-file FastAPI application)

**Key Components**:
- **Authentication**: JWT-based auth with bcrypt password hashing. Token validation via `get_current_user()` dependency.
- **Car Listings API**: CRUD operations on `auto123.cars` MongoDB collection. Filtering by brand, model, city, colour, price, registration year.
- **AI Chat** (`/chat`): Natural language car recommendations using OpenRouter API (LLaMA 3.2). `extract_filters()` parses user intent via regex, `build_car_context()` provides relevant cars to LLM.

**Data Model**: `auto123/car.py` defines `CarModel` Pydantic schema for car listings.

**Database**: MongoDB with collections `auto123.cars` and `auto123.users`.

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/cards` | GET | Filter cars (brand, model, city, colour, price_max, reg_min) |
| `/card` | POST | Add new car listing |
| `/chat` | POST | AI-powered car recommendations |
| `/auth/register` | POST | User registration |
| `/auth/login` | POST | Login, returns JWT token |
| `/me` | GET | Get current user (protected) |

## Environment Variables

Required in `server/.env`:
```
OPENROUTER_API_KEY=...
JWT_SECRET=...
JWT_ALGORITHM=HS256
JWT_EXPIRES_MINUTES=60
```

## Known Issues

- `users_collection` is referenced but never initialized in `server.py`. Add `users_collection = db["users"]` after line where `cards_collection` is defined.
- CORS configured for `localhost:5173` (Vite frontend dev server).

## Code Style Notes

- Mixed German/English naming conventions exist in codebase
- `card_doc_to_dict()` converts MongoDB ObjectId to string for JSON serialization
