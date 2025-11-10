import uuid
from typing import Optional, Tuple


class FakePaymentProvider:
	"""
	A minimal in-process payment provider stub.
	Deterministic behavior for testing idempotency and failures:
	- If payment_method_id starts with "fail_", charge fails.
	- If refund amount is 13, refund fails (example deterministic failure).
	"""

	@staticmethod
	def charge(amount: int, currency: str, payment_method_id: str) -> Tuple[bool, Optional[str], Optional[str]]:
		if payment_method_id.startswith("fail_"):
			return False, None, "Payment method was declined"
		return True, str(uuid.uuid4()), None

	@staticmethod
	def refund(provider_charge_id: str, amount: int) -> Tuple[bool, Optional[str], Optional[str]]:
		if amount == 13:
			return False, None, "Refund rejected by provider"
		return True, str(uuid.uuid4()), None

