from fastapi import FastAPI, HTTPException, Response, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional
import uuid
from sqlalchemy import create_engine, Column, Integer, String, Float, ForeignKey
from sqlalchemy.orm import declarative_base, sessionmaker, Session

# ==========================================
# НАСТРОЙКА ПОДКЛЮЧЕНИЯ К POSTGRESQL (DOCKER)
# ==========================================
# Пароль и юзер обычно "postgres", если ты не менял их в docker-compose.yml
SQLALCHEMY_DATABASE_URL = "postgresql+psycopg://electrical_user:electrical_password@localhost:5433/electrical_appliances_db"

engine = create_engine(SQLALCHEMY_DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

# ==========================================
# МОДЕЛИ БАЗЫ ДАННЫХ (ТАБЛИЦЫ)
# ==========================================
class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True)
    password = Column(String)

class Appliance(Base):
    __tablename__ = "appliances"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String)
    power = Column(Integer)
    frequency = Column(Integer)
    price = Column(Float)
    image = Column(String, default="")
    video = Column(String, default="")

class Like(Base):
    __tablename__ = "likes"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"))
    appliance_id = Column(Integer, ForeignKey("appliances.id"))

# Создаем таблицы при старте
Base.metadata.create_all(bind=engine)

app = FastAPI()

# Настройка CORS (чтобы фронтенд с телефона мог достучаться)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# ==========================================
# НАЧАЛЬНЫЕ ДАННЫЕ (SEED)
# ==========================================
@app.on_event("startup")
def seed_data():
    db = SessionLocal()
    try:
        # Создаем админа
        if not db.query(User).filter(User.username == "admin").first():
            db.add(User(username="admin", password="admin"))

        # Создаем Холодильник
        if not db.query(Appliance).filter(Appliance.name == "Холодильник Samsung").first():
            db.add(Appliance(
                name="Холодильник Samsung",
                power=350,
                frequency=50,
                price=120000,
                image="/WEB-2026-eappliances-frontend/assets/refrigerator.jpg",
                video="/WEB-2026-eappliances-frontend/assets/refrigerator.mp4"
            ))
        db.commit()
    finally:
        db.close()

# ==========================================
# СХЕМЫ ЗАПРОСОВ
# ==========================================
class LoginData(BaseModel):
    username: str
    password: str

class ApplianceCreate(BaseModel):
    name: str
    power: int
    frequency: int
    price: float
    image: Optional[str] = ""
    video: Optional[str] = ""

# ==========================================
# ЭНДПОИНТЫ (API)
# ==========================================
@app.post("/api/login")
def login(data: LoginData, response: Response, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == data.username, User.password == data.password).first()
    if user:
        session_id = str(uuid.uuid4())
        response.set_cookie(key="session", value=session_id, httponly=True, max_age=3600, samesite="lax")
        return {"status": "success", "username": user.username}
    raise HTTPException(status_code=401, detail="Bad credentials")

@app.get("/api/appliances")
def get_appliances(minPower: int = 0, db: Session = Depends(get_db)):
    appliances = db.query(Appliance).filter(Appliance.power >= minPower).all()
    result = []
    for item in appliances:
        # Считаем лайки из таблицы Likes
        likes_count = db.query(Like).filter(Like.appliance_id == item.id).count()
        result.append({
            "id": item.id, "name": item.name, "power": item.power,
            "frequency": item.frequency, "price": item.price,
            "image": item.image, "video": item.video, "likes": likes_count
        })
    return result

@app.post("/api/appliances")
def add_appliance(item: ApplianceCreate, db: Session = Depends(get_db)):
    new_item = Appliance(
        name=item.name, power=item.power, frequency=item.frequency,
        price=item.price, image=item.image, video=item.video
    )
    db.add(new_item)
    db.commit()
    db.refresh(new_item)
    return new_item

@app.delete("/api/appliances/{item_id}")
def delete_appliance(item_id: int, db: Session = Depends(get_db)):
    item = db.query(Appliance).filter(Appliance.id == item_id).first()
    if item:
        db.query(Like).filter(Like.appliance_id == item_id).delete()
        db.delete(item)
        db.commit()
    return {"ok": True}

@app.post("/api/appliances/{item_id}/like")
def like_appliance(item_id: int, db: Session = Depends(get_db)):
    user_id = 1 # Фиксированный ID админа для тестов

    appliance = db.query(Appliance).filter(Appliance.id == item_id).first()
    if not appliance:
        raise HTTPException(status_code=404, detail="Not found")

    # Ищем, ставил ли этот юзер лайк
    existing_like = db.query(Like).filter(Like.user_id == user_id, Like.appliance_id == item_id).first()

    if existing_like:
        db.delete(existing_like) # Если лайк есть, убираем (0)
    else:
        db.add(Like(user_id=user_id, appliance_id=item_id)) # Если нет, ставим (1)

    db.commit()

    # Возвращаем новое количество лайков
    likes_count = db.query(Like).filter(Like.appliance_id == item_id).count()
    return {"id": item_id, "likes": likes_count}
