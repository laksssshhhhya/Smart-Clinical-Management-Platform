import os
import random
import tempfile
import datetime
from fastapi import FastAPI, Depends, HTTPException, status, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from contextlib import asynccontextmanager
from motor.motor_asyncio import AsyncIOMotorClient
from bson import ObjectId
from jose import JWTError, jwt
from typing import List, Optional
from fpdf import FPDF
from passlib.context import CryptContext

from models import (
    settings, UserCreate, UserDB, UserResponse, Token, TokenData,
    MedicalRecordCreate, MedicalRecordDB, MedicalRecordResponse, 
    PrescriptionCreate, QuestionRequest
)
from services import (
    upload_file_to_cloudinary, delete_file_from_cloudinary,
    extract_text_from_file, get_patient_history_summary, ask_clinical_question
)

class Database:
    client: AsyncIOMotorClient = None
    db = None

db_config = Database()

async def connect_to_mongo():
    db_config.client = AsyncIOMotorClient(settings.MONGODB_URL)
    db_config.db = db_config.client[settings.DATABASE_NAME]
    print("Connected to MongoDB!")

async def close_mongo_connection():
    if db_config.client:
        db_config.client.close()
        print("Closed MongoDB connection.")

def get_database():
    return db_config.db

async def log_audit(db, actor_id: str, actor_role: str, action: str, target_patient_id: Optional[str] = None):
    audit_dict = {
        "actor_id": actor_id,
        "actor_role": actor_role,
        "action": action,
        "target_patient_id": target_patient_id,
        "timestamp": datetime.datetime.utcnow()
    }
    await db["audit_logs"].insert_one(audit_dict)

@asynccontextmanager
async def lifespan(app: FastAPI):
    await connect_to_mongo()
    yield
    await close_mongo_connection()

app = FastAPI(
    title="Smart Clinical Management Platform API",
    description="FastAPI backend for Smart Clinical Management Platform",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def verify_password(plain_password, hashed_password):
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password):
    return pwd_context.hash(password)

def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.datetime.utcnow() + datetime.timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")

def generate_short_id(prefix: str):
    return f"{prefix}{random.randint(100000, 999999)}"

