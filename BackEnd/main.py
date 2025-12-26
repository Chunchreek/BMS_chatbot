from src.batterypack import answer_query
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()

# Allow CORS for all origins (you can restrict this in production)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Or specify your frontend URL(s)
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files from output folder
app.mount("/output", StaticFiles(directory="output"), name="output")

class QueryRequest(BaseModel):
    query: str

@app.post("/query")
def read_item(request: QueryRequest):
    
    ans,urls = answer_query(request.query)
    # print(ans)
    print("urls:",urls)
    return {"ans": ans,"urls": urls}
