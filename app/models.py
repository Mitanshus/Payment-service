import uuid
from datetime import datetime
from enum import Enum
from sqlalchemy import Column, String, Integer, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import relationship
from .db import Base


class PaymentStatus(str, Enum):  # type: ignore[misc]
	PENDING = "PENDING"
	SUCCEEDED = "SUCCEEDED"
	FAILED = "FAILED"
	REFUNDED = "REFUNDED"
	PARTIALLY_REFUNDED = "PARTIALLY_REFUNDED"


class RefundStatus(str, Enum):  # type: ignore[misc]
	PENDING = "PENDING"
	SUCCEEDED = "SUCCEEDED"
	FAILED = "FAILED"


def _uuid() -> str:
	return str(uuid.uuid4())


class Payment(Base):
	__tablename__ = "payments"

	id = Column(String, primary_key=True, default=_uuid)
	trip_id = Column(String, index=True, nullable=False)
	amount = Column(Integer, nullable=False)  # in minor units (e.g. cents)
	currency = Column(String(10), nullable=False)
	payment_method_id = Column(String, nullable=False)
	provider_charge_id = Column(String, nullable=True)
	status = Column(String, nullable=False, default=PaymentStatus.PENDING)
	idempotency_key = Column(String, nullable=False, unique=True, index=True)
	receipt_url = Column(String, nullable=True)
	refunded_amount = Column(Integer, nullable=False, default=0)
	created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
	updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

	refunds = relationship("Refund", back_populates="payment", cascade="all, delete-orphan")


class Refund(Base):
	__tablename__ = "refunds"

	id = Column(String, primary_key=True, default=_uuid)
	payment_id = Column(String, ForeignKey("payments.id", ondelete="CASCADE"), nullable=False, index=True)
	amount = Column(Integer, nullable=False)
	reason = Column(String, nullable=True)
	provider_refund_id = Column(String, nullable=True)
	status = Column(String, nullable=False, default=RefundStatus.PENDING)
	idempotency_key = Column(String, nullable=False)
	created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
	updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

	payment = relationship("Payment", back_populates="refunds")

	__table_args__ = (
		UniqueConstraint("payment_id", "idempotency_key", name="uq_refund_payment_id_idempotency"),
	)

