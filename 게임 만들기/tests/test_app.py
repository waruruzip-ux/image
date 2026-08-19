import io
from pathlib import Path
from PIL import Image
from fastapi.testclient import TestClient

def make_image(color, size=(512,512)):
    out=io.BytesIO(); Image.new("RGB",size,color).save(out,"PNG"); return out.getvalue()

def test_presets_and_health(client):
    assert client.get("/api/health").json()=={"ok":True}
    data=client.get("/api/presets").json()
    assert any(x["id"]=="smile" for x in data["expressions"])
    assert next(x for x in data["actions"] if x["id"]=="read")["prop"]=="book"

def test_character_validation_and_persistence(client):
    too_few=[("images",(f"{i}.png",make_image((i,0,0)),"image/png")) for i in range(9)]
    assert client.post("/api/characters",data={"name":"테스트"},files=too_few).status_code==422
    valid=[("images",(f"{i}.png",make_image((i*10,10,20)),"image/png")) for i in range(10)]
    made=client.post("/api/characters",data={"name":"루미","design_rules":"파란 머리 유지"},files=valid)
    assert made.status_code==200, made.text
    char=made.json(); assert char["image_count"]==10 and char["training_status"]=="untrained"
    assert client.get(f"/api/characters/{char['id']}").json()["name"]=="루미"
    assert client.patch(f"/api/characters/{char['id']}",json={"description":"주인공"}).json()["description"]=="주인공"

def test_duplicate_image_rejected(client):
    raw=make_image((1,2,3)); files=[("images",(f"{i}.png",raw,"image/png")) for i in range(10)]
    result=client.post("/api/characters",data={"name":"중복"},files=files)
    assert result.status_code==422 and "중복" in result.text

import pytest
@pytest.fixture
def client(tmp_path,monkeypatch):
    import backend.config as config
    import backend.db as db
    import backend.main as main
    monkeypatch.setattr(config,"DATA_DIR",tmp_path)
    monkeypatch.setattr(config,"DB_PATH",tmp_path/"studio.db")
    monkeypatch.setattr(config,"MEDIA_DIR",tmp_path/"media")
    monkeypatch.setattr(db,"DB_PATH",tmp_path/"studio.db")
    monkeypatch.setattr(db,"DATA_DIR",tmp_path)
    monkeypatch.setattr(db,"MEDIA_DIR",tmp_path/"media")
    monkeypatch.setattr(main,"MEDIA_DIR",tmp_path/"media")
    (tmp_path/"media").mkdir()
    db.init_db()
    with TestClient(main.app) as value: yield value

