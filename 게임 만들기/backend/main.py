from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional
import asyncio, hashlib, io, json, random, re, shutil, uuid, webbrowser, zipfile

from fastapi import FastAPI, UploadFile, File, Form, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from PIL import Image

from .config import MEDIA_DIR, STATIC_DIR, TOKEN_FILE
from .db import init_db, rows, row, session, now, setting, set_setting
from .presets import all_presets
from .prompting import plan_prompt
from .providers import ReplicateProvider, ProviderError
from .security import protect, unprotect

def uid(): return uuid.uuid4().hex
def safe_name(value): return re.sub(r"[^a-z0-9-]", "-", value.lower()).strip("-")[:36] or "character"

def token():
    try: return unprotect(TOKEN_FILE.read_bytes()) if TOKEN_FILE.exists() else ""
    except Exception: return ""

def provider(): return ReplicateProvider(token(), setting("trainer_model", "replicate/fast-flux-trainer"))

def character_view(item):
    item = dict(item)
    item["cover_url"] = f"/media/{item['cover_path'].replace(chr(92), '/')}" if item.get("cover_path") else None
    item["image_count"] = row("SELECT count(*) c FROM character_images WHERE character_id=?", (item["id"],))["c"]
    return item

def generation_view(item):
    item = dict(item)
    item["result_url"] = f"/media/{item['result_path'].replace(chr(92), '/')}" if item.get("result_path") else None
    item["favorite"] = bool(item["favorite"])
    return item

@asynccontextmanager
async def lifespan(app):
    init_db()
    yield

app = FastAPI(title="Character Studio", lifespan=lifespan)
MEDIA_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/media", StaticFiles(directory=MEDIA_DIR), name="media")

class CharacterPatch(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    design_rules: Optional[str] = None
    model_version: Optional[str] = None

class GenerationCreate(BaseModel):
    character_id: str
    expression: str = "smile"
    action: str = "walk"
    user_prompt: str = ""
    design_changes: str = ""
    seed: Optional[int] = None
    aspect_ratio: str = "1:1"

class SettingsUpdate(BaseModel):
    replicate_token: Optional[str] = None
    replicate_owner: Optional[str] = None
    trainer_model: Optional[str] = None

@app.get("/api/health")
def health(): return {"ok": True}

@app.get("/api/presets")
def presets(): return all_presets()

@app.get("/api/settings")
def get_settings():
    return {"token_configured": bool(token()), "replicate_owner": setting("replicate_owner"), "trainer_model": setting("trainer_model", "replicate/fast-flux-trainer")}

@app.put("/api/settings")
def put_settings(data: SettingsUpdate):
    if data.replicate_token is not None:
        if data.replicate_token: TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True); TOKEN_FILE.write_bytes(protect(data.replicate_token.strip()))
        elif TOKEN_FILE.exists(): TOKEN_FILE.unlink()
    if data.replicate_owner is not None: set_setting("replicate_owner", data.replicate_owner.strip())
    if data.trainer_model is not None: set_setting("trainer_model", data.trainer_model.strip())
    return get_settings()

@app.get("/api/characters")
def list_characters(): return [character_view(x) for x in rows("SELECT * FROM characters ORDER BY updated_at DESC")]

@app.post("/api/characters")
async def create_character(name: str = Form(...), description: str = Form(""), design_rules: str = Form(""), images: list[UploadFile] = File(...)):
    if not 10 <= len(images) <= 20: raise HTTPException(422, "캐릭터 이미지는 10~20장이 필요합니다.")
    cid, created = uid(), now()
    folder = MEDIA_DIR / "characters" / cid / "training"
    folder.mkdir(parents=True)
    accepted, hashes = [], set()
    try:
        for index, uploaded in enumerate(images):
            raw = await uploaded.read()
            digest = hashlib.sha256(raw).hexdigest()
            if digest in hashes: raise HTTPException(422, f"중복 이미지가 있습니다: {uploaded.filename}")
            hashes.add(digest)
            try:
                with Image.open(io.BytesIO(raw)) as image:
                    image.verify(); width, height = image.size; fmt = image.format
            except Exception: raise HTTPException(422, f"손상되었거나 지원하지 않는 이미지입니다: {uploaded.filename}")
            if fmt not in {"PNG", "JPEG", "WEBP"}: raise HTTPException(422, f"PNG/JPEG/WebP만 지원합니다: {uploaded.filename}")
            if min(width, height) < 512: raise HTTPException(422, f"짧은 변이 512px 이상이어야 합니다: {uploaded.filename}")
            ext = {"PNG":"png", "JPEG":"jpg", "WEBP":"webp"}[fmt]
            path = folder / f"{index+1:02d}.{ext}"; path.write_bytes(raw)
            accepted.append((uid(), str(path.relative_to(MEDIA_DIR)), digest, width, height))
        trigger = f"CHR_{uuid.uuid4().hex[:10].upper()}"
        with session() as db:
            db.execute("INSERT INTO characters(id,name,description,design_rules,trigger_word,cover_path,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?)", (cid,name.strip(),description.strip(),design_rules.strip(),trigger,accepted[0][1],created,created))
            db.executemany("INSERT INTO character_images(id,character_id,path,sha256,width,height,created_at) VALUES(?,?,?,?,?,?,?)", [(i,cid,p,h,w,hh,created) for i,p,h,w,hh in accepted])
        return character_view(row("SELECT * FROM characters WHERE id=?", (cid,)))
    except Exception:
        shutil.rmtree(MEDIA_DIR / "characters" / cid, ignore_errors=True)
        raise

