# ShopMate AI

[![FastAPI](https://img.shields.io/badge/FastAPI-0.100+-009688.svg?style=flat&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB.svg?style=flat&logo=python&logoColor=white)](https://python.org)
[![React](https://img.shields.io/badge/React-18.2+-61DAFB.svg?style=flat&logo=react&logoColor=black)](https://reactjs.org)
[![TypeScript](https://img.shields.io/badge/TypeScript-4.9+-3178C6.svg?style=flat&logo=typescript&logoColor=white)](https://www.typescriptlang.org)
[![Pydantic AI](https://img.shields.io/badge/Pydantic_AI-Groq-E0234E.svg?style=flat)](https://ai.pydantic.dev/)
[![Qdrant](https://img.shields.io/badge/Vector_DB-Qdrant-DC2626.svg?style=flat&logo=qdrant&logoColor=white)](https://qdrant.tech/)
[![PostgreSQL](https://img.shields.io/badge/Database-PostgreSQL_JSONB-4169E1.svg?style=flat&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-3.4+-38B2AC.svg?style=flat&logo=tailwind-css&logoColor=white)](https://tailwindcss.com/)
[![License](https://img.shields.io/badge/License-MIT-green.svg?style=flat)](LICENSE)

An enterprise-grade, modern AI-powered E-Commerce platform featuring an intelligent conversational shopping concierge, hybrid RAG over structured catalog records and knowledge vectors, native side-by-side product comparison, PostgreSQL JSONB structured specifications, and full Indian Rupee (₹) localization.

---

## 🌟 Key Features

### 🤖 Intelligent AI Shopping Assistant (ShopMate Concierge)
- **Conversational Shopping**: Natural language product discovery powered by **Pydantic AI** and ultra-low latency **Groq** LLMs (`llama-3.3-70b-versatile` / `openai/gpt-oss-120b`).
- **Product-Specific Assistant**: "Ask AI about this product" action on every product detail page automatically attaches product context, price, and technical specifications into the conversation.
- **Dynamic Product Card Rendering**: Converts AI recommendation markdown tables in real time into interactive e-commerce product cards with thumbnail, sale price, key specs, and instant "Add to Cart" or "View Details" actions.
- **Strict Anti-Hallucination Guardrails**: AI recommendations are bound strictly to active catalog records, verified sale prices, and live inventory.

### ⚖️ Side-by-Side Product Comparison
- **Multi-Product Comparison**: Compare 2 to 4 products simultaneously with category-aligned attribute matrices.
- **Persistent Bottom Dock**: Interactive comparison tray to add, review, and trigger comparisons across the catalog.
- **AI Trade-Off Analysis**: Highlights critical specification differences (processor, RAM, storage, battery, display, materials) with use-case recommendations.

### 📋 Structured Product Specifications
- **Native PostgreSQL JSONB Storage**: Flexible, schema-validated JSONB specifications field supporting domain-specific attributes for Laptops, Smartphones, Audio, Apparel, Footwear, Home & Kitchen, and more.
- **Pydantic Validation**: Typed schemas ensuring specification consistency across API requests, responses, and database queries.
- **100% Backfilled Coverage**: Fully populated specifications across all active catalog products.

### 🧠 Hybrid RAG (Retrieval-Augmented Generation)
- **Relational + Vector Retrieval**: Combines exact SQL queries (filtering by price, category, rating, and stock in PostgreSQL) with semantic vector search via **Qdrant** and **FastEmbed** (`sentence-transformers/all-MiniLM-L6-v2`).
- **Store Policies & FAQ Retrieval**: Instant, accurate answers to store shipping rules, return/exchange policies, and warranty questions.

### 🇮🇳 Localized Experience & E-Commerce Core
- **Full Currency Localization**: Seamless Indian Rupee (`₹`) pricing across catalog browsing, product details, cart, checkout, comparison tables, and AI messages.
- **Authentication**: Secure JWT access/refresh tokens with bcrypt password hashing and Google OAuth integration.
- **Server-Authoritative Cart**: Cart totals, item quantities, and stock limits computed and validated strictly on the backend.
- **Responsive Design**: Polished user experience across 1440px desktop monitors down to 390px mobile viewports.

---

## 🏗️ Architecture Overview

```mermaid
flowchart TD
    subgraph Client["Frontend (React 18 + TypeScript)"]
        UI[Tailwind CSS & MUI Components]
        CartState[Cart Context & Server Sync]
        ChatWidget[ShopMate Concierge Drawer]
        ComparisonDock[Product Comparison Dock]
    end

    subgraph Server["Backend API (FastAPI)"]
        API[FastAPI Routers & Auth Middleware]
        ProdService[Product & Specification Service]
        CartService[Server-Authoritative Cart Service]
        AssistantService[Product Assistant & Chat Service]
        AIAgent[Pydantic AI Agent & Groq Client]
        RAGRetriever[Hybrid RAG Engine]
    end

    subgraph Data["Data & Search Layer"]
        PG[(PostgreSQL DB<br/>Catalog + Users + JSONB Specs)]
        Qdrant[(Qdrant Vector DB<br/>FastEmbed Policies & Embeddings)]
    end

    UI <-->|REST API + JWT| API
    ChatWidget <-->|Conversations & Streaming| AssistantService
    ComparisonDock <-->|Specification Matrix| ProdService
    CartState <-->|Cart Operations| CartService

    AssistantService --> AIAgent
    AIAgent --> RAGRetriever
    RAGRetriever -->|Semantic Policy Search| Qdrant
    RAGRetriever -->|Catalog & Spec Verification| PG
    ProdService --> PG
    CartService --> PG
```

---

## 🛠️ Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 18, TypeScript, Tailwind CSS, Material UI (MUI), React Router v6 |
| **Backend** | FastAPI, Python 3.11+, SQLAlchemy 2.0, Alembic, Pydantic v2 |
| **AI & LLM** | Pydantic AI, Groq API (`llama-3.3-70b-versatile`), FastEmbed |
| **Vector DB** | Qdrant (Hybrid Retrieval for Store Policies & Catalog Knowledge) |
| **Primary Database** | PostgreSQL 15+ (Relational tables + JSONB structured specifications) |
| **Authentication** | JWT (JSON Web Tokens), Passlib (Bcrypt), Google OAuth 2.0 |
| **DevOps & Containers** | Docker, Docker Compose, Nginx, GitHub Actions CI/CD |

---

## 📂 Project Structure

```text
ShopMate-AI/
├── backend/
│   ├── alembic/              # Database migration versions
│   ├── app/
│   │   ├── ai/               # Pydantic AI agent, prompts, tool definitions & RAG retriever
│   │   ├── core/             # Configuration, security & environment settings
│   │   ├── db/               # SQLAlchemy engine, session management & base model
│   │   ├── models/           # Database models (User, Product, Order, Cart, Conversation)
│   │   ├── routers/          # API endpoints (Auth, Products, Cart, AI Assistant)
│   │   ├── schemas/          # Pydantic request and response schemas
│   │   └── services/         # Business logic (ProductService, CartService, AssistantService)
│   ├── tests/                # Automated pytest test suites (240+ test cases)
│   ├── requirements.txt      # Python dependencies
│   └── .env.example          # Backend environment variables template
├── frontend/
│   ├── src/
│   │   ├── components/       # Reusable components (Navbar, Footer, ProductCard, Drawer)
│   │   │   ├── assistant/    # ChatMessage, ChatDrawer, MarkdownCardTransformer
│   │   │   └── comparison/   # ProductComparisonModal, ComparisonBottomDock
│   │   ├── context/          # React contexts (AuthContext, CartContext, ComparisonContext)
│   │   ├── pages/            # Page views (Home, Products, ProductDetail, Cart, Orders, Admin)
│   │   ├── types/            # TypeScript interfaces & specifications types
│   │   └── utils/            # Helper utilities, currency formatters & API client
│   ├── package.json          # Frontend npm scripts and dependencies
│   └── .env.example          # Frontend environment variables template
├── docs/                     # Architectural documentation & technical specifications
├── docker-compose.yml        # Multi-container orchestration
└── README.md
```

---

## 🚀 Quick Start & Local Setup

### Prerequisites
- **Python 3.11+**
- **Node.js 18+** and **npm**
- **PostgreSQL 15+**
- **Groq API Key** (from [console.groq.com](https://console.groq.com))

---

### 1. Backend Setup

```bash
# Navigate to backend directory
cd backend

# Create and activate virtual environment
python -m venv venv
# On Windows:
.\venv\Scripts\activate
# On Linux/macOS:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Configure environment variables
cp .env.example .env
```

Edit `backend/.env` with your settings:
```ini
POSTGRES_USER=postgres
POSTGRES_PASSWORD=your_postgres_password
POSTGRES_DB=shopmate_db
POSTGRES_HOST=localhost
POSTGRES_PORT=5432

JWT_SECRET_KEY=generate_a_secure_random_key_min_32_characters
GROQ_API_KEY=your_groq_api_key_here
AI_MODEL_NAME=openai/gpt-oss-120b
RAG_ENABLED=true
```

Run database migrations and start the backend:
```bash
# Apply Alembic migrations
alembic upgrade head

# Start FastAPI development server
uvicorn app.app:app --reload --port 8000
```
API Documentation will be live at: `http://localhost:8000/docs`

---

### 2. Frontend Setup

```bash
# Navigate to frontend directory
cd frontend

# Install dependencies
npm install

# Configure environment variables
cp .env.example .env
```

Ensure `frontend/.env` contains:
```ini
REACT_APP_BACKEND_URL=http://localhost:8000
```

Start the React development server:
```bash
npm start
```
The application will open at: `http://localhost:3000`

---

## 🧪 Testing

### Backend Unit & Integration Tests
Run the comprehensive backend test suite (240+ tests):
```bash
cd backend
pytest
```

### Frontend Tests
Run the React testing suite:
```bash
cd frontend
npm test -- --watchAll=false
```

### Production Build
Test the production bundle build:
```bash
cd frontend
npm run build
```

---

## 🐳 Docker Deployment

To spin up the entire application stack using Docker Compose:

```bash
docker compose up --build -d
```

Services started:
- `backend`: FastAPI server on port `8000`
- `frontend`: React app with Nginx on port `3000`
- `db`: PostgreSQL database on port `5432`

---

## 👤 Author & Maintainer

**Saurav Anand**
- GitHub: [@isauravanand](https://github.com/isauravanand)
- Email: [sauravanand1608@gmail.com](mailto:sauravanand1608@gmail.com)

---

## 📄 License

This project is licensed under the [MIT License](LICENSE).
