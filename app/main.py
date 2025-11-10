from fastapi import FastAPI
from .db import Base, engine
from .api.routes import router as payments_router


def create_app() -> FastAPI:
	app = FastAPI(
		title="Payment Service",
		version="1.0.0",
		description="A robust payment processing service with charge and refund capabilities",
		docs_url="/docs",  # Swagger UI endpoint (default)
		redoc_url="/redoc",  # ReDoc endpoint (default)
	)

	# Create tables on startup (SQLite/dev); in prod use migrations
	Base.metadata.create_all(bind=engine)

	@app.get(
		"/health",
		summary="Health Check",
		description="Returns the health status of the payment service",
		responses={
			200: {"description": "Service is healthy", "content": {"application/json": {"example": {"status": "ok"}}}}
		},
		tags=["health"]
	)
	def health():
		"""Check if the payment service is running and healthy"""
		return {"status": "ok"}

	app.include_router(payments_router)
	return app


app = create_app()

