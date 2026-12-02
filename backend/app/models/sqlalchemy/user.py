from sqlalchemy import Column, String, Boolean, DateTime
from sqlalchemy.orm import declarative_base, relationship
from sqlalchemy.dialects.postgresql import UUID
import uuid
from datetime import datetime
from sqlalchemy.sql import func

from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from .cart import Cart
    from .conversation import Conversation

from app.db import Base

class User(Base):
    __tablename__ = 'users'
    __table_args__ = {'extend_existing': True}

    uuid = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    first_name = Column(String, nullable=True)
    last_name = Column(String, nullable=True)
    email = Column(String, unique=True, nullable=False)
    google_sub = Column(String, unique=True, nullable=True, index=True)
    hashed_password = Column(String, nullable=False)
    # NOTE: 'salt' is a legacy database column with a NOT NULL constraint.
    # Modern password hashing uses Argon2 (passlib), which automatically generates,
    # embeds, and validates its own cryptographic salt within the 'hashed_password' string.
    # This column is retained strictly for database schema backwards compatibility,
    # MUST NOT be used as a secondary salt, and MUST NOT be altered or removed.
    salt = Column(String, nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    verification_token = Column(String, nullable=True)
    email_verified = Column(Boolean, default=False, nullable=False)
    cart = relationship("Cart", back_populates="user", uselist=False, cascade="all, delete-orphan")
    orders = relationship("Order", back_populates="user", cascade="all, delete-orphan")
    shipping_addresses = relationship("ShippingAddress", back_populates="user", cascade="all, delete-orphan")
    reviews = relationship('Review', back_populates='author')
    conversations = relationship("Conversation", back_populates="user", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        """Provides a readable representation of a user object."""
        return f"<User {self.email}>"
