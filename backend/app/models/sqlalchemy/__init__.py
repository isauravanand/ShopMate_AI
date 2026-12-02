# Import all models to ensure they are known to the Base metadata
from .user import User
from .review import Review
from .product import Product, ProductSize
from .order import Order, OrderItem, ShippingAddress
from .payment import PaymentAttempt, PaymentWebhookEvent
from .category import Category
from .cart import Cart, Cart_Item
from .conversation import Conversation, Message

models_arr = [
    User, Review, Order, OrderItem, ShippingAddress,
    PaymentAttempt, PaymentWebhookEvent,
    Product, ProductSize, Category, Cart, Cart_Item,
    Conversation, Message
]
