from typing import Optional, Tuple
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from ..models import Payment, Refund, PaymentStatus, RefundStatus
from .provider import FakePaymentProvider


def get_or_create_charge(
	db: Session,
	*,
	trip_id: str,
	amount: int,
	currency: str,
	payment_method_id: str,
	idempotency_key: str,
) -> Tuple[Payment, bool]:
	"""Create a charge atomically with idempotency.
	Returns (payment, newly_created: bool).
	If the idempotency key already exists, returns the existing payment and newly_created=False.
	"""
	currency = currency.upper()

	# Try to find existing by idempotency key first (fast-path)
	existing = db.query(Payment).filter(Payment.idempotency_key == idempotency_key).one_or_none()
	if existing:
		return existing, False

	# Create payment in PENDING state
	payment = Payment(
		trip_id=trip_id,
		amount=amount,
		currency=currency,
		payment_method_id=payment_method_id,
		status=PaymentStatus.PENDING,
		idempotency_key=idempotency_key,
	)

	try:
		db.add(payment)
		# Call provider
		success, provider_charge_id, error = FakePaymentProvider.charge(amount, currency, payment_method_id)
		if success:
			payment.provider_charge_id = provider_charge_id
			payment.status = PaymentStatus.SUCCEEDED
			payment.receipt_url = f"https://receipts.example/receipt/{payment.id}"
		else:
			payment.status = PaymentStatus.FAILED
		db.commit()
		db.refresh(payment)
		return payment, True
	except IntegrityError:
		# Another concurrent request inserted the same idempotency key
		db.rollback()
		existing = db.query(Payment).filter(Payment.idempotency_key == idempotency_key).one()
		return existing, False


def create_or_get_refund(
	db: Session,
	*,
	payment_id: str,
	idempotency_key: str,
	amount: Optional[int] = None,
	reason: Optional[str] = None,
) -> Tuple[Refund, Payment, bool]:
	"""Create a refund atomically with idempotency.
	Returns (refund, updated_payment, newly_created: bool).
	"""
	payment = db.query(Payment).filter(Payment.id == payment_id).one_or_none()
	if not payment:
		raise ValueError("Payment not found")

	if payment.status not in (PaymentStatus.SUCCEEDED, PaymentStatus.PARTIALLY_REFUNDED):
		raise ValueError("Payment not refundable in its current status")

	# Determine refund amount
	remaining = payment.amount - payment.refunded_amount
	if remaining <= 0:
		raise ValueError("Nothing left to refund")
	refund_amount = amount if amount is not None else remaining
	if refund_amount <= 0 or refund_amount > remaining:
		raise ValueError("Invalid refund amount")

	# Check existing idempotent refund
	existing = (
		db.query(Refund)
		.filter(Refund.payment_id == payment_id, Refund.idempotency_key == idempotency_key)
		.one_or_none()
	)
	if existing:
		return existing, payment, False

	refund = Refund(
		payment_id=payment_id,
		amount=refund_amount,
		reason=reason,
		status=RefundStatus.PENDING,
		idempotency_key=idempotency_key,
	)

	try:
		db.add(refund)
		# Call provider
		success, provider_refund_id, error = FakePaymentProvider.refund(
			provider_charge_id=payment.provider_charge_id or "",
			amount=refund_amount,
		)
		if success:
			refund.status = RefundStatus.SUCCEEDED
			refund.provider_refund_id = provider_refund_id
			payment.refunded_amount = payment.refunded_amount + refund_amount
			if payment.refunded_amount >= payment.amount:
				payment.status = PaymentStatus.REFUNDED
			else:
				payment.status = PaymentStatus.PARTIALLY_REFUNDED
		else:
			refund.status = RefundStatus.FAILED
		db.commit()
		db.refresh(refund)
		db.refresh(payment)
		return refund, payment, True
	except IntegrityError:
		db.rollback()
		existing = (
			db.query(Refund)
			.filter(Refund.payment_id == payment_id, Refund.idempotency_key == idempotency_key)
			.one()
		)
		return existing, payment, False