@app.get("/api/characters/{cid}")
def get_character(cid: str):
    found = row("SELECT * FROM characters WHERE id=?", (cid,))
    if not found: raise HTTPException(404, "캐릭터를 찾을 수 없습니다.")
    result = character_view(found)
    result["training_jobs"] = rows("SELECT * FROM training_jobs WHERE character_id=? ORDER BY created_at DESC", (cid,))
    return result

@app.patch("/api/characters/{cid}")
def patch_character(cid: str, data: CharacterPatch):
    found = row("SELECT * FROM characters WHERE id=?", (cid,))
    if not found: raise HTTPException(404, "캐릭터를 찾을 수 없습니다.")
    updates = data.model_dump(exclude_none=True)
    if updates:
        updates["updated_at"] = now(); clause = ",".join(f"{k}=?" for k in updates)
        with session() as db: db.execute(f"UPDATE characters SET {clause} WHERE id=?", (*updates.values(), cid))
    return character_view(row("SELECT * FROM characters WHERE id=?", (cid,)))

@app.delete("/api/characters/{cid}")
def delete_character(cid: str):
    if not row("SELECT id FROM characters WHERE id=?", (cid,)): raise HTTPException(404, "캐릭터를 찾을 수 없습니다.")
    with session() as db: db.execute("DELETE FROM characters WHERE id=?", (cid,))
    shutil.rmtree(MEDIA_DIR / "characters" / cid, ignore_errors=True)
    return {"ok": True}

def run_training(local_id, cid, archive, owner, model_name, trigger):
    try:
        api = provider(); provider_id = api.start_training(archive, owner, model_name, trigger)
        with session() as db: db.execute("UPDATE training_jobs SET provider_id=?,status='starting',updated_at=? WHERE id=?", (provider_id,now(),local_id))
        while True:
            result = api.get_training(provider_id); status = result["status"]
            with session() as db: db.execute("UPDATE training_jobs SET status=?,logs=?,error=?,model_version=?,updated_at=? WHERE id=?", (status,result.get("logs","")[-12000:],result.get("error"),result.get("model_version"),now(),local_id))
            if status in {"succeeded","failed","canceled"}:
                char_status = "trained" if status == "succeeded" else "failed"
                with session() as db: db.execute("UPDATE characters SET training_status=?,model_owner=?,model_name=?,model_version=COALESCE(?,model_version),updated_at=? WHERE id=?", (char_status,owner,model_name,result.get("model_version"),now(),cid))
                break
            import time; time.sleep(4)
    except Exception as exc:
        message = str(exc)
        with session() as db:
            db.execute("UPDATE training_jobs SET status='failed',error=?,updated_at=? WHERE id=?", (message,now(),local_id))
            db.execute("UPDATE characters SET training_status='failed',updated_at=? WHERE id=?", (now(),cid))

@app.post("/api/characters/{cid}/training")
def start_training(cid: str, background: BackgroundTasks):
    char = row("SELECT * FROM characters WHERE id=?", (cid,)); owner = setting("replicate_owner")
    if not char: raise HTTPException(404, "캐릭터를 찾을 수 없습니다.")
    if not token(): raise HTTPException(400, "설정에서 Replicate API 토큰을 저장하세요.")
    if not owner: raise HTTPException(400, "설정에서 Replicate 사용자 이름을 저장하세요.")
    folder = MEDIA_DIR / "characters" / cid / "training"; archive = folder.parent / f"training-{uid()[:8]}.zip"
    with zipfile.ZipFile(archive,"w",zipfile.ZIP_DEFLATED) as z:
        for path in folder.iterdir(): z.write(path,path.name)
    jid, stamp, model_name = uid(), now(), f"character-{safe_name(char['name'])}-{cid[:6]}"
    with session() as db:
        db.execute("INSERT INTO training_jobs(id,character_id,status,created_at,updated_at) VALUES(?,?, 'queued',?,?)", (jid,cid,stamp,stamp))
        db.execute("UPDATE characters SET training_status='queued',active_training_id=?,updated_at=? WHERE id=?", (jid,stamp,cid))
    background.add_task(run_training,jid,cid,archive,owner,model_name,char["trigger_word"])
    return row("SELECT * FROM training_jobs WHERE id=?", (jid,))

