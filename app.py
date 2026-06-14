import streamlit as st
import sqlite3
import hashlib

# =================================================
# CONFIG
# =================================================
st.set_page_config(page_title="AI Interview Generator", layout="centered")

# =================================================
# DATABASE
# =================================================
@st.cache_resource
def get_db():
    return sqlite3.connect("users.db", check_same_thread=False)

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

def init_db():
    conn = get_db()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE,
            password TEXT,
            role TEXT
        )
    """)

    cur.execute("SELECT * FROM users WHERE username='admin'")
    if cur.fetchone() is None:
        cur.execute(
            "INSERT INTO users VALUES (NULL, ?, ?, ?)",
            ("admin", hash_password("admin123"), "admin")
        )

    conn.commit()

def register_user(u, p):
    conn = get_db()
    cur = conn.cursor()
    try:
        cur.execute("INSERT INTO users VALUES (NULL, ?, ?, ?)", (u, hash_password(p), "user"))
        conn.commit()
        return True
    except:
        return False

def login_user(u, p):
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT username, role FROM users WHERE username=? AND password=?", (u, hash_password(p)))
    return cur.fetchone()

def get_users():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id, username, role FROM users")
    return cur.fetchall()

# INIT
if "db_init" not in st.session_state:
    init_db()
    st.session_state.db_init = True

if "logged_in" not in st.session_state:
    st.session_state.logged_in = False

# =================================================
# 🔐 AUTH
# =================================================
if not st.session_state.logged_in:

    st.title("🔐 Login / Register")

    tab1, tab2 = st.tabs(["Login", "Register"])

    with tab1:
        u = st.text_input("Username")
        p = st.text_input("Password", type="password")

        if st.button("Login"):
            user = login_user(u, p)
            if user:
                st.session_state.logged_in = True
                st.session_state.username = user[0]
                st.session_state.role = user[1]
                st.rerun()
            else:
                st.error("Invalid credentials")

    with tab2:
        nu = st.text_input("New Username")
        np = st.text_input("New Password", type="password")

        if st.button("Register"):
            if register_user(nu, np):
                st.success("Registered successfully! Login now.")
            else:
                st.error("Username already exists")

# =================================================
# 🧠 MAIN APP
# =================================================
else:

    import google.generativeai as genai
    import pandas as pd
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet
    import tempfile

    genai.configure(api_key="AQ.Ab8RN6IwOZApVJm0xaAPgzYfQ6MF_BCER9rMDRtu-859U8MBjw")
    model = genai.GenerativeModel("gemini-2.5-flash")

    st.sidebar.success(f"👤 {st.session_state.username}")
    st.sidebar.write(f"Role: {st.session_state.role}")

    if st.sidebar.button("Logout"):
        st.session_state.logged_in = False
        st.rerun()

    # Admin
    if st.session_state.role == "admin":
        if st.sidebar.button("View Users"):
            df = pd.DataFrame(get_users(), columns=["ID", "Username", "Role"])
            st.dataframe(df)

    st.title("🧠 AI Interview Question Generator")

    role = st.text_input("Role / Position")
    level = st.selectbox("Experience Level", ["Select", "Fresher", "Mid", "Senior"])
    tech = st.text_input("Technologies")

    if "questions" not in st.session_state:
        st.session_state.questions = ""

    # =================================================
    # 🔥 FIXED FUNCTION
    # =================================================
    def ensure_10_questions(section_text, title):
        lines = []

        for l in section_text.split("\n"):
            l = l.strip()

            if l and (l[0].isdigit() or "?" in l or l.startswith("-")):
                lines.append(l)

        # If less than 10 → generate more
        if len(lines) < 10:
            missing = 10 - len(lines)

            extra_prompt = f"""
Generate {missing} more {title} interview questions for {role}.
Only questions.
Number them.
"""

            extra = model.generate_content(extra_prompt).text.split("\n")

            for e in extra:
                e = e.strip()
                if e and (e[0].isdigit() or "?" in e):
                    lines.append(e)

        # Clean numbering
        final = []
        for i, q in enumerate(lines[:10], start=1):
            q = q.lstrip("0123456789. ").strip()
            final.append(f"{i}. {q}")

        return "\n".join(final)

    # =================================================
    # GENERATE
    # =================================================
    if st.button("🚀 Generate Questions"):

        if not role or level == "Select":
            st.warning("Fill role and level")
        else:
            with st.spinner("⚡ Generating..."):

                prompt = f"""
You are an expert interviewer.

Role: {role}
Experience Level: {level}
Technologies: {tech}

Generate:

### Technical Round
10 questions

### Managerial Round
10 questions

### HR Round
10 questions

Rules:
- Number each question
- One per line
- No explanations
"""

                try:
                    res = model.generate_content(prompt)
                    text = res.text.strip()

                    sections = text.split("###")
                    final_output = ""

                    for sec in sections:
                        if "Technical" in sec:
                            fixed = ensure_10_questions(sec, "technical")
                            final_output += "### Technical Round\n" + fixed + "\n\n"

                        elif "Managerial" in sec:
                            fixed = ensure_10_questions(sec, "managerial")
                            final_output += "### Managerial Round\n" + fixed + "\n\n"

                        elif "HR" in sec:
                            fixed = ensure_10_questions(sec, "HR")
                            final_output += "### HR Round\n" + fixed + "\n\n"

                    st.session_state.questions = final_output

                except Exception as e:
                    st.error(e)

    # =================================================
    # DISPLAY
    # =================================================
    if st.session_state.questions:

        st.subheader("📋 Generated Questions")

        sections = st.session_state.questions.split("###")

        for sec in sections:
            if sec.strip():
                title = sec.split("\n")[0]

                with st.expander(title, expanded=True):
                    st.markdown("### " + sec.strip())

    # =================================================
    # PDF
    # =================================================
    if st.session_state.questions:

        if st.button("📄 Download PDF"):

            temp = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
            doc = SimpleDocTemplate(temp.name)
            styles = getSampleStyleSheet()

            content = []
            for line in st.session_state.questions.split("\n"):
                content.append(Paragraph(line, styles["Normal"]))
                content.append(Spacer(1, 10))

            doc.build(content)

            with open(temp.name, "rb") as f:
                st.download_button("📥 Download PDF", f, "Interview_Questions.pdf")