from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers.product_router import product_router
from app.routers.cart_router import cart_router
from app.routers.order_router import order_router
from app.routers.support_router import support_router
from app.routers.auth_router import auth_router
from app.routers.assistant_router import assistant_router
from app.routers.product_assistant_router import product_assistant_router
from app.routers.payment_router import payment_router

from app.db import create_tables
from app.models.sqlalchemy import *

from fastapi_pagination import Page, add_pagination, paginate

description = """
Ecommerce  API 🔥

You will be able to:
* **Fetch Products from the Database**
* **Add Items to cart** (_not implemented_)
* **Manage Orders** (_not implemented_)


"""
app = FastAPI(title="ShopMate AI E-Commerce API", description=description,
              summary="The Backend to ShopMate AI E-Commerce Platform",
              contact={
                  "name": "Saurav Anand",
                  "url": "https://github.com/isauravanand",
                  "email": "sauravanand1608@gmail.com",
              },
              root_path="/api")


# User_Service.create_user(
#     {"username": "user", "hashed_password": "password", "is_active": False})

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allows all origins, adjust in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(product_router)
app.include_router(auth_router)
app.include_router(auth_router, prefix="/api")
app.include_router(cart_router)
app.include_router(cart_router, prefix="/api")
app.include_router(order_router)
app.include_router(order_router, prefix="/api")
app.include_router(assistant_router)
app.include_router(assistant_router, prefix="/api")
app.include_router(product_assistant_router)
app.include_router(product_assistant_router, prefix="/api")
app.include_router(support_router)
app.include_router(payment_router)
app.include_router(payment_router, prefix="/api")
add_pagination(app)

create_tables()

@app.get("/")
async def root():
    return {"message": "Hello, world!"}
