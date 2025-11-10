from fastapi import APIRouter, Depends, Header, HTTPException, Path, status
from sqlalchemy.orm import Session

from ..db import get_db
from ..schemas import (
	ChargeRequest,
	ChargeResponse,
	RefundRequest,
	RefundResponse,
	PaymentOut,
	RefundOut,
)
from ..services.payments import get_or_create_charge, create_or_get_refund


router = APIRouter(prefix="/v1/payments", tags=["payments"])


@router.post(
	"/charge",
	response_model=ChargeResponse,
	status_code=201,
	summary="Process a payment charge",
	description="Creates a new payment charge for a trip. Uses idempotency key to prevent duplicate charges.",
	responses={
		201: {"description": "Payment charge created successfully"},
		400: {"description": "Invalid request or missing Idempotency-Key header"},
		422: {"description": "Validation error in request body"},
	},
)
def charge(
	payload: ChargeRequest,
	Idempotency_Key: str = Header(
		alias="Idempotency-Key",
		description="Unique key to prevent duplicate charges. Use the same key for retries.",
		example="charge_12345_retry_1"
	),
	db: Session = Depends(get_db),
):
	if not Idempotency_Key:
		raise HTTPException(status_code=400, detail="Idempotency-Key header is required")

	payment, created = get_or_create_charge(
		db,
		trip_id=payload.tripId,
		amount=payload.amount,
		currency=payload.currency,
		payment_method_id=payload.paymentMethodId,
		idempotency_key=Idempotency_Key,
	)

	response = ChargeResponse(
		payment=PaymentOut(
			id=payment.id,
			tripId=payment.trip_id,
			amount=payment.amount,
			currency=payment.currency,
			status=payment.status,
			providerChargeId=payment.provider_charge_id,
			receiptUrl=payment.receipt_url,
			refundedAmount=payment.refunded_amount,
			createdAt=payment.created_at,
			updatedAt=payment.updated_at,
		)
	)

	# On success and newly created, return 201; otherwise 200
	if payment.status == "SUCCEEDED" and created:
		return response
	return response


@router.post(
	"/{payment_id}/refund",
	response_model=RefundResponse,
	status_code=201,
	summary="Process a payment refund",
	description="Creates a refund for an existing payment. Supports partial and full refunds.",
	responses={
		201: {"description": "Refund processed successfully"},
		400: {"description": "Invalid request, missing header, or payment not found"},
		422: {"description": "Validation error in request body"},
	},
)
def refund(
	payload: RefundRequest,
	payment_id: str = Path(
		description="The ID of the payment to refund",
		example="550e8400-e29b-41d4-a716-446655440000"
	),
	Idempotency_Key: str = Header(
		alias="Idempotency-Key",
		description="Unique key to prevent duplicate refunds. Use the same key for retries.",
		example="refund_12345_retry_1"
	),
	db: Session = Depends(get_db),
):
	if not Idempotency_Key:
		raise HTTPException(status_code=400, detail="Idempotency-Key header is required")

	try:
		refund, payment, created = create_or_get_refund(
			db,
			payment_id=payment_id,
			idempotency_key=Idempotency_Key,
			amount=payload.amount,
			reason=payload.reason,
		)
	except ValueError as e:
		raise HTTPException(status_code=400, detail=str(e))

	return RefundResponse(
		refund=RefundOut(
			id=refund.id,
			paymentId=refund.payment_id,
			amount=refund.amount,
			reason=refund.reason,
			status=refund.status,
			providerRefundId=refund.provider_refund_id,
			createdAt=refund.created_at,
			updatedAt=refund.updated_at,
		),
		payment=PaymentOut(
			id=payment.id,
			tripId=payment.trip_id,
			amount=payment.amount,
			currency=payment.currency,
			status=payment.status,
			providerChargeId=payment.provider_charge_id,
			receiptUrl=payment.receipt_url,
			refundedAmount=payment.refunded_amount,
			createdAt=payment.created_at,
			updatedAt=payment.updated_at,
		),
	)

