from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.routers import auth, companies, tasks, users

app = FastAPI(title="To-dos API")
app.include_router(auth.router)
app.include_router(companies.router)
app.include_router(users.router)
app.include_router(tasks.router)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, error: RequestValidationError) -> JSONResponse:
    details = [{key: issue[key] for key in ("loc", "msg", "type")} for issue in error.errors()]
    return JSONResponse(status_code=422, content={"detail": details})


@app.get("/health", tags=["health"])
def health() -> dict[str, str]:
    return {"status": "ok"}