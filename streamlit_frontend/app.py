import streamlit as st
import time
import requests
import pandas as pd
import datetime
from dotenv import load_dotenv

load_dotenv()

st.set_page_config(
    page_title="Clinical System",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Basic session state initialization
if "token" not in st.session_state: st.session_state.token = None
if "role" not in st.session_state: st.session_state.role = None
if "user_id" not in st.session_state: st.session_state.user_id = None
if "user_info" not in st.session_state: st.session_state.user_info = {}
if "current_page" not in st.session_state: st.session_state.current_page = "Login"

API_URL = "http://localhost:8000"

def get_headers():
    if st.session_state.get("token"):
        return {"Authorization": f"Bearer {st.session_state.token}"}
    return {}

def render_login():
    if st.session_state.get("token"):
        st.success("You are already logged in!")
        st.info(f"Role: {st.session_state.role.capitalize()}")
        if st.button("Logout"):
            st.session_state.token = None
            st.session_state.role = None
            st.session_state.user_id = None
            st.session_state.user_info = None
            st.session_state.current_page = "Login"
            st.rerun()
        return

    st.title("Login or Sign Up")
    tab1, tab2 = st.tabs(["Login", "Sign Up"])

    with tab1:
        st.subheader("Login to your account")
        with st.form("login_form"):
            email = st.text_input("Email")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Login")
            
            if submitted:
                if not email or not password:
                    st.error("Please fill in all fields")
                else:
                    with st.spinner("Logging in..."):
                        res = requests.post(f"{API_URL}/auth/login", data={"username": email, "password": password})
                        if res.status_code == 200:
                            data = res.json()
                            st.session_state.token = data["access_token"]
                            user_res = requests.get(f"{API_URL}/auth/me", headers=get_headers())
                            if user_res.status_code == 200:
                                user_data = user_res.json()
                                st.session_state.role = user_data["role"]
                                st.session_state.user_id = user_data["id"]
                                st.session_state.user_info = user_data
                                st.success("Login successful!")
                                st.session_state.current_page = "Patient Portal" if user_data["role"] == "patient" else "Doctor Portal"
                                time.sleep(1)
                                st.rerun()
                        else:
                            st.error("Invalid email or password")

    with tab2:
        st.subheader("Create a new account")
        with st.form("register_form"):
            new_name = st.text_input("Full Name")
            new_email = st.text_input("Email Address")
            new_password = st.text_input("Password", type="password")
            new_phone = st.text_input("Phone Number")
            new_role = st.selectbox("I am a...", ["patient", "doctor"])
            
            if new_role == "patient":
                min_date = datetime.date(1950, 1, 1)
                max_date = datetime.date.today()
                dob = st.date_input("Date of Birth", value=None, min_value=min_date, max_value=max_date)
                spec, license_no = None, None
            else:
                dob = None
                spec = st.text_input("Specialization")
                license_no = st.text_input("License Number")
            
            st.markdown("---")
            consent = st.checkbox("I agree to the Privacy Policy and explicitly consent to AI processing of my medical records for clinical summaries.")
            
            submitted = st.form_submit_button("Sign Up")
            
            if submitted:
                if not new_name or not new_email or not len(new_password) >= 6:
                    st.error("Please fill all required fields correctly (Password min 6 chars).")
                elif not consent:
                    st.error("You must agree to the Privacy Policy and consent to data processing to register.")
                else:
                    with st.spinner("Registering..."):
                        data = {"name": new_name, "email": new_email, "password": new_password, "role": new_role, "phone": new_phone}
                        if dob: data["dateOfBirth"] = dob.isoformat()
                        if spec: data["specialization"] = spec
                        if license_no: data["licenseNumber"] = license_no
                            
                        res = requests.post(f"{API_URL}/auth/register", json=data)
                        if res.status_code == 200:
                            st.success("Registration successful! Please login from the other tab.")
                        else:
                            st.error(f"Error: {res.json().get('detail', 'Unknown error')}")

def render_patient_portal():
    if not st.session_state.get("token") or st.session_state.role != "patient":
        st.error("Access Denied. Only patients can view this portal.")
        return
        
    st.title("Patient Portal")
    user_info = st.session_state.get("user_info", {})
    patient_id = user_info.get("patientId", st.session_state.user_id)
    
    st.markdown(f"**Welcome, {user_info.get('name', 'Patient')}!**")
    
    with st.expander("👤 My Profile Info", expanded=False):
        col1, col2 = st.columns(2)
        with col1:
            st.write(f"**Patient ID:** `{patient_id}`")
            st.write(f"**Email:** {user_info.get('email', 'N/A')}")
        with col2:
            st.write(f"**Phone:** {user_info.get('phone', 'N/A')}")
            dob = user_info.get('dateOfBirth')
            st.write(f"**DOB:** {dob[:10]}" if dob else "**DOB:** N/A")
            
        st.divider()
        if st.button("🗑️ Delete My Account & All Data", type="primary"):
            with st.spinner("Deleting all your data securely..."):
                del_res = requests.delete(f"{API_URL}/users/me", headers=get_headers())
                if del_res.status_code == 200:
                    st.success("Account and all data successfully deleted!")
                    time.sleep(2)
                    st.session_state.token = None
                    st.session_state.role = None
                    st.session_state.user_id = None
                    st.session_state.user_info = None
                    st.session_state.current_page = "Login"
                    st.rerun()
                else:
                    st.error("Failed to delete account.")

    tab1, tab2, tab3 = st.tabs(["My Records", "Upload Document", "Health Summary"])
    
    with tab1:
        st.subheader("Your Medical Records & Prescriptions")
        if st.button("Refresh Records"):
            with st.spinner("Fetching..."):
                res = requests.get(f"{API_URL}/documents/patient", headers=get_headers())
                if res.status_code == 200:
                    docs = res.json()
                    if docs:
                        df = pd.DataFrame(docs)
                        df["uploadDate"] = pd.to_datetime(df["uploadDate"]).dt.strftime('%Y-%m-%d %H:%M')
                        st.dataframe(
                            df[["fileName", "fileType", "uploadDate", "doctorName", "fileUrl"]], 
                            use_container_width=True,
                            column_config={"fileUrl": st.column_config.LinkColumn("Document Link", display_text="📄 View Document")}
                        )
                    else:
                        st.info("No medical records found.")
                else:
                    st.error("Failed to load documents.")

    with tab2:
        st.subheader("Upload an existing Medical Record")
        with st.form("upload_form", clear_on_submit=True):
            uploaded_file = st.file_uploader("Choose file", type=["pdf", "png", "jpg", "jpeg"])
            file_type = st.selectbox("Document Type", ["lab_report", "imaging", "other"])
            doctor_name = st.text_input("Prescribing Doctor (Optional)")
            notes = st.text_area("Patient Notes/Symptoms (Optional)")
            
            if st.form_submit_button("Upload securely"):
                if uploaded_file is None:
                    st.error("Please select a file to upload.")
                else:
                    with st.spinner("Uploading and analyzing document..."):
                        files = {"file": (uploaded_file.name, uploaded_file, uploaded_file.type)}
                        data = {"fileType": file_type}
                        if doctor_name: data["doctorName"] = doctor_name
                        if notes: data["notes"] = notes
                        res = requests.post(f"{API_URL}/documents/upload", files=files, data=data, headers=get_headers())
                        if res.status_code == 200:
                            st.success("Document uploaded securely!")
                        else:
                            st.error(f"Upload failed: {res.json().get('detail', 'Unknown Error')}")

    with tab3:
        st.subheader("AI Health Summary")
        if st.button("Generate My Health Summary"):
            with st.spinner("Smart Clinical Management Platform AI is reviewing your records..."):
                res = requests.get(f"{API_URL}/insights/summary/{st.session_state.user_id}", headers=get_headers())
                if res.status_code == 200:
                    st.write(res.json().get("summary", "No summary could be generated."))
                else:
                    st.error("Could not fetch summary.")

def render_doctor_portal():
    if not st.session_state.get("token") or st.session_state.role != "doctor":
        st.error("Access Denied. Only doctors can view this portal.")
        return
        
    st.title("Doctor Dashboard")
    user_info = st.session_state.get("user_info", {})
    doctor_id = user_info.get("doctorId", st.session_state.user_id)
    
    st.markdown(f"**Welcome, Dr. {user_info.get('name', 'Doctor')}!**")
    
    with st.expander("👨‍⚕️ My Profile Info", expanded=False):
        col1, col2 = st.columns(2)
        with col1:
            st.write(f"**Doctor ID:** `{doctor_id}`")
            st.write(f"**Email:** {user_info.get('email', 'N/A')}")
        with col2:
            st.write(f"**Phone:** {user_info.get('phone', 'N/A')}")
            st.write(f"**Specialization:** {user_info.get('specialization', 'N/A')}")

    patient_id_input = st.text_input("Enter Patient ID (e.g. PAT123456 or MongoDB Object ID)")
    if not patient_id_input:
        st.info("Please enter a Patient ID to begin consulting.")
        return

    # Fetch patient details to validate
    with st.spinner("Fetching patient details..."):
        res = requests.get(f"{API_URL}/users/patient/{patient_id_input}", headers=get_headers())
        if res.status_code != 200:
            st.error("Patient not found. Please check the ID.")
            return
        
        patient_data = res.json()
        patient_id = patient_data["id"]

    # Show patient details
    with st.expander(f"👤 Patient Details: {patient_data.get('name', 'Unknown')}", expanded=True):
        col1, col2 = st.columns(2)
        with col1:
            st.write(f"**Patient ID:** `{patient_data.get('patientId', 'N/A')}`")
            st.write(f"**Email:** {patient_data.get('email', 'N/A')}")
        with col2:
            st.write(f"**Phone:** {patient_data.get('phone', 'N/A')}")
            dob = patient_data.get('dateOfBirth')
            st.write(f"**DOB:** {dob[:10]}" if dob else "**DOB:** N/A")

    # Show patient documents
    with st.expander("📁 Patient Documents", expanded=False):
        doc_res = requests.get(f"{API_URL}/documents/patient/{patient_id}", headers=get_headers())
        if doc_res.status_code == 200:
            docs = doc_res.json()
            if docs:
                df = pd.DataFrame(docs)
                df["uploadDate"] = pd.to_datetime(df["uploadDate"]).dt.strftime('%Y-%m-%d %H:%M')
                st.dataframe(
                    df[["fileName", "fileType", "uploadDate", "doctorName", "fileUrl"]], 
                    use_container_width=True,
                    column_config={"fileUrl": st.column_config.LinkColumn("Document Link", display_text="📄 View Document")}
                )
            else:
                st.info("No medical records found.")
        else:
            st.error("Failed to load documents.")

    tab1, tab2, tab3 = st.tabs(["AI Clinical Summary", "Decision Support Q&A", "Create Prescription"])
    
    with tab1:
        st.subheader(f"Patient Summary: {patient_data.get('patientId', patient_id)}")
        if st.button("Fetch Comprehensive Summary"):
            with st.spinner("Analyzing patient records using LangChain & Groq..."):
                res = requests.get(f"{API_URL}/insights/summary/{patient_id}", headers=get_headers())
                if res.status_code == 200:
                    st.write(res.json().get("summary", "No summary found."))
                else:
                    st.error(f"Failed to fetch summary: {res.json().get('detail', 'Error')}")

    with tab2:
        st.subheader("AI Clinical Decision Support Assistant")
        question = st.text_area("Your Question")
        if st.button("Ask Assistant"):
            if not question:
                st.error("Please enter a question.")
            else:
                with st.spinner("Consulting Smart Clinical Management Platform Assistant..."):
                    res = requests.post(f"{API_URL}/insights/ask", json={"patient_id": patient_id, "question": question}, headers=get_headers())
                    if res.status_code == 200:
                        st.markdown(f"**Answer:**\n\n{res.json().get('answer', 'No answer yielded.')}")
                    else:
                        st.error("Error communicating with AI Assistant.")

    with tab3:
        st.subheader("Generate Digital Prescription")
        with st.form("prescription_form", clear_on_submit=True):
            diag = st.text_input("Diagnosis")
            meds = st.text_area("Medications")
            notes = st.text_area("Doctor's Notes / Advice")
            
            if st.form_submit_button("Generate & Sync Prescription"):
                if not diag or not meds:
                    st.error("Diagnosis and Medications are required.")
                else:
                    with st.spinner("Generating secure PDF and syncing..."):
                        data = {"patient_id": patient_id, "diagnosis": diag, "medications": meds, "notes": notes}
                        res = requests.post(f"{API_URL}/prescriptions/", json=data, headers=get_headers())
                        if res.status_code == 200:
                            st.success("Prescription generated and synced successfully!")
                            st.markdown(f"[Download PDF Report]({res.json().get('fileUrl')})")
                        else:
                            st.error(f"Failed to generate prescription: {res.json().get('detail', 'Error')}")
 
st.sidebar.title("Navigation")
menu = ["Login"]
if st.session_state.get("token"):
    if st.session_state.role == "patient":
        menu = ["Patient Portal"]
    elif st.session_state.role == "doctor":
        menu = ["Doctor Portal"]
    menu.append("Logout")

choice = st.sidebar.radio("Go to", menu, index=0)

if choice == "Logout":
    st.session_state.token = None
    st.session_state.role = None
    st.session_state.user_id = None
    st.session_state.user_info = {}
    st.session_state.current_page = "Login"
    st.rerun()

if choice == "Login":
    render_login()
elif choice == "Patient Portal":
    render_patient_portal()
elif choice == "Doctor Portal":
    render_doctor_portal()