@app.get("/api/training/{jid}")
def get_training(jid: str):
    found = row("SELECT * FROM training_jobs WHERE id=?", (jid,))
    if not found: raise HTTPException(404, "학습 작업을 찾을 수 없습니다.")
    return found

def run_generation(gid, model):
    try:
        item = row("SELECT * FROM generations WHERE id=?", (gid,)); api = provider()
        pid = api.start_generation(model,item["final_prompt"],item["seed"],item["aspect_ratio"])
        with session() as db: db.execute("UPDATE generations SET provider_id=?,status='starting',updated_at=? WHERE id=?", (pid,now(),gid))
        import time
        while True:
            result = api.get(pid); status = result["status"]
            with session() as db: db.execute("UPDATE generations SET status=?,error=?,updated_at=? WHERE id=?", (status,result.get("error"),now(),gid))
            if status == "succeeded" and result.get("url"):
                path = MEDIA_DIR / "characters" / item["character_id"] / "results" / f"{gid}.png"; path.parent.mkdir(parents=True,exist_ok=True)
                api.download(result["url"],path)
                with session() as db: db.execute("UPDATE generations SET result_path=?,updated_at=? WHERE id=?", (str(path.relative_to(MEDIA_DIR)),now(),gid))
                break
            if status in {"failed","canceled"}: break
            time.sleep(3)
    except Exception as exc:
        with session() as db: db.execute("UPDATE generations SET status='failed',error=?,updated_at=? WHERE id=?", (str(exc),now(),gid))

@app.get("/api/generations")
def list_generations(character_id: Optional[str]=None):
    query="SELECT * FROM generations"; args=()
    if character_id: query += " WHERE character_id=?"; args=(character_id,)
    return [generation_view(x) for x in rows(query+" ORDER BY created_at DESC",args)]

@app.post("/api/generations")
def create_generation(data: GenerationCreate, background: BackgroundTasks):
    char = row("SELECT * FROM characters WHERE id=?", (data.character_id,))
    if not char: raise HTTPException(404,"캐릭터를 찾을 수 없습니다.")
    if char["training_status"] != "trained" or not char["model_version"]: raise HTTPException(409,"캐릭터 학습이 완료되어야 생성할 수 있습니다.")
    planned=plan_prompt(char,data.expression,data.action,data.user_prompt,data.design_changes)
    gid,stamp,seed=uid(),now(),data.seed if data.seed is not None else random.randint(1,2147483647)
    with session() as db: db.execute("""INSERT INTO generations(id,character_id,expression,action,prop,user_prompt,design_changes,final_prompt,seed,aspect_ratio,status,model_version,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?, 'queued',?,?,?)""",(gid,data.character_id,data.expression,data.action,planned["prop"],data.user_prompt,data.design_changes,planned["prompt"],seed,data.aspect_ratio,char["model_version"],stamp,stamp))
    background.add_task(run_generation,gid,char["model_version"])
    return generation_view(row("SELECT * FROM generations WHERE id=?",(gid,)))

@app.get("/api/generations/{gid}")
def get_generation(gid: str):
    found=row("SELECT * FROM generations WHERE id=?",(gid,))
    if not found: raise HTTPException(404,"생성 작업을 찾을 수 없습니다.")
    return generation_view(found)

@app.post("/api/generations/{gid}/variant")
def variant(gid: str, background: BackgroundTasks, keep_seed: bool=False):
    old=row("SELECT * FROM generations WHERE id=?",(gid,))
    if not old: raise HTTPException(404,"생성 작업을 찾을 수 없습니다.")
    data=GenerationCreate(character_id=old["character_id"],expression=old["expression"],action=old["action"],user_prompt=old["user_prompt"],design_changes=old["design_changes"],seed=old["seed"] if keep_seed else None,aspect_ratio=old["aspect_ratio"])
    return create_generation(data,background)

@app.patch("/api/generations/{gid}/favorite")
def favorite(gid: str):
    if not row("SELECT id FROM generations WHERE id=?",(gid,)): raise HTTPException(404,"결과를 찾을 수 없습니다.")
    with session() as db: db.execute("UPDATE generations SET favorite=1-favorite,updated_at=? WHERE id=?",(now(),gid))
    return generation_view(row("SELECT * FROM generations WHERE id=?",(gid,)))

@app.get("/api/generations/{gid}/download")
def download(gid: str):
    item=row("SELECT * FROM generations WHERE id=?",(gid,))
    if not item or not item["result_path"]: raise HTTPException(404,"다운로드할 결과가 없습니다.")
    return FileResponse(MEDIA_DIR/item["result_path"],filename=f"character-{gid[:8]}.png")

if STATIC_DIR.exists():
    app.mount("/assets", StaticFiles(directory=STATIC_DIR/"assets"), name="assets")
    @app.get("/{path:path}")
    def spa(path: str): return FileResponse(STATIC_DIR/"index.html")
