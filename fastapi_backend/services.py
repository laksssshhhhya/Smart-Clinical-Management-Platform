import fitz
import requests
import tempfile
import os
import base64
import re
from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage
from langchain_core.prompts import PromptTemplate
from langchain_core.documents import Document
import cloudinary
import cloudinary.uploader
import cloudinary.api
from models import settings

cloudinary.config(
    cloud_name=settings.CLOUDINARY_CLOUD_NAME,
    api_key=settings.CLOUDINARY_API_KEY,
    api_secret=settings.CLOUDINARY_API_SECRET
)

async def upload_file_to_cloudinary(file_path: str, resource_type: str = "auto"):
    try:
        res_type = "raw" if file_path.lower().endswith('.pdf') else resource_type
        response = cloudinary.uploader.upload(
            file_path, 
            resource_type=res_type,
            folder="smart_clinical_records",
            use_filename=True
        )
        return {
            "url": response.get("secure_url"),
            "public_id": response.get("public_id"),
            "bytes": response.get("bytes"),
            "format": response.get("format")
        }
    except Exception as e:
        print(f"Cloudinary Upload Error: {e}")
        return None

async def delete_file_from_cloudinary(public_id: str):
    try:
        cloudinary.uploader.destroy(public_id)
        return True
    except Exception as e:
        print(f"Cloudinary Delete Error: {e}")
        return False

async def extract_text_from_file(file_url: str, file_name: str, file_path_override: str = None) -> str:
    ext = file_name.split('.')[-1].lower()
    
    if ext == 'pdf':
        try:
            if not file_path_override:
                response = requests.get(file_url)
                temp_pdf = tempfile.mktemp(suffix=".pdf")
                with open(temp_pdf, "wb") as f:
                    f.write(response.content)
                doc = fitz.open(temp_pdf)
                text = "".join([page.get_text() for page in doc])
                doc.close()
                os.remove(temp_pdf)
                return text.strip()
            else:
                doc = fitz.open(file_path_override)
                text = "".join([page.get_text() for page in doc])
                doc.close()
                return text.strip()
        except Exception as e:
            print(f"PDF Extraction error: {e}")
            return ""

    if ext in ['png', 'jpg', 'jpeg', 'webp']:
        try:
            if not settings.GROQ_API_KEY:
                return ""
            chat = ChatGroq(
                temperature=0,
                model_name="llama-3.2-90b-vision-preview",
                api_key=settings.GROQ_API_KEY
            )
            message = HumanMessage(
                content=[
                    {"type": "text", "text": "Extract all the text from this medical document/prescription. Output ONLY the extracted text, no additional conversational filler."},
                    {"type": "image_url", "image_url": {"url": file_url}},
                ]
            )
            response = chat.invoke([message])
            return response.content.strip()
        except Exception as e:
            print(f"Vision OCR error: {e}")
            return ""
            
    return ""

def _get_llm():
    return ChatGroq(
        temperature=0,
        model_name="llama-3.1-8b-instant",
        api_key=settings.GROQ_API_KEY
    )

def redact_pii(text: str) -> str:
    if not text:
        return text
    # Redact Emails
    text = re.sub(r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}', '[REDACTED_EMAIL]', text)
    # Redact Phone Numbers (Basic US/International formats)
    text = re.sub(r'\(?\b[0-9]{3}\)?[-. ]?[0-9]{3}[-. ]?[0-9]{4}\b', '[REDACTED_PHONE]', text)
    # Redact DOB / Dates formatted like MM/DD/YYYY or YYYY-MM-DD
    text = re.sub(r'\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b|\b\d{4}[/-]\d{1,2}[/-]\d{1,2}\b', '[REDACTED_DATE]', text)
    return text

def _format_docs(docs):
    return "\n\n".join(redact_pii(doc.page_content) for doc in docs)

async def get_patient_history_summary(db, patient_id: str) -> str:
    cursor = db["medical_records"].find({"patientId": patient_id}).sort("uploadDate", 1)
    records = await cursor.to_list(length=100)
    
    if not records:
        return "No medical records found for this patient."
        
    docs = []
    for r in records:
        content = f"Record Type: {r.get('fileType', 'Unknown')}\nDate: {r.get('uploadDate', 'Unknown')}\n"
        if r.get("doctorName"): content += f"Doctor: {r.get('doctorName')}\n"
        if r.get("diagnosis"): content += f"Diagnosis: {r.get('diagnosis')}\n"
        if r.get("extractedText"): content += f"Extracted Content:\n{r['extractedText'][:1000]}...\n"
        docs.append(Document(page_content=content, metadata={"source": r.get('fileName', 'unknown')}))
        
    try:
        llm = _get_llm()
        prompt = PromptTemplate.from_template(
            "You are an expert AI clinical assistant. Review the following medical records of a patient and provide a comprehensive but concise summary of their medical history, chronologically. Highlight key diagnoses, medications, and potential risks. Also, provide suggestions for drug medicines to use based on the patient's conditions.\n\n"
            "IMPORTANT: You MUST include a clear warning sign stating that this summary and drug medicine suggestions are entirely AI-generated and the patient must consult a doctor before taking any medication.\n\n"
            "CRITICAL INSTRUCTION: If the provided Context does not contain any specific medical diagnoses, extracted text, or meaningful health information (for example, if it only shows 'Record Type: other' with no text), DO NOT hallucinate or makeup a patient's history. Instead, reply EXACTLY with: 'Insufficient medical data found in the uploaded documents. (Note: Image OCR extraction may be currently unavailable).'\n\nContext:\n{context}\n\nSummary:"
        )
        chain = prompt | llm
        response = chain.invoke({"context": _format_docs(docs)})
        return response.content
    except Exception as e:
        print(f"Summarization Error: {e}")
        return "An internal error occurred while generating the summary."

async def ask_clinical_question(db, patient_id: str, question: str) -> str:
    cursor = db["medical_records"].find({"patientId": patient_id})
    records = await cursor.to_list(length=100)
    
    docs = []
    for r in records:
        if r.get("extractedText"):
            content = f"Document: {r.get('fileName')}\nContent: {r['extractedText'][:1500]}\n"
            docs.append(Document(page_content=content, metadata={"source": r.get('fileName', 'unknown')}))
            
    try:
        llm = _get_llm()
        prompt = PromptTemplate.from_template(
            "You are a clinical decision support assistant advising a doctor. Based on the patient's existing records provided below, answer the doctor's question accurately. If the answer is not in the records, state that clearly.\n\n"
            "CRITICAL INSTRUCTION: If the Context is completely empty or lacks meaningful medical data, do NOT hallucinate patient info. State clearly that the records lack sufficient text data.\n\nContext:\n{context}\n\nDoctor's Question: {question}\n\nAnswer:"
        )
        chain = prompt | llm
        response = chain.invoke({"context": _format_docs(docs), "question": question})
        return response.content
    except Exception as e:
        print(f"Q&A Error: {e}")
        return "An internal error occurred while processing the question."
