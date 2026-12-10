"""
payment_provider.py -- PaymentProvider adapter interface with SimulatedPaymentProvider.
Real-world note: Insurers and government schemes pay hospitals via bank transfer (NEFT/RTGS/UTR);
online payment gateways apply only to patient shares.
"""
from abc import ABC, abstractmethod
from datetime import datetime
import uuid


class PaymentProvider(ABC):
    @abstractmethod
    def charge_patient_share(self, bill_id: int, amount: float, method: str = "UPI", reference: str = "") -> dict:
        """Processes a patient-share payment and returns status + transaction reference."""


class SimulatedPaymentProvider(PaymentProvider):
    """Academic/demo-only simulated payment gateway (no real PSP integration)."""

    def charge_patient_share(self, bill_id: int, amount: float, method: str = "UPI", reference: str = "") -> dict:
        ref = (reference or "").strip() or f"SIM-{bill_id}-{uuid.uuid4().hex[:8].upper()}"
        return {
            "provider": "SimulatedPaymentProvider",
            "label": "Simulated payment",
            "simulated": True,
            "bill_id": int(bill_id),
            "amount": round(float(amount or 0), 2),
            "method": method,
            "reference": ref,
            "status": "Paid",
            "processed_at": datetime.now().isoformat(timespec="seconds"),
        }


def get_payment_provider() -> PaymentProvider:
    return SimulatedPaymentProvider()
