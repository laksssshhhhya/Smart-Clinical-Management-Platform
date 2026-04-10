# Smart Clinical Management Platform

Welcome to the **Smart Clinical Management Platform**! This project is a streamlined healthcare management system designed to make interactions between patients and doctors simpler, safer, and much smarter. It bridges the gap between medical record keeping, AI-powered health summaries, and seamless daily clinical tasks.

With a focus on simplicity and usability, the Smart Clinical Management Platform leverages AI to condense complex medical reports into easy-to-read summaries, saving time for both doctors and patients.

---

## What does the Smart Clinical Management Platform do?

*   **Role-Based Access**: Dedicated portals for Patients and Doctors, providing the right tools for the right people.
*   **Medical Record Uploads**: Patients can securely upload lab reports, imaging, and prescriptions (powered by Cloudinary).
*   **AI-Powered Summaries**: Utilizing the Groq API and LangChain, complex medical reports are instantly summarized into easily digestible insights.
*   **Digital Prescriptions**: Doctors can write, issue, and manage digital prescriptions directly through the app.
*   **Context-Aware Q&A**: Efficiently answering health-related queries by directly consulting a patient's medical history and extracted records.

## The Tech Stack

The application is split into two cleanly separated layers:

*   **Frontend**: Built with **Streamlit** (Python). Fast, interactive, and cleanly-designed UI.
*   **Backend**: Built with **FastAPI** (Python). High-performance API using async capabilities.
*   **Database**: **MongoDB** (using Motor for async Python).
*   **File Storage**: **Cloudinary**.
*   **AI Engine**: **Groq API** + LangChain for fast LLM inference.

---

## Project Structure

```text
smart-clinical/
├── fastapi_backend/        # The FastAPI backend application
│   ├── main.py             # API Entry point
│   ├── models.py           # Database & Pydantic models
│   ├── services.py         # Business logic and AI integrations
│   ├── requirements.txt    # Python dependencies for the backend
│   └── .env                # Backend environment variables
├── streamlit_frontend/     # The Streamlit frontend application
│   ├── app.py              # Main frontend UI entry point
│   └── requirements.txt    # Python dependencies for the frontend
└── README.md               # You are here!
```

---

## How to Run the Project Locally

Running the Smart Clinical Management Platform on your local machine is straightforward. Follow the steps below sequentially.

### Prerequisites
Make sure you have **Python 3.8+** installed on your system.

### 1. Clone the Repository
```bash
git clone <your-github-repo-url>
cd <your-repo-folder-name>
```

### 2. Set Up the Backend (FastAPI)

Open a terminal and navigate to the backend directory:
```bash
cd fastapi_backend
```

**Install requirements:**
```bash
pip install -r requirements.txt
```

**Environment Variables:**
Create a `.env` file inside the `fastapi_backend` folder. You will need to add the following keys for the project to run properly:
```ini
MONGODB_URL="mongodb+srv://<your-mongodb-url>"
GROQ_API_KEY="<your-groq-api-key>"
CLOUDINARY_CLOUD_NAME="<your-cloudinary-name>"
CLOUDINARY_API_KEY="<your-cloudinary-api-key>"
CLOUDINARY_API_SECRET="<your-cloudinary-api-secret>"
JWT_SECRET_KEY="<your-random-jwt-secret>"
```

**Start the Backend Server:**
```bash
uvicorn main:app --reload
```
*The backend will now be running on `http://127.0.0.1:8000`.*

### 3. Set Up the Frontend (Streamlit)

Open a **new, separate terminal** and navigate to the frontend directory:
```bash
cd streamlit_frontend
```

**Install requirements:**
```bash
pip install -r requirements.txt
```

**Start the Frontend application:**
```bash
streamlit run app.py
```
*The Streamlit dashboard will automatically open in your web browser at `http://localhost:8501`.*

---

## Contributing
Want to make the project better? Feel free to fork the repository and submit a Pull Request! Any fixes, styling improvements, or new features are highly appreciated.