async def get_current_user(token: str = Depends(oauth2_scheme)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
        email: str = payload.get("sub")
        role: str = payload.get("role")
        user_id: str = payload.get("user_id")
        if email is None or user_id is None:
            raise credentials_exception
        token_data = TokenData(email=email, role=role, user_id=user_id)
    except JWTError:
        raise credentials_exception
    
    db = get_database()
    user = await db["users"].find_one({"_id": ObjectId(token_data.user_id)})
    if user is None:
        raise credentials_exception
        
    user.setdefault("isActive", True)
    user.setdefault("created_at", datetime.datetime.utcnow())
    user["id"] = str(user["_id"])
    return UserResponse(**user)

@app.post("/auth/register", response_model=UserResponse, tags=["Auth"])
async def register(user: UserCreate):
    try:
        db = get_database()
        if user.role not in ["patient", "doctor"]:
            raise HTTPException(status_code=400, detail="Invalid role. Must be patient or doctor.")
            
        existing_user = await db["users"].find_one({"email": user.email.lower()})
        if existing_user:
            raise HTTPException(status_code=400, detail="Email already registered")
            
        user_dict = user.model_dump(exclude={"password"}, exclude_unset=True)
        user_dict["hashed_password"] = get_password_hash(user.password)
        user_dict["email"] = user_dict["email"].lower()
        user_dict["isActive"] = True
        user_dict["created_at"] = datetime.datetime.utcnow()
        
        if user.role == "patient":
            while True:
                pid = generate_short_id("PAT")
                if not await db["users"].find_one({"patientId": pid}):
                    user_dict["patientId"] = pid
                    break
        else:
            while True:
                did = generate_short_id("DOC")
                if not await db["users"].find_one({"doctorId": did}):
                    user_dict["doctorId"] = did
                    break
                    
        new_user = await db["users"].insert_one(user_dict)
        created_user = await db["users"].find_one({"_id": new_user.inserted_id})
        created_user["id"] = str(created_user["_id"])
        return UserResponse(**created_user)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/auth/login", response_model=Token, tags=["Auth"])
async def login(form_data: OAuth2PasswordRequestForm = Depends()):
    db = get_database()
    user = await db["users"].find_one({"email": form_data.username.lower()})
    if not user or not verify_password(form_data.password, user["hashed_password"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
        
    access_token = create_access_token(
        data={"sub": user["email"], "role": user["role"], "user_id": str(user["_id"])}
    )
    return {"access_token": access_token, "token_type": "bearer"}

@app.get("/auth/me", response_model=UserResponse, tags=["Auth"])
async def read_users_me(current_user: UserResponse = Depends(get_current_user)):
    return current_user

@app.delete("/users/me", tags=["Users"])
async def delete_user_me(current_user: UserResponse = Depends(get_current_user)):
    db = get_database()
    
    # If patient, delete all their medical records and cloudinary files
    if current_user.role == "patient":
        cursor = db["medical_records"].find({"patientId": current_user.id})
        records = await cursor.to_list(length=1000)
        for r in records:
            if r.get("cloudinaryPublicId"):
                await delete_file_from_cloudinary(r["cloudinaryPublicId"])
        await db["medical_records"].delete_many({"patientId": current_user.id})
        
    await db["users"].delete_one({"_id": ObjectId(current_user.id)})
    await log_audit(db, current_user.id, current_user.role, "delete_account")
    
    return {"message": "User and all associated data successfully deleted."}

@app.post("/documents/upload", response_model=MedicalRecordResponse, tags=["Documents"])
async def upload_document(
    file: UploadFile = File(...),
    fileType: str = Form("other"),
    doctorName: Optional[str] = Form(None),
    diagnosis: Optional[str] = Form(None),
    notes: Optional[str] = Form(None),
    current_user: UserResponse = Depends(get_current_user)
):
    if current_user.role != "patient":
        raise HTTPException(status_code=403, detail="Only patients can upload their documents directly.")

    temp_dir = tempfile.mkdtemp()
    temp_file_path = os.path.join(temp_dir, file.filename)
    
    with open(temp_file_path, "wb") as buffer:
        buffer.write(await file.read())
        
    upload_result = await upload_file_to_cloudinary(temp_file_path)
    if not upload_result:
        raise HTTPException(status_code=500, detail="Failed to upload file to storage")
        
    extracted_text = await extract_text_from_file(upload_result["url"], file.filename, temp_file_path)
    os.remove(temp_file_path)
    
    db = get_database()
    record_dict = {
        "patientId": current_user.id,
        "fileName": file.filename,
        "fileType": fileType,
        "fileSize": upload_result["bytes"],
        "doctorName": doctorName,
        "diagnosis": diagnosis,
        "notes": notes,
        "fileUrl": upload_result["url"],
        "cloudinaryPublicId": upload_result["public_id"],
        "extractedText": extracted_text,
        "isIndexed": False,
        "uploadDate": datetime.datetime.utcnow()
    }
    
    new_record = await db["medical_records"].insert_one(record_dict)
    created_record = await db["medical_records"].find_one({"_id": new_record.inserted_id})
    created_record["id"] = str(created_record["_id"])
    return MedicalRecordResponse(**created_record)

@app.get("/documents/patient", response_model=List[MedicalRecordResponse], tags=["Documents"])
async def get_patient_documents(current_user: UserResponse = Depends(get_current_user)):
    db = get_database()
    if current_user.role != "patient":
        raise HTTPException(status_code=403, detail="Not authorized.")
        
    cursor = db["medical_records"].find({"patientId": current_user.id}).sort("uploadDate", -1)
    records = await cursor.to_list(length=100)
    for r in records: r["id"] = str(r["_id"])
    return [MedicalRecordResponse(**r) for r in records]

@app.get("/users/patient/{patient_id}", response_model=UserResponse, tags=["Users"])
async def get_patient_details(patient_id: str, current_user: UserResponse = Depends(get_current_user)):
    db = get_database()
    if current_user.role != "doctor":
        raise HTTPException(status_code=403, detail="Not authorized.")
        
    query = {"_id": ObjectId(patient_id)} if len(patient_id) == 24 else {"patientId": patient_id}
    user = await db["users"].find_one(query)
    
    if not user:
        raise HTTPException(status_code=404, detail="Patient not found.")
        
    user["id"] = str(user["_id"])
    
    await log_audit(db, current_user.id, current_user.role, "view_patient_profile", user["id"])
    return UserResponse(**user)

@app.get("/documents/patient/{patient_id}", response_model=List[MedicalRecordResponse], tags=["Documents"])
async def get_specific_patient_documents(patient_id: str, current_user: UserResponse = Depends(get_current_user)):
    db = get_database()
    if current_user.role != "doctor":
        raise HTTPException(status_code=403, detail="Not authorized.")
        
    query = {"_id": ObjectId(patient_id)} if len(patient_id) == 24 else {"patientId": patient_id}
    user = await db["users"].find_one(query)
    if not user:
        raise HTTPException(status_code=404, detail="Patient not found.")
        
    cursor = db["medical_records"].find({"patientId": str(user["_id"])}).sort("uploadDate", -1)
    records = await cursor.to_list(length=100)
    for r in records: r["id"] = str(r["_id"])
    
    await log_audit(db, current_user.id, current_user.role, "view_patient_documents", str(user["_id"]))
    return [MedicalRecordResponse(**r) for r in records]

@app.get("/insights/summary/{patient_id}", tags=["Insights"])
async def get_summary(patient_id: str, current_user: UserResponse = Depends(get_current_user)):
    if current_user.role != "doctor" and current_user.id != patient_id:
        raise HTTPException(status_code=403, detail="Not authorized to view this summary.")
        
    db = get_database()
    summary = await get_patient_history_summary(db, patient_id)
    await log_audit(db, current_user.id, current_user.role, "generate_patient_summary", patient_id)
    return {"patient_id": patient_id, "summary": summary}
    
@app.post("/insights/ask", tags=["Insights"])
async def ask_question(request: QuestionRequest, current_user: UserResponse = Depends(get_current_user)):
    if current_user.role != "doctor":
        raise HTTPException(status_code=403, detail="Only doctors can use Q&A.")
        
    db = get_database()
    answer = await ask_clinical_question(db, request.patient_id, request.question)
    await log_audit(db, current_user.id, current_user.role, f"ask_ai_question: {request.question[:20]}...", request.patient_id)
    return {"answer": answer}

@app.post("/prescriptions/", response_model=MedicalRecordResponse, tags=["Prescriptions"])
async def create_prescription(
    prescription: PrescriptionCreate,
    current_user: UserResponse = Depends(get_current_user)
):
    if current_user.role != "doctor":
        raise HTTPException(status_code=403, detail="Only doctors can create prescriptions.")
        
    db = get_database()
    patient = await db["users"].find_one({"_id": ObjectId(prescription.patient_id)})
    if not patient:
         raise HTTPException(status_code=404, detail="Patient not found.")
         
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("helvetica", "B", 16)
    pdf.cell(0, 10, "Smart Clinical Management Platform Prescription", new_x="LMARGIN", new_y="NEXT", align="C")
    
    pdf.set_font("helvetica", "", 12)
    pdf.cell(0, 10, f"Date: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 10, f"Doctor: Dr. {current_user.name} ({current_user.specialization or 'General'})", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 10, f"Patient Name: {patient.get('name', 'Unknown')}", new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 10, "-"*60, new_x="LMARGIN", new_y="NEXT")
    
    pdf.set_font("helvetica", "B", 12)
    pdf.cell(0, 10, "Diagnosis:", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("helvetica", "", 12)
    pdf.multi_cell(0, 10, prescription.diagnosis)
    
    pdf.set_font("helvetica", "B", 12)
    pdf.cell(0, 10, "Medications:", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("helvetica", "", 12)
    pdf.multi_cell(0, 10, prescription.medications)
    
    pdf.set_font("helvetica", "B", 12)
    pdf.cell(0, 10, "Notes/Advice:", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("helvetica", "", 12)
    pdf.multi_cell(0, 10, prescription.notes)
    
    temp_dir = tempfile.mkdtemp()
    file_name = f"prescription_{patient['patientId']}_{datetime.datetime.now().strftime('%Y%m%d%H%M')}.pdf"
    temp_file_path = os.path.join(temp_dir, file_name)
    
    pdf.output(temp_file_path)
    
    upload_result = await upload_file_to_cloudinary(temp_file_path, resource_type="raw")
    if not upload_result:
        os.remove(temp_file_path)
        raise HTTPException(status_code=500, detail="Failed to upload prescription to storage")
        
    os.remove(temp_file_path)
    
    extracted_text = f"Diagnosis: {prescription.diagnosis}\nMedications: {prescription.medications}\nNotes: {prescription.notes}"
    
    record_dict = {
        "patientId": str(patient["_id"]),
        "fileName": file_name,
        "fileType": "prescription",
        "fileSize": upload_result["bytes"],
        "doctorName": current_user.name,
        "diagnosis": prescription.diagnosis,
        "notes": prescription.notes,
        "fileUrl": upload_result["url"],
        "cloudinaryPublicId": upload_result["public_id"],
        "extractedText": extracted_text,
        "isIndexed": False,
        "uploadDate": datetime.datetime.utcnow()
    }
    
    new_record = await db["medical_records"].insert_one(record_dict)
    created_record = await db["medical_records"].find_one({"_id": new_record.inserted_id})
    created_record["id"] = str(created_record["_id"])
    
    await log_audit(db, current_user.id, current_user.role, "create_prescription", str(patient["_id"]))
    
    return MedicalRecordResponse(**created_record)
