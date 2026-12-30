"""Test only synthetic data in a temporary directory."""
from pathlib import Path
from tempfile import TemporaryDirectory
from statistics import median
from time import perf_counter
import sys
import asyncio
import httpx
import psutil
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from nexus.app import create_app
from nexus.config import Settings

async def run():
    with TemporaryDirectory() as temp:
        app=create_app(Settings(data=Path(temp)))
        with app.state.db.connect() as c:
            c.executemany("INSERT INTO tasks(title,created) VALUES(?,?)",[(f"Review DNS lab {i}", "2026-12-29") for i in range(1000)])
            c.executemany("INSERT INTO conversations(title,created) VALUES(?,?)",[(f"Study chat {i}", "2026-12-29") for i in range(100)])
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://127.0.0.1:8765",headers={"X-Nexus-Token":app.state.token}) as client:
            for paths in [("tasks","conversations"),("home-summary",)]:
                times=[]
                for i in range(21):
                    start=perf_counter()
                    responses=await asyncio.gather(*(client.get("/api/"+p) for p in paths))
                    elapsed=perf_counter()-start
                    for r in responses:r.raise_for_status()
                    if i:times.append(elapsed*1000)
                print(paths,sum(len(r.content) for r in responses),"bytes",round(median(times),2),"ms median")
            print("Python process RSS at end",round(psutil.Process().memory_info().rss/2**20,1),"MiB")
if __name__=="__main__":
    asyncio.run(run())
