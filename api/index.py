import os
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from datetime import datetime
import logging
import psycopg2
from psycopg2.extras import RealDictCursor
from mangum import Mangum
from dotenv import load_dotenv

# Load .env file
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Read DB URL from env
DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL not set in environment variables")

ERROR_CODES = {
    "DB_INIT_FAILED": "E001",
    "DB_INSERT_FAILED": "E002",
    "DB_QUERY_FAILED": "E003",
    "TICKET_NOT_FOUND": "E004"
}

# Create FastAPI app
app = FastAPI(title="Ticket Timeline API")

# Function to connect to DB
def get_db_connection():
    return psycopg2.connect(DATABASE_URL, cursor_factory=RealDictCursor)

# Initialize DB table
def init_db():
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS ticket_timeline (
                id SERIAL PRIMARY KEY,
                ticket_id TEXT,
                status_flag TEXT,
                created_at TIMESTAMP
            )
        """)
        conn.commit()
        cur.close()
        conn.close()
        logger.debug("Database initialized successfully")
    except Exception as e:
        logger.error(f"Error initializing database: {str(e)}")
        raise HTTPException(status_code=500, detail={
            "error_code": ERROR_CODES["DB_INIT_FAILED"],
            "message": f"Failed to initialize database: {str(e)}"
        })

init_db()

class TimelineEntry(BaseModel):
    ticket_id: str
    status_flag: str
    created_at: str

@app.get("/add-status/")
async def add_status(ticket_id: str, status_flag: str):
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        created_at = datetime.now()
        cur.execute("""
            INSERT INTO ticket_timeline (ticket_id, status_flag, created_at)
            VALUES (%s, %s, %s)
        """, (ticket_id, status_flag, created_at))
        conn.commit()
        cur.close()
        conn.close()
        return {
            "message": "Status added to timeline",
            "ticket_id": ticket_id,
            "status_flag": status_flag,
            "created_at": created_at.isoformat()
        }
    except Exception as e:
        logger.error(f"Error adding status: {str(e)}")
        raise HTTPException(status_code=500, detail={
            "error_code": ERROR_CODES["DB_INSERT_FAILED"],
            "message": f"Failed to add status: {str(e)}"
        })

@app.get("/get-timeline/")
async def get_timeline(ticket_id: str):
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("""
            SELECT status_flag FROM ticket_timeline
            WHERE ticket_id = %s
            ORDER BY created_at ASC
        """, (ticket_id,))
        results = cur.fetchall()
        cur.close()
        conn.close()

        if not results:
            raise HTTPException(status_code=404, detail={
                "error_code": ERROR_CODES["TICKET_NOT_FOUND"],
                "message": "No timeline found for this ticket"
            })

        return {
            "ticket_id": ticket_id,
            "status_flags": [row["status_flag"] for row in results]
        }
    except Exception as e:
        logger.error(f"Error fetching timeline: {str(e)}")
        raise HTTPException(status_code=500, detail={
            "error_code": ERROR_CODES["DB_QUERY_FAILED"],
            "message": f"Failed to fetch timeline: {str(e)}"
        })

# For Vercel
handler = Mangum(app)
