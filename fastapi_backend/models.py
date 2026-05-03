from pydantic import BaseModel, EmailStr, Field
from pydantic_settings import BaseSettings
from typing import Optional, List
from datetime import datetime
from bson import ObjectId

class Settings(BaseSettings):
    MONGODB_URL: str
    DATABASE_NAME: str = "smart_clinical"
    JWT_SECRET_KEY: str = "super_secret_jwt_key_here_change_in_production"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    GROQ_API_KEY: str
    CLOUDINARY_CLOUD_NAME: str
    CLOUDINARY_API_KEY: str
    CLOUDINARY_API_SECRET: str

    class Config:
        env_file = ".env"

settings = Settings()

class PyObjectId(str):
    @classmethod
    def __get_validators__(cls):
        yield cls.validate

    @classmethod
    def validate(cls, v, handler=None):
        if not ObjectId.is_valid(v):
            raise ValueError("Invalid objectid")
        return ObjectId(v)

    @classmethod
    def __get_pydantic_json_schema__(cls, field_schema):
        field_schema.update(type="string")

class UserBase(BaseModel):
    email: EmailStr
    name: str = Field(..., min_length=2)
    role: str = Field(..., description="Must be 'patient' or 'doctor'")
    phone: Optional[str] = None
    specialization: Optional[str] = None
    licenseNumber: Optional[str] = None
    dateOfBirth: Optional[str] = None

class UserCreate(UserBase):
    password: str = Field(..., min_length=6)

class UserDB(UserBase):
    id: str = Field(default_factory=lambda: str(ObjectId()), alias="_id")
    hashed_password: str
    patientId: Optional[str] = None
    doctorId: Optional[str] = None
    isActive: bool = True
    created_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        populate_by_name = True
        arbitrary_types_allowed = True
        json_encoders = {ObjectId: str}

class UserResponse(UserBase):
    id: str
    patientId: Optional[str] = None
    doctorId: Optional[str] = None
    isActive: bool
    email: EmailStr
    name: str
    role: str
    phone: Optional[str] = None
    specialization: Optional[str] = None
    licenseNumber: Optional[str] = None
    dateOfBirth: Optional[str] = None

    class Config:
        from_attributes = True

class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    email: Optional[str] = None
    role: Optional[str] = None
    user_id: Optional[str] = None

class MedicalRecordBase(BaseModel):
    patientId: str
    fileName: str
    fileType: str = Field(default="other", description="e.g., prescription, lab_report, imaging, other")
    fileSize: Optional[int] = None
    doctorName: Optional[str] = None
    visitDate: Optional[datetime] = None
    diagnosis: Optional[str] = None
    notes: Optional[str] = None

class MedicalRecordCreate(MedicalRecordBase):
    pass

class MedicalRecordDB(MedicalRecordBase):
    id: str = Field(default_factory=lambda: str(ObjectId()), alias="_id")
    fileUrl: str
    cloudinaryPublicId: str
    uploadDate: datetime = Field(default_factory=datetime.utcnow)
    extractedText: Optional[str] = None
    vectorIds: List[str] = []
    isIndexed: bool = False
    indexedAt: Optional[datetime] = None

    class Config:
        populate_by_name = True
        arbitrary_types_allowed = True
        json_encoders = {ObjectId: str}

class MedicalRecordResponse(MedicalRecordBase):
    id: str
    patientId: str
    fileName: str
    fileType: str
    fileSize: Optional[int] = None
    doctorName: Optional[str] = None
    diagnosis: Optional[str] = None
    notes: Optional[str] = None
    fileUrl: str
    uploadDate: datetime
    extractedText: Optional[str] = None
    isIndexed: bool

    class Config:
        from_attributes = True

class PrescriptionCreate(BaseModel):
    patient_id: str
    diagnosis: str
    medications: str
    notes: str

class QuestionRequest(BaseModel):
    patient_id: str
    question: str

class AuditLogDB(BaseModel):
    id: str = Field(default_factory=lambda: str(ObjectId()), alias="_id")
    actor_id: str
    actor_role: str
    action: str
    target_patient_id: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        populate_by_name = True
        arbitrary_types_allowed = True
        json_encoders = {ObjectId: str}
