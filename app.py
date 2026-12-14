import streamlit as st
import pandas as pd
import html
import logging
import re
from datetime import datetime
from dotenv import load_dotenv

# Import modular components
from ml_utils.embedding_model import load_embedding_model
from engine.questions import QuestionError, generate_questions
from engine.recommender import process_candidates
from database import DatabaseManager

load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Streamlit page config
st.set_page_config(
    page_title="Candidate Recommendation Engine",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded"
)

# --- Authentication + DB (SQLite) ---

@st.cache_resource
def get_db() -> DatabaseManager:
    # Caches the DB manager across reruns.
    return DatabaseManager()


def auth_screen(db: DatabaseManager) -> None:
    st.markdown(
        """
        <div style="text-align: center; margin-top: 2rem;">
            <h2>🧠 Candidate Recommendation Engine</h2>
            <h3>🔐 Sign in</h3>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col1, col2, col3 = st.columns([1.2, 2, 1.2])
    with col2:
        login_tab, signup_tab = st.tabs(["Login", "Sign up"])

        with login_tab:
            with st.form("login_form", clear_on_submit=False):
                username = st.text_input("Username", key="login_username")
                password = st.text_input("Password", type="password", key="login_password")
                submitted = st.form_submit_button("Login")

                if submitted:
                    user = db.authenticate(username=username, password=password)
                    if user:
                        st.session_state.user = {
                            "id": user.id,
                            "username": user.username,
                            "email": user.email,
                            "full_name": user.full_name,
                            "role": user.role,
                        }
                        st.success(f"Welcome, {user.full_name or user.username}!")
                        st.rerun()
                    else:
                        st.error("Invalid username/password, or account disabled.")

            st.caption("Demo accounts: `admin` / `Admin@123`, `demo` / `Demo@123`")

        with signup_tab:
            with st.form("signup_form", clear_on_submit=False):
                st.write("Create a new account")
                su_username = st.text_input("Username", key="su_username")
                su_email = st.text_input("Email", key="su_email")
                su_full_name = st.text_input("Full name (optional)", key="su_full_name")
                su_password = st.text_input("Password", type="password", key="su_password")
                su_password2 = st.text_input("Confirm password", type="password", key="su_password2")
                submitted2 = st.form_submit_button("Sign up")

                if submitted2:
                    if su_password != su_password2:
                        st.error("Passwords do not match.")
                    else:
                        ok, msg = db.create_user(
                            username=su_username,
                            email=su_email,
                            password=su_password,
                            full_name=su_full_name,
                            role="user",
                        )
                        if ok:
                            st.success(msg + " You can now log in.")
                        else:
                            st.error(msg)


def plain(text: str) -> str:
    # Show model output as text, so it cannot add links or images to the page.
    return re.sub(r"([\\`*_{}\[\]()<>#+!|~$-])", r"\\\1", text)


def show_questions(row, mode: str) -> None:
    key = (row["Candidate ID"], mode)
    saved = st.session_state.setdefault("questions", {})
    if st.button("💬 Suggest interview questions", key=f"ask_{key[0]}"):
        with st.spinner("Writing questions..."):
            try:
                saved[key] = generate_questions(
                    st.session_state.results_job, row["Resume Text"], mode
                )
            except QuestionError as e:
                st.error(str(e))
    for number, q in enumerate(saved.get(key, []), start=1):
        with st.expander(f"{number}. {plain(q['question'])}"):
            st.markdown(f"**Why ask:** {plain(q['why_ask'])}")
            st.markdown(f"**A good answer:** {plain(q['good_answer'])}")
            st.markdown(f"**Warning signs:** {plain(q['red_flags'])}")


db = get_db()

if "user" not in st.session_state:
    auth_screen(db)
    st.stop()

# Header
st.markdown("""
    <h1 style='text-align: center; font-size: 2.5rem;'>🧠 Candidate Recommendation Engine</h1>
    <hr>
""", unsafe_allow_html=True)

# Sidebar: Reset Button
with st.sidebar:
    # Show logged-in user info at the top
    if "user" in st.session_state:
        u = st.session_state.user
        display_name = u.get("full_name") or u.get("username")
        st.markdown(f"👤 **{display_name}**")
        st.caption(f"{u.get('email', '')}")
        if st.button("🚪 Logout"):
            del st.session_state.user
            st.rerun()

    # st.header("Settings")

    if st.button("🔄 Start New Search"):
        st.session_state["upload_key"] = f"upload_{datetime.now().timestamp()}"
        st.session_state["jd_key"] = f"jd_{datetime.now().timestamp()}"
        for key in list(st.session_state.keys()):
            if key not in ["upload_key", "jd_key", "user"]:  # Preserve login
                del st.session_state[key]
        st.session_state["manual_count"] = 0
        st.rerun()


# Load embedding model
if 'embedding_model' not in st.session_state:
    with st.spinner("Loading AI model..."):
        st.session_state.embedding_model = load_embedding_model()
    st.success("✅ Model loaded")

# Job description
st.subheader("📄 Job Description")
job_description = st.text_area("Enter the job description", height=250, key=st.session_state.get("jd_key", "jd_1"))

# Candidate input
st.subheader("📥 Candidate Resumes")
uploaded_files = st.file_uploader(
    "Upload PDF or DOCX resumes",
    type=["pdf", "docx"],
    accept_multiple_files=True,
    key=st.session_state.get("upload_key", "upload_1")
)

st.markdown("Or enter resume texts manually:")
manual_count = st.number_input("Number of manual resumes", min_value=0, max_value=50, key = "manual_count")
manual_texts = [st.text_area(f"Manual Resume {i+1}", height=150) for i in range(manual_count)]

# Process button
if st.button("🚀 Recommend Candidates"):
    if not job_description.strip():
        st.error("Please enter a job description.")
    elif not uploaded_files and not any(t.strip() for t in manual_texts):
        st.error("Please provide at least one candidate resume.")
    else:
        with st.spinner("Analyzing candidates..."):
            try:
                # Use the centralized recommender function
                result = process_candidates(
                    model=st.session_state.embedding_model,
                    job_description=job_description,
                    uploaded_files=uploaded_files,
                    manual_texts=manual_texts
                )
                
                # Handle both old and new return formats
                if isinstance(result, tuple) and len(result) == 2:
                    df, duplicate_info = result
                else:
                    # Fallback for old format
                    df = result
                    duplicate_info = []
                    
            except Exception as e:
                st.error(f"Error processing candidates: {str(e)}")
                st.stop()
            
            if df.empty:
                st.error("No valid resumes found.")
                st.stop()
            
            # Store results and CSV data
            st.session_state.results = df
            st.session_state.results_job = job_description
            st.session_state.questions = {}
            st.session_state.duplicate_info = duplicate_info
            st.session_state.csv_data = df.drop(columns=["Resume Text"]).to_csv(index=False)
            st.success("✅ Recommendations generated!")
            
            # Show duplicate information if any
            if duplicate_info:
                st.warning(f"⚠️ Found {len(duplicate_info)} duplicate candidate(s) that were automatically removed:")
                for dup in duplicate_info:
                    st.info(f"• **{dup['name']}** ({dup['email']}) - {dup['reason']}")

# Show results if available
if 'results' in st.session_state:
    df = st.session_state.results
    st.subheader("👑 Top Candidates")
    st.caption(
        "Ranked by keyword match and semantic similarity combined. "
        "The score shows semantic similarity only, so it may not fall in rank order."
    )

    mode_labels = {
        "non_domain": "I don't know this field well (plain language)",
        "domain": "I know this field (technical depth)",
    }
    mode = st.radio(
        "Interview questions for",
        list(mode_labels),
        format_func=mode_labels.get,
        horizontal=True,
    )
    st.caption(
        "Generating questions sends the job description and that resume to Google Gemini, "
        "with email addresses and phone numbers removed."
    )

    for _, row in df.head(5).iterrows():
        # Name, email and phone come from the uploaded resume, so escape them.
        safe = {k: html.escape(str(row[k])) for k in ("Name", "Email", "Phone")}
        st.markdown(f"""
            <div class="candidate-card">
            <h4>#{row['Rank']} - {safe['Name']}</h4>
            <p><strong>Email:</strong> {safe['Email']}</p>
            <p><strong>Phone:</strong> {safe['Phone']}</p>
            <p><strong>Score:</strong> {row['Similarity Score']}</p>
            <p><strong>Status:</strong> <span class="{row['Status Class']}">{row['Status']}</span></p>
            </div>
        """, unsafe_allow_html=True)
        show_questions(row, mode)

    # Download CSV
    if 'csv_data' in st.session_state:
        st.download_button(
            "📥 Download Results as CSV",
            st.session_state.csv_data,
            file_name=f"recommendations_{datetime.now().strftime('%Y%m%d')}.csv",mime="text/csv")
    else:
        st.info("No data available for download. Please run a recommendation first.")

