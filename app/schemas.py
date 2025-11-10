from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class ChargeRequest(BaseModel):
	"""Request model for creating a payment charge"""
	tripId: str = Field(..., description="ID of the trip to charge", example="trip_12345")
	amount: int = Field(..., gt=0, description="Amount in minor units (e.g. cents)", example=2500)
	currency: str = Field(..., min_length=3, max_length=10, description="Currency code", example="USD")
	paymentMethodId: str = Field(..., description="Payment method identifier", example="pm_1234567890")

	class Config:
		json_schema_extra = {
			"example": {
				"tripId": "trip_12345",
				"amount": 2500,
				"currency": "USD",
				"paymentMethodId": "pm_1234567890"
			}
		}


class PaymentOut(BaseModel):
	id: str
	tripId: str
	amount: int
	currency: str
	status: str
	providerChargeId: Optional[str] = None
	receiptUrl: Optional[str] = None
	refundedAmount: int
	createdAt: datetime
	updatedAt: datetime

	class Config:
		from_attributes = True


class ChargeResponse(BaseModel):
	payment: PaymentOut


class RefundRequest(BaseModel):
	"""Request model for creating a payment refund"""
	amount: Optional[int] = Field(None, gt=0, description="Amount to refund in minor units. Defaults to full remaining.", example=1000)
	reason: Optional[str] = Field(None, description="Reason for the refund", example="Customer requested cancellation")

	class Config:
		json_schema_extra = {
			"example": {
				"amount": 1000,
				"reason": "Customer requested cancellation"
			}
		}


class RefundOut(BaseModel):
	id: str
	paymentId: str
	amount: int
	reason: Optional[str] = None
	status: str
	providerRefundId: Optional[str] = None
	createdAt: datetime
	updatedAt: datetime

	class Config:
		from_attributes = True


class RefundResponse(BaseModel):
	refund: RefundOut
	payment: PaymentOut


class ErrorResponse(BaseModel):
	message: str

