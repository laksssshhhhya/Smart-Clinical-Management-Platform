# CareSafe - Healthcare Management System

A comprehensive healthcare management system with patient records, doctor access management, and AI-powered medical assistance.

## Project Structure

```
major/
├── frontend/          # Next.js frontend (deployed on Vercel)
├── backend/          # Node.js/Express backend API
├── rag/             # Python RAG service for AI assistant
└── README.md        # This file
```

## Features

- 🏥 Patient and doctor management
- 📋 Medical records management
- 🔐 Role-based access control
- 🤖 AI-powered medical assistant (RAG)
- 📁 File upload and storage (Cloudinary)
- 📧 Email notifications

## Prerequisites

- Node.js 18+ (for frontend and backend)
- Python 3.8+ (for RAG service)
- MongoDB (for database)
- OpenAI API key (for RAG service)
- Cloudinary account (for file storage)

## Getting Started

### 1. Clone the repository

```bash
git clone <your-repo-url>
cd major
```

### 2. Backend Setup

```bash
cd backend
npm install
cp .env.example .env
# Edit .env with your configuration
npm run dev
```

### 3. Frontend Setup

```bash
cd frontend
npm install
cp .env.example .env
# Edit .env with your configuration
npm run dev
```

### 4. RAG Service Setup (Optional)

```bash
cd rag
python -m venv venv
# On Windows:
venv\Scripts\activate
# On macOS/Linux:
source venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
# Edit .env with your OpenAI API key
python app.py
```

## Environment Variables

### Backend (`backend/.env`)
See `backend/.env.example` for required variables including:
- MongoDB connection string
- Cloudinary credentials
- SMTP settings
- RAG service URL

### Frontend (`frontend/.env`)
See `frontend/.env.example` for required variables including:
- Backend API URL

### RAG Service (`rag/.env`)
See `rag/.env.example` for required variables including:
- OpenAI API key

## Deployment

### Frontend (Vercel)
The frontend is configured for Vercel deployment:
1. Import your GitHub repo in Vercel
2. Vercel will auto-detect Next.js settings
3. Add environment variables in Vercel dashboard
4. Deploy!

### Backend
Deploy to your preferred Node.js hosting service (e.g., Railway, Render, Heroku)

### RAG Service
Deploy to a Python hosting service (e.g., Railway, Render, PythonAnywhere)

## Technology Stack

### Frontend
- Next.js 15
- TypeScript
- Tailwind CSS
- shadcn/ui components

### Backend
- Node.js
- Express.js
- MongoDB
- Cloudinary
- Nodemailer

### RAG Service
- Python
- Flask
- FAISS
- OpenAI API
- LangChain

## Contributing

1. Fork the repository
2. Create your feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add some amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## License

This project is licensed under the MIT License - see the LICENSE file for details.
