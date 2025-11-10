# Payment Service (FastAPI)

A simple payment microservice with idempotent, atomic charge and refund endpoints.

- Endpoints:
  - `POST /v1/payments/charge` — Charge a trip fare (idempotent via `Idempotency-Key`).
  - `POST /v1/payments/{paymentId}/refund` — Refund a payment (idempotent per payment via `Idempotency-Key`).
- Behavior:
  - If charge succeeds, response includes a receipt and status `SUCCEEDED`.
  - If charge fails, response includes status `FAILED`. You can safely retry with the same `Idempotency-Key`.
  - Refunds update payment status to `REFUNDED` or `PARTIALLY_REFUNDED`.

This service is designed to be called by a Trip service. The Trip service decides how to mark the trip (e.g., COMPLETED on success).

## Prerequisites

- Python 3.10+

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Run

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Open interactive docs at `http://localhost:8000/docs`.

## Usage

### Charge (idempotent)

```bash
curl -X POST \
  http://localhost:8000/v1/payments/charge \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: charge-key-123' \
  -d '{
    "tripId": "trip_123",
    "amount": 1500,
    "currency": "USD",
    "paymentMethodId": "pm_ok_4242"
  }'
```

- Repeating the same request with the same `Idempotency-Key` returns the same payment record.
- To simulate a failure, use a payment method starting with `fail_`, e.g. `fail_card`.

### Refund (idempotent per payment)

```bash
curl -X POST \
  http://localhost:8000/v1/payments/{paymentId}/refund \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: refund-key-123' \
  -d '{
    "amount": 500,
    "reason": "user_requested"
  }'
```

- Omit `amount` to refund the full remaining amount.
- Repeating with the same `Idempotency-Key` for the same `paymentId` returns the same refund record.

## Notes on Atomicity & Idempotency

- Database operations are wrapped in transactions to keep state changes atomic.
- Unique constraints on idempotency keys ensure safe retries without double-charging or double-refunding.
- This demo uses SQLite for local development. For production, use Postgres/MySQL and migrations.

## Health Check

```bash
curl http://localhost:8000/health
```

## Deploy to Minikube (Local Kubernetes)

1. Start Minikube

```bash
minikube start
```

2. Build the image inside Minikube

- Option A (recommended): build directly into Minikube’s Docker daemon:

```bash
minikube image build -t payment-service:0.1.0 .
```

- Option B: use local Docker then load into Minikube:

```bash
docker build -t payment-service:0.1.0 .
minikube image load payment-service:0.1.0
```

3. Deploy Kubernetes manifests

```bash
kubectl apply -f k8s/deployment.yaml
```

4. Verify

```bash
kubectl get pods
kubectl logs -l app=payment-service
kubectl get svc payment-service
```

5. Access the service

- Option A (easiest): open a tunnel to the service

```bash
minikube service payment-service --url
# Example output: http://127.0.0.1:51032
```

Use the printed URL for requests, e.g.:

```bash
curl -X GET "$(minikube service payment-service --url)/health"
```

- Option B (Ingress - optional)
  - Enable the ingress addon:
    ```bash
    minikube addons enable ingress
    ```
  - Apply the ingress:
    ```bash
    kubectl apply -f k8s/ingress.yaml
    ```
  - Add to /etc/hosts:
    ```bash
    echo "$(minikube ip) payment.local" | sudo tee -a /etc/hosts
    ```
  - Then access:
    ```bash
    curl http://payment.local/health
    ```

6. Test endpoints (replace BASE with the URL from step 5)

```bash
BASE=$(minikube service payment-service --url)
curl -X POST "$BASE/v1/payments/charge" \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: charge-key-123' \
  -d '{
    "tripId": "trip_123",
    "amount": 1500,
    "currency": "USD",
    "paymentMethodId": "pm_ok_4242"
  }'
```

Use the returned `payment.id` to refund:

```bash
PAYMENT_ID=... # fill from charge response
curl -X POST "$BASE/v1/payments/$PAYMENT_ID/refund" \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: refund-key-123' \
  -d '{ "amount": 500, "reason": "user_requested" }'
```

Notes:

- Persistent data is stored in a PVC named `payment-service-data` mounted at `/data` in the pod.
- To change DB, set env `DATABASE_URL` in the Deployment (e.g., Postgres). Current default is SQLite at `/data/payments.db`.
