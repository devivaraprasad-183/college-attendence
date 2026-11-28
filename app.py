
from pathlib import Path
import logging
from math import ceil, floor

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from scraper import AttendanceError, LoginError, scrape_attendance


BASE_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = BASE_DIR / "frontend"
logger = logging.getLogger(__name__)
ATTENDANCE_TARGET = 0.75

app = FastAPI()


class LoginData(BaseModel):
    username: str = Field(min_length=1, max_length=128)
    password: str = Field(min_length=1, max_length=256)


def calculate_attendance_analytics(attended: int, total: int) -> dict[str, int | float | str | None]:
    if total < 0 or attended < 0 or attended > total:
        raise ValueError("Attendance counts must satisfy 0 <= attended <= total.")

    if total == 0:
        return {
            "percentage": None,
            "safe_skip_periods": None,
            "recovery_periods": None,
            "projected_percentage": None,
            "status": "no_data"
        }

    percentage = round(attended / total * 100, 2)
    if attended >= ATTENDANCE_TARGET * total:
        safe_skip_periods = max(
            0,
            floor((attended - ATTENDANCE_TARGET * total) / ATTENDANCE_TARGET)
        )
        return {
            "percentage": percentage,
            "safe_skip_periods": safe_skip_periods,
            "recovery_periods": None,
            "projected_percentage": None,
            "status": "safe"
        }

    recovery_periods = ceil(
        (ATTENDANCE_TARGET * total - attended) / (1 - ATTENDANCE_TARGET)
    )
    projected_percentage = round(
        (attended + recovery_periods) / (total + recovery_periods) * 100,
        2
    )
    return {
        "percentage": percentage,
        "safe_skip_periods": 0,
        "recovery_periods": recovery_periods,
        "projected_percentage": projected_percentage,
        "status": "shortage"
    }


@app.get("/")
def home():
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/style.css")
def styles():
    return FileResponse(FRONTEND_DIR / "style.css")


@app.get("/script.js")
def scripts():
    return FileResponse(FRONTEND_DIR / "script.js")


@app.post("/api/attendance")
async def get_attendance(login: LoginData):
    if not login.username.strip():
        raise HTTPException(status_code=422, detail="Enter your college username.")
    try:
        data = await run_in_threadpool(
            scrape_attendance,
            login.username.strip(),
            login.password
        )

        total_held = sum(item["held"] for item in data)
        total_attended = sum(item["attended"] for item in data)
        overall_analytics = calculate_attendance_analytics(
            total_attended,
            total_held
        )
        subject_data = []
        for item in data:
            subject_analytics = calculate_attendance_analytics(
                item["attended"],
                item["held"]
            )
            subject_data.append({
                **item,
                "percentage": subject_analytics["percentage"] or 0,
                "analytics": subject_analytics
            })

        return {
            "success": True,
            "overall": overall_analytics["percentage"] or 0,
            "total_subjects": len(data),
            "total_held": total_held,
            "total_attended": total_attended,
            "analytics": overall_analytics,
            "subjects": subject_data
        }

    except LoginError as error:
        raise HTTPException(
            status_code=401,
            detail=str(error)
        ) from error
    except AttendanceError as error:
        raise HTTPException(
            status_code=502,
            detail=str(error)
        ) from error
    except Exception as error:
        logger.exception("Unexpected attendance request failure")
        raise HTTPException(
            status_code=500,
            detail="An unexpected error occurred while fetching attendance. Try again later."
        ) from error
