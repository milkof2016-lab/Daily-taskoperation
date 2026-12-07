import datetime
import os
from pathlib import Path
import random
import smtplib
import sqlite3
from email.message import EmailMessage
import pandas as pd
import streamlit as st


# =========================================================
# 1. CONFIGURATION, FOLDERS & THEME
# =========================================================

APP_DIR = Path(r"C:\deo_daily_ops")
DATA_DIR = APP_DIR / "data"
UPLOADS_DIR = APP_DIR / "uploads"
ASSETS_DIR = APP_DIR / "assets"
DB_PATH = DATA_DIR / "deo_daily.db"

DATA_DIR.mkdir(parents=True, exist_ok=True)
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
ASSETS_DIR.mkdir(parents=True, exist_ok=True)

LOGO_PATH = Path(r"C:\nib_app\logo.png")

st.set_page_config(
    page_title="DEO Daily Operations | NIB International Bank",
    page_icon="⚡",
    layout="wide",
)

st.markdown(
    """
    <style>
        .stApp {
            background-color: #FFFFFF;
            color: #1F1F1F;
        }
        section[data-testid="stSidebar"], button[data-testid="stSidebarNavCollapseButton"] {
            display: none !important;
        }
        .block-container {
            max-width: 1320px;
            margin: 0 auto;
            padding-top: 1.5rem;
        }
        h1, h2, h3, h4, h5, h6 {
            color: #1B4D3E !important;
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            font-weight: 600;
        }
        .stButton>button {
            background-color: #1B4D3E;
            color: white;
            border-radius: 6px;
            border: none;
            font-weight: 600;
            padding: 0.5rem 1rem;
            transition: all 0.3s ease;
        }
        .stButton>button:hover {
            background-color: #123529;
            color: white;
        }
        div[data-testid="stMetricValue"] {
            color: #1B4D3E !important;
            font-size: 1.8rem !important;
        }
        div[data-testid="stMetricLabel"] {
            color: #555555 !important;
        }
        .stTextInput>div>div>input,
        .stSelectbox>div>div>select,
        .stTextArea>div>div>textarea,
        .stDateInput>div>div>input {
            background-color: #FAFAFA !important;
            color: #1F1F1F !important;
            border: 1px solid #D1DBD7 !important;
            border-radius: 6px;
        }
        div[data-baseweb="select"] > div {
            background-color: #FAFAFA !important;
            color: #1F1F1F !important;
            border: 1px solid #D1DBD7 !important;
        }
        .stDataFrame {
            border: 1px solid #D1DBD7;
            border-radius: 6px;
            overflow: hidden;
        }
    </style>
    """,
    unsafe_allow_html=True,
)


# =========================================================
# 2. CONSTANTS, EMAIL MAP & OTP HELPERS
# =========================================================

INITIAL_TEAM_MEMBERS = ["Misgana A.", "Yohanis D.", "Zena S.", "Workne E."]

TEAM_EMAILS = {
    "Misgana A.": "Misgana.Abera@nibbank.com.et",
    "Zena S.": "miswachee@gmail.com",
}

PRIORITY_LEVELS = ["Low", "Medium", "High", "Critical"]
STATUS_OPTIONS = ["Pending", "In Progress", "Completed", "Deferred"]
DEPARTMENT_DIVISIONS = ["DEO", "DSA", "DA", "Other"]

METRIC_CATEGORIES = [
    "Extract",
    "Dataset created",
    "Charts",
    "other",
    "BI new user created",
    "BI password reset",
    "ETL Monitoring",
    "Core Banking Oracle",
    "Kafka Streaming Pipeline",
    "Dashboard Maintenance",
    "Data Pump Export / Standby",
    "General Operation",
]

WAY_OF_SENT_OPTIONS = ["Outlook", "Telegram", "WhatsApp", "Other (Specify)"]


def generate_otp_code() -> str:
    return f"{random.randint(100000, 999999)}"


def get_smtp_config() -> dict:
    try:
        sec = st.secrets.get("smtp", {{}}) if hasattr(st, "secrets") else {{}}
    except Exception:
        sec = {{}}
    port_raw = sec.get("port") or os.environ.get("SMTP_PORT", "587")
    tls_raw = sec.get("use_tls")
    if tls_raw is None:
        tls_raw = os.environ.get("SMTP_USE_TLS", "true").lower() in ("1", "true", "yes")
    return {
        "host": (sec.get("host") or os.environ.get("SMTP_HOST", "")).strip(),
        "port": int(port_raw),
        "username": (sec.get("username") or os.environ.get("SMTP_USERNAME", "")).strip(),
        "password": (sec.get("password") or os.environ.get("SMTP_PASSWORD", "")).strip(),
        "sender_email": (
            sec.get("sender_email")
            or os.environ.get("SMTP_SENDER")
            or os.environ.get("SMTP_USERNAME", "")
        ).strip(),
        "use_tls": bool(tls_raw),
    }


def send_otp_email(
    recipient_email: str,
    recipient_name: str,
    sender_name: str,
    task_title: str,
    otp_code: str,
    task_id: int | None = None,
    requested_by: str = "",
) -> tuple[bool, str]:
    if not recipient_email:
        return False, "No email address configured for recipient."

    cfg = get_smtp_config()
    if not cfg["host"] or not cfg["sender_email"]:
        return False, "SMTP not configured (set SMTP_HOST and SMTP_SENDER/SMTP_USERNAME)."

    msg = EmailMessage()
    msg["Subject"] = f"[NIB DEO] Task Assignment OTP: {otp_code} - {task_title}"
    msg["From"] = cfg["sender_email"]
    msg["To"] = recipient_email

    task_ref = f"Task ID: {task_id}" if task_id is not None else "New Task"
    req_line = f"Requested By: {requested_by}\n" if requested_by else ""
    msg.set_content(
        f"Hello {recipient_name},\n\n"
        f"{sender_name} assigned a task/notification to you in DEO Daily Operations.\n\n"
        f"Task: {task_title} ({task_ref})\n"
        f"{req_line}"
        f"Your Task OTP: {otp_code}\n\n"
        f"Enter this exact OTP ({otp_code}) to take the task.\n"
    )

    try:
        with smtplib.SMTP(cfg["host"], cfg["port"], timeout=15) as server:
            if cfg["use_tls"]:
                server.starttls()
            if cfg["username"] and cfg["password"]:
                server.login(cfg["username"], cfg["password"])
            server.send_message(msg)
        return True, f"OTP emailed to {recipient_email}"
    except Exception as exc:
        return False, f"Email failed ({recipient_email}): {exc}"


def year_week_to_iso_range(year_week: str) -> str:
    parts = str(year_week).strip().upper().replace("W", "").split("-")
    iso_year = int(parts[0])
    iso_week = int(parts[1])
    jan4 = datetime.date(iso_year, 1, 4)
    week1_monday = jan4 - datetime.timedelta(days=jan4.weekday())
    monday = week1_monday + datetime.timedelta(weeks=iso_week - 1)
    sunday = monday + datetime.timedelta(days=6)
    return f"{monday.isoformat()} – {sunday.isoformat()}"


# =========================================================
# 3. DATABASE SETUP, NOTIFICATIONS & OTP TASK TAKING
# =========================================================

def get_db_connection():
    conn = sqlite3.connect(str(DB_PATH), timeout=30)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _ensure_column(conn, table: str, column: str, definition: str):
    existing = [c[1] for c in conn.execute(f"PRAGMA table_info({table})").fetchall()]
    if column not in existing:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
        conn.commit()


def init_database():
    with get_db_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS deo_tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_title TEXT NOT NULL,
                task_description TEXT,
                assigned_to TEXT NOT NULL,
                task_date TEXT NOT NULL,
                metric_category TEXT NOT NULL,
                requested_by TEXT,
                way_of_sent TEXT,
                script_content TEXT,
                file_path TEXT,
                priority TEXT NOT NULL,
                status TEXT NOT NULL,
                otp_code TEXT,
                otp_verified INTEGER DEFAULT 0,
                taken_by TEXT,
                taken_at TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        for col, defn in [
            ("file_path", "TEXT DEFAULT ''"),
            ("otp_code", "TEXT DEFAULT ''"),
            ("otp_verified", "INTEGER DEFAULT 0"),
            ("taken_by", "TEXT DEFAULT ''"),
            ("taken_at", "TEXT DEFAULT ''"),
        ]:
            _ensure_column(conn, "deo_tasks", col, defn)

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS deo_users (
                username TEXT PRIMARY KEY,
                password TEXT NOT NULL,
                email TEXT DEFAULT '',
                role TEXT DEFAULT 'Standard User',
                division TEXT DEFAULT 'DEO',
                is_active INTEGER DEFAULT 1
            )
            """
        )
        for col, defn in [
            ("email", "TEXT DEFAULT ''"),
            ("role", "TEXT DEFAULT 'Standard User'"),
            ("division", "TEXT DEFAULT 'DEO'"),
            ("is_active", "INTEGER DEFAULT 1"),
        ]:
            _ensure_column(conn, "deo_users", col, defn)

        for member in INITIAL_TEAM_MEMBERS:
            mapped_email = TEAM_EMAILS.get(member, "")
            existing = conn.execute("SELECT username, email FROM deo_users WHERE username = ?", (member,)).fetchone()
            if not existing:
                default_role = "Administrator" if member == "Misgana A." else "Standard User"
                conn.execute(
                    "INSERT INTO deo_users (username, password, email, role, division, is_active) VALUES (?, ?, ?, ?, 'DEO', 1)",
                    (member, "password123", mapped_email, default_role),
                )
            else:
                if member == "Misgana A.":
                    conn.execute("UPDATE deo_users SET role = 'Administrator' WHERE username = ?", (member,))
                if mapped_email and not (existing[1] or "").strip():
                    conn.execute("UPDATE deo_users SET email = ? WHERE username = ?", (mapped_email, member))

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS deo_logs (
                log_id INTEGER PRIMARY KEY AUTOINCREMENT,
                team_member TEXT NOT NULL,
                log_content TEXT NOT NULL,
                log_date TEXT DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS deo_notifications (
                notif_id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id INTEGER,
                recipient TEXT NOT NULL,
                sender TEXT NOT NULL,
                division TEXT NOT NULL DEFAULT 'DEO',
                task_title TEXT,
                message TEXT NOT NULL,
                otp_code TEXT,
                is_read INTEGER DEFAULT 0,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        _ensure_column(conn, "deo_notifications", "task_id", "INTEGER")
        _ensure_column(conn, "deo_notifications", "otp_code", "TEXT DEFAULT ''")
        conn.commit()


init_database()


def get_user_email(username: str) -> str:
    if not username:
        return ""
    with get_db_connection() as conn:
        row = conn.execute("SELECT COALESCE(email, '') FROM deo_users WHERE username = ?", (username,)).fetchone()
        if row and row[0].strip():
            return row[0].strip()
    return TEAM_EMAILS.get(username, "").strip()


def create_notification(
    recipient: str,
    sender: str,
    division: str,
    task_title: str,
    message: str,
    task_id: int | None = None,
    otp_code: str | None = None,
    requested_by: str = "",
    send_email: bool = False,
) -> tuple[str, list[str]]:
    email_notes: list[str] = []
    resolved_otp = otp_code or (generate_otp_code() if send_email else "")

    if division != "DEO" or not recipient:
        return resolved_otp, email_notes

    with get_db_connection() as conn:
        conn.execute(
            """
            INSERT INTO deo_notifications (task_id, recipient, sender, division, task_title, message, otp_code, is_read)
            VALUES (?, ?, ?, ?, ?, ?, ?, 0)
            """,
            (task_id, recipient, sender, division, task_title, message, resolved_otp),
        )
        if task_id is not None and resolved_otp:
            conn.execute(
                "UPDATE deo_tasks SET otp_code = COALESCE(NULLIF(otp_code, ''), ?) WHERE id = ?",
                (resolved_otp, int(task_id)),
            )
        conn.commit()

    if send_email and resolved_otp:
        targets = []
        rec_email = get_user_email(recipient)
        if rec_email:
            targets.append((recipient, rec_email))
        snd_email = get_user_email(sender)
        if snd_email and snd_email != rec_email:
            targets.append((sender, snd_email))

        for person_name, addr in targets:
            _, status_msg = send_otp_email(
                recipient_email=addr,
                recipient_name=person_name,
                sender_name=sender,
                task_title=task_title,
                otp_code=resolved_otp,
                task_id=task_id,
                requested_by=requested_by,
            )
            email_notes.append(status_msg)

    return resolved_otp, email_notes


def take_task_with_otp(task_id: int, taker_user: str, entered_otp: str, division: str) -> tuple[bool, str]:
    clean_otp = (entered_otp or "").strip()
    if not clean_otp:
        return False, "Please enter the 6-digit OTP to take this task."

    with get_db_connection() as conn:
        t_row = conn.execute(
            "SELECT task_title, assigned_to, otp_code FROM deo_tasks WHERE id = ?",
            (int(task_id),),
        ).fetchone()
        if not t_row:
            return False, f"Task ID {task_id} was not found."

        task_title, prev_assignee, task_otp = t_row
        expected_otp = (task_otp or "").strip()
        if not expected_otp:
            n_row = conn.execute(
                "SELECT otp_code FROM deo_notifications WHERE task_id = ? AND otp_code IS NOT NULL AND otp_code != '' ORDER BY notif_id DESC LIMIT 1",
                (int(task_id),),
            ).fetchone()
            expected_otp = (n_row[0] or "").strip() if n_row else ""

        if not expected_otp:
            return False, "No OTP is registered for this task."
        if clean_otp != expected_otp:
            return False, "Invalid OTP. Enter the exact OTP sent for this task."

        now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn.execute(
            """
            UPDATE deo_tasks
            SET assigned_to = ?, status = 'In Progress', otp_verified = 1, otp_code = ?, taken_by = ?, taken_at = ?
            WHERE id = ?
            """,
            (taker_user, expected_otp, taker_user, now_str, int(task_id)),
        )
        conn.commit()

    if division == "DEO" and prev_assignee and prev_assignee != taker_user:
        create_notification(
            recipient=prev_assignee,
            sender=taker_user,
            division=division,
            task_title=task_title,
            message=f"Task ID {task_id} ('{task_title}') was taken by {taker_user} using OTP {expected_otp}.",
            task_id=int(task_id),
            otp_code=expected_otp,
            send_email=False,
        )

    return True, f"Task ID {task_id} ('{task_title}') taken by {taker_user} with OTP {expected_otp} (Status: In Progress)."


def get_unread_notification_count(username: str) -> int:
    with get_db_connection() as conn:
        row = conn.execute(
            "SELECT COUNT(*) FROM deo_notifications WHERE recipient = ? AND division = 'DEO' AND is_read = 0",
            (username,),
        ).fetchone()
        return int(row[0]) if row else 0


def get_team_members():
    with get_db_connection() as conn:
        rows = conn.execute("SELECT username FROM deo_users ORDER BY username").fetchall()
        return [r[0] for r in rows] if rows else INITIAL_TEAM_MEMBERS


def save_uploaded_attachment(uploaded_file) -> str:
    safe_filename = f"{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}_{uploaded_file.name}"
    target_path = UPLOADS_DIR / safe_filename
    with open(target_path, "wb") as f:
        f.write(uploaded_file.getbuffer())
    return str(target_path)


TEAM_MEMBERS = get_team_members()


# =========================================================
# 4. TOP HEADER, DIVISION & AUTHENTICATION BAR
# =========================================================

if "authenticated_user" not in st.session_state:
    st.session_state["authenticated_user"] = None

hdr_left, hdr_mid, hdr_right = st.columns([1.3, 3.2, 1.5])
with hdr_left:
    if LOGO_PATH.exists():
        st.image(str(LOGO_PATH), use_container_width=True)
    else:
        st.markdown("### 🦁 NIB Bank")
with hdr_mid:
    st.markdown("## ⚡ DEO Daily Operations")
    st.caption("Data Engineering & Operations — Task Tracking, OTP Assignment, Logs & Metrics")
with hdr_right:
    selected_division = st.selectbox("Active Division", DEPARTMENT_DIVISIONS, index=0, key="top_division_select")
    if selected_division == "DEO":
        st.success("🟢 DEO Active")
    else:
        st.warning(f"⚠️ {selected_division} Selected")

st.divider()

if st.session_state["authenticated_user"] is None:
    _, login_box, _ = st.columns([1.5, 2.0, 1.5])
    with login_box:
        st.subheader("🔐 Team Login")
        login_user = st.selectbox("Select User", TEAM_MEMBERS)
        login_pass = st.text_input("Password", type="password")

        if st.button("Login", use_container_width=True):
            with get_db_connection() as conn:
                row = conn.execute(
                    "SELECT password, COALESCE(is_active, 1) FROM deo_users WHERE username = ?",
                    (login_user,),
                ).fetchone()
                if row and int(row[1]) == 0:
                    st.error("This account is deactivated. Contact an administrator.")
                elif row and row[0] == login_pass:
                    st.session_state["authenticated_user"] = login_user
                    st.success(f"Welcome, {login_user}!")
                    st.rerun()
                else:
                    st.error("Incorrect password.")
    st.stop()

current_user = st.session_state["authenticated_user"]

with get_db_connection() as conn:
    role_row = conn.execute(
        "SELECT role, COALESCE(division, 'DEO'), COALESCE(email, '') FROM deo_users WHERE username = ?",
        (current_user,),
    ).fetchone()
    user_role = role_row[0] if role_row else "Standard User"
    user_division = role_row[1] if role_row else "DEO"
    user_email = role_row[2] if role_row else TEAM_EMAILS.get(current_user, "")

is_admin = current_user == "Misgana A." or user_role == "Administrator"

navigation_options = [
    "Tasks Dashboard",
    "Create New Task",
    "Manage & Update Tasks",
    "Metrics & Aggregated Summary",
    "Daily Shift Logs",
]
if selected_division == "DEO":
    navigation_options.insert(1, "Notification Inbox")
if is_admin:
    navigation_options.append("Create New User")

if st.session_state.get("pending_nav") in navigation_options:
    st.session_state["nav_menu"] = st.session_state.pop("pending_nav")

if "nav_menu" not in st.session_state or st.session_state["nav_menu"] not in navigation_options:
    st.session_state["nav_menu"] = navigation_options[0]

nav_col, info_col, inbox_col, logout_col = st.columns([3.0, 2.6, 1.6, 1.0])
with nav_col:
    menu = st.selectbox("Navigation", navigation_options, key="nav_menu")
with info_col:
    st.markdown(f"👤 **{current_user}** — *{user_role}* ({user_division})")
    if user_email:
        st.caption(f"✉️ {user_email}")
with inbox_col:
    st.markdown("<br>", unsafe_allow_html=True)
    if selected_division == "DEO":
        unread_count = get_unread_notification_count(current_user)
        if st.button(f"🔔 Inbox ({unread_count})", key="top_inbox_btn", use_container_width=True):
            st.session_state["pending_nav"] = "Notification Inbox"
            st.rerun()
with logout_col:
    st.markdown("<br>", unsafe_allow_html=True)
    if st.button("Logout", use_container_width=True):
        st.session_state["authenticated_user"] = None
        st.session_state.pop("nav_menu", None)
        st.rerun()

with st.expander("🔑 Change Password"):
    with st.form("change_pwd_form"):
        c_old, c_new, c_btn = st.columns([2, 2, 1])
        with c_old:
            old_p = st.text_input("Old Password", type="password")
        with c_new:
            new_p = st.text_input("New Password", type="password")
        with c_btn:
            st.markdown("<br>", unsafe_allow_html=True)
            pwd_submit = st.form_submit_button("Update")
        if pwd_submit:
            with get_db_connection() as conn:
                db_pwd = conn.execute("SELECT password FROM deo_users WHERE username = ?", (current_user,)).fetchone()[0]
                if db_pwd == old_p:
                    conn.execute("UPDATE deo_users SET password = ? WHERE username = ?", (new_p, current_user))
                    conn.commit()
                    st.success("Password updated successfully!")
                else:
                    st.error("Incorrect old password.")

st.divider()


# =========================================================
# 5. TASKS DASHBOARD
# =========================================================

if menu == "Tasks Dashboard":
    st.title("📋 NIB DEO Daily Operations Dashboard")
    st.markdown(f"View and monitor all operational reports & tasks for **{selected_division}** Division.")

    with get_db_connection() as conn:
        df_tasks = pd.read_sql_query(
            """
            SELECT id, task_title, task_description, assigned_to, task_date, metric_category,
                   requested_by, way_of_sent, file_path, priority, status,
                   COALESCE(otp_code, '') AS otp_code,
                   COALESCE(otp_verified, 0) AS otp_verified,
                   COALESCE(taken_by, '') AS taken_by
            FROM deo_tasks
            ORDER BY task_date DESC, id DESC
            """,
            conn,
        )

    if not df_tasks.empty:
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            selected_member = st.selectbox("Filter by Team Member", ["All"] + TEAM_MEMBERS)
        with col2:
            selected_category = st.selectbox("Filter by Category", ["All"] + METRIC_CATEGORIES)
        with col3:
            selected_status = st.selectbox("Filter by Status", ["All"] + STATUS_OPTIONS)
        with col4:
            selected_priority = st.selectbox("Filter by Priority", ["All"] + PRIORITY_LEVELS)

        filtered_df = df_tasks.copy()
        if selected_member != "All":
            filtered_df = filtered_df[filtered_df["assigned_to"] == selected_member]
        if selected_category != "All":
            filtered_df = filtered_df[filtered_df["metric_category"] == selected_category]
        if selected_status != "All":
            filtered_df = filtered_df[filtered_df["status"] == selected_status]
        if selected_priority != "All":
            filtered_df = filtered_df[filtered_df["priority"] == selected_priority]

        st.markdown(f"### Total Reports Displayed: {len(filtered_df)}")

        st.dataframe(
            filtered_df.drop(columns=["file_path"]),
            column_config={
                "id": "ID",
                "task_title": "Task / Report Title",
                "task_description": "Description",
                "assigned_to": "Assigned To",
                "task_date": "Date",
                "metric_category": "Category",
                "requested_by": "Requested By / Dept",
                "way_of_sent": "Sent Via",
                "priority": "Priority",
                "status": "Status",
                "otp_code": "Task OTP",
                "otp_verified": "OTP Verified",
                "taken_by": "Taken By",
            },
            hide_index=True,
            use_container_width=True,
        )

        csv_data = filtered_df.drop(columns=["file_path"]).to_csv(index=False).encode("utf-8")
        st.download_button(
            label="📥 Download Filtered Reports (CSV)",
            data=csv_data,
            file_name=f"deo_reports_{datetime.date.today()}.csv",
            mime="text/csv",
        )

        st.divider()
        col_m1, col_m2, col_m3 = st.columns(3)
        col_m1.metric("Total Reports", len(df_tasks))
        col_m2.metric("Completed", len(df_tasks[df_tasks["status"] == "Completed"]))
        col_m3.metric("In Progress", len(df_tasks[df_tasks["status"] == "In Progress"]))
    else:
        st.info("No reports or tasks recorded yet in this environment.")


# =========================================================
# 6. NOTIFICATION INBOX & OTP TASK TAKING
# =========================================================

elif menu == "Notification Inbox":
    st.title("📥 DEO Notification Inbox")
    st.markdown(f"Operational alerts, assignment OTPs, and task updates for **{current_user}** under **{selected_division}** Division.")

    if selected_division != "DEO":
        st.warning(f"Notifications are active only when DEO is selected. Current division: {selected_division}.")
    else:
        col_f1, col_f2, col_f3 = st.columns([2, 2, 2])
        with col_f1:
            inbox_filter = st.selectbox("Show", ["Unread Only", "All Notifications"])
        with col_f2:
            recipient_scope = st.selectbox("Recipient Scope", [current_user, "All DEO Team"]) if is_admin else current_user
        with col_f3:
            if st.button("✅ Mark All as Read"):
                with get_db_connection() as conn:
                    if is_admin and recipient_scope == "All DEO Team":
                        conn.execute("UPDATE deo_notifications SET is_read = 1 WHERE division = 'DEO'")
                    else:
                        conn.execute(
                            "UPDATE deo_notifications SET is_read = 1 WHERE recipient = ? AND division = 'DEO'",
                            (current_user,),
                        )
                    conn.commit()
                st.success("All notifications marked as read.")
                st.rerun()

        query = (
            "SELECT notif_id, task_id, recipient, sender, task_title, message, "
            "COALESCE(otp_code, '') AS otp_code, is_read, created_at "
            "FROM deo_notifications WHERE division = 'DEO'"
        )
        params = []

        if not (is_admin and recipient_scope == "All DEO Team"):
            query += " AND recipient = ?"
            params.append(current_user)

        if inbox_filter == "Unread Only":
            query += " AND is_read = 0"

        query += " ORDER BY notif_id DESC"

        with get_db_connection() as conn:
            notif_df = pd.read_sql_query(query, conn, params=params)

        if not notif_df.empty:
            for _, row in notif_df.iterrows():
                status_badge = "🔵 Unread" if row["is_read"] == 0 else "⚪ Read"
                with st.container(border=True):
                    c1, c2 = st.columns([5, 1])
                    with c1:
                        st.markdown(
                            f"**{status_badge}** — **{row['task_title'] or 'Operational Alert'}** "
                            f"*(To: {row['recipient']} | From: {row['sender']} | {row['created_at']})*"
                        )
                        st.write(row["message"])
                        if row["otp_code"]:
                            st.caption(f"🔐 Assignment OTP: `{row['otp_code']}`")
                    with c2:
                        if row["is_read"] == 0 and st.button("Mark Read", key=f"read_{row['notif_id']}"):
                            with get_db_connection() as conn:
                                conn.execute(
                                    "UPDATE deo_notifications SET is_read = 1 WHERE notif_id = ?",
                                    (int(row["notif_id"]),),
                                )
                                conn.commit()
                            st.rerun()

                    task_row = None
                    with get_db_connection() as conn:
                        if pd.notna(row["task_id"]):
                            task_row = conn.execute(
                                """
                                SELECT id, task_title, task_description, assigned_to, task_date,
                                       metric_category, requested_by, way_of_sent, script_content,
                                       file_path, priority, status, created_at,
                                       COALESCE(otp_code, ''), COALESCE(otp_verified, 0), COALESCE(taken_by, '')
                                FROM deo_tasks WHERE id = ?
                                """,
                                (int(row["task_id"]),),
                            ).fetchone()
                        if task_row is None and row["task_title"]:
                            task_row = conn.execute(
                                """
                                SELECT id, task_title, task_description, assigned_to, task_date,
                                       metric_category, requested_by, way_of_sent, script_content,
                                       file_path, priority, status, created_at,
                                       COALESCE(otp_code, ''), COALESCE(otp_verified, 0), COALESCE(taken_by, '')
                                FROM deo_tasks WHERE task_title = ? ORDER BY id DESC LIMIT 1
                                """,
                                (row["task_title"],),
                            ).fetchone()

                    if task_row:
                        active_otp = (task_row[13] or row["otp_code"] or "").strip()
                        is_verified = int(task_row[14]) == 1
                        taken_by_user = (task_row[15] or "").strip()

                        with st.expander(f"📄 View Full Task Details & Take Task (Task ID: {task_row[0]})"):
                            d1, d2, d3 = st.columns(3)
                            d1.markdown(f"**Title:** {task_row[1]}")
                            d1.markdown(f"**Assigned To:** {task_row[3]}")
                            d1.markdown(f"**Task Date:** {task_row[4]}")
                            d2.markdown(f"**Category:** {task_row[5]}")
                            d2.markdown(f"**Requested By:** {task_row[6] or '—'}")
                            d2.markdown(f"**Sent Via:** {task_row[7] or '—'}")
                            d3.markdown(f"**Priority:** {task_row[10]}")
                            d3.markdown(f"**Status:** {task_row[11]}")
                            d3.markdown(f"**Created At:** {task_row[12]}")

                            st.markdown("**Description / Notes:**")
                            st.write(task_row[2] if task_row[2] else "_No description provided._")

                            if active_otp:
                                if is_verified:
                                    st.success(f"🔐 Task OTP `{active_otp}` verified — Taken by **{taken_by_user or task_row[3]}**.")
                                else:
                                    st.info(f"🔐 Same OTP for Taking Task: `{active_otp}`")
                                    otp_col, btn_col = st.columns([2, 2])
                                    with otp_col:
                                        entered_otp_val = st.text_input(
                                            "Enter Task OTP to Take Task",
                                            value=active_otp,
                                            max_chars=6,
                                            key=f"otp_input_{row['notif_id']}_{task_row[0]}",
                                        )
                                    with btn_col:
                                        st.markdown("<br>", unsafe_allow_html=True)
                                        if st.button(
                                            "✋ Take Task with OTP",
                                            key=f"take_task_btn_{row['notif_id']}_{task_row[0]}",
                                            use_container_width=True,
                                        ):
                                            ok_take, msg_take = take_task_with_otp(
                                                task_id=int(task_row[0]),
                                                taker_user=current_user,
                                                entered_otp=entered_otp_val,
                                                division=selected_division,
                                            )
                                            if ok_take:
                                                st.success(msg_take)
                                                st.rerun()
                                            else:
                                                st.error(msg_take)

                            if task_row[8]:
                                st.markdown("**Script / Code Snippet:**")
                                st.code(task_row[8])

                            attached = task_row[9]
                            if attached and os.path.exists(attached):
                                with open(attached, "rb") as f_down:
                                    st.download_button(
                                        label=f"⬇️ Download Attachment ({os.path.basename(attached)})",
                                        data=f_down,
                                        file_name=os.path.basename(attached),
                                        mime="application/octet-stream",
                                        key=f"notif_dl_{row['notif_id']}_{task_row[0]}",
                                    )
                    else:
                        st.caption("Linked task record not found (it may have been deleted).")
        else:
            st.info("No notifications match the selected filter.")


# =========================================================
# 7. CREATE NEW TASK / REPORT
# =========================================================

elif menu == "Create New Task":
    st.title("➕ Add New Operational Report / Task")
    st.markdown(
        f"Add a new report or task under **{selected_division}** Division with metric categorization, requester details, OTP email dispatch, and file attachments."
    )

    task_title = st.text_input("Task / Report Title (e.g., Daily Oracle Data Pump Export)")
    task_description = st.text_area("Detailed Notes / Execution Steps")

    col1, col2 = st.columns(2)
    with col1:
        assigned_to = st.selectbox(
            "Assigned To / Author",
            TEAM_MEMBERS,
            index=TEAM_MEMBERS.index(current_user) if current_user in TEAM_MEMBERS else 0,
        )
        metric_category = st.selectbox("Metric Category", METRIC_CATEGORIES)
        requested_by = st.text_input("Requested By / Department (e.g., Risk Management)")
        task_date = st.date_input("Task Date", value=datetime.date.today())
    with col2:
        priority = st.selectbox("Priority Level", PRIORITY_LEVELS)
        status = st.selectbox("Initial Status", STATUS_OPTIONS)

        selected_way = st.selectbox("Share / Send Via", WAY_OF_SENT_OPTIONS)
        way_of_sent = selected_way
        if selected_way == "Other (Specify)":
            custom_way = st.text_input("Specify Other Channel")
            if custom_way.strip():
                way_of_sent = custom_way.strip()

    send_assignment_otp = st.checkbox(
        "🔐 Send OTP via Email on Assignment (and use same OTP to take task)",
        value=True,
    )
    if send_assignment_otp:
        preview_targets = [e for e in [get_user_email(assigned_to), get_user_email(current_user)] if e]
        st.caption(f"OTP email target(s): {', '.join(preview_targets) if preview_targets else 'No email configured yet'}")

    st.markdown("---")
    script_content = st.text_area("Paste Script / Code Snippet / Report Summary")

    st.markdown("---")
    st.subheader("📁 Upload Report Document or Script (.sql, .py, .pdf, .docx, .txt, .xlsx)")
    uploaded_file = st.file_uploader("Choose a file to attach", type=["sql", "py", "sh", "txt", "pdf", "docx", "csv", "xlsx"])

    if st.button("Save Report & Attachments"):
        if not task_title.strip():
            st.error("Report title cannot be empty.")
        else:
            saved_file_path = save_uploaded_attachment(uploaded_file) if uploaded_file is not None else ""
            generated_otp = generate_otp_code() if send_assignment_otp else ""

            with get_db_connection() as conn:
                cur = conn.execute(
                    """
                    INSERT INTO deo_tasks (
                        task_title, task_description, assigned_to, task_date, metric_category,
                        requested_by, way_of_sent, script_content, file_path, priority, status,
                        otp_code, otp_verified
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
                    """,
                    (
                        task_title.strip(),
                        task_description,
                        assigned_to,
                        str(task_date),
                        metric_category,
                        requested_by.strip(),
                        way_of_sent,
                        script_content,
                        saved_file_path,
                        priority,
                        status,
                        generated_otp,
                    ),
                )
                created_task_id = cur.lastrowid
                conn.commit()

            otp_used, email_notes = create_notification(
                recipient=assigned_to,
                sender=current_user,
                division=selected_division,
                task_title=task_title.strip(),
                message=f"New {metric_category} report/task ({priority}, {status}) logged by {current_user} for {task_date}. OTP: {generated_otp or 'N/A'}.",
                task_id=created_task_id,
                otp_code=generated_otp,
                requested_by=requested_by.strip(),
                send_email=send_assignment_otp,
            )
            st.success(f"Report '{task_title}' successfully created and shared under {selected_division}!")
            if otp_used:
                st.info(f"🔐 Task & Take-Task OTP: `{otp_used}`")
            for note in email_notes:
                if "emailed to" in note:
                    st.success(note)
                else:
                    st.warning(note)


# =========================================================
# 8. MANAGE & UPDATE TASKS
# =========================================================

elif menu == "Manage & Update Tasks":
    st.title("✏️ Update Reports & View Attachments")
    st.markdown("Modify operational reports, verify/take tasks with OTP, view details, download attached files, or delete your own reports.")

    with get_db_connection() as conn:
        df_tasks = pd.read_sql_query(
            "SELECT id, task_title, assigned_to, metric_category, status, COALESCE(otp_code, '') AS otp_code FROM deo_tasks ORDER BY id DESC",
            conn,
        )

    if not df_tasks.empty:
        task_options = {
            f"ID {row['id']}: {row['task_title']} ({row['assigned_to']} | {row['metric_category']} [{row['status']}])": row["id"]
            for _, row in df_tasks.iterrows()
        }

        selected_task_label = st.selectbox("Select Report to Update", list(task_options.keys()))
        selected_id = task_options[selected_task_label]

        with get_db_connection() as conn:
            task_row = conn.execute(
                """
                SELECT task_title, task_description, assigned_to, task_date, metric_category,
                       requested_by, way_of_sent, script_content, file_path, priority, status,
                       COALESCE(otp_code, ''), COALESCE(otp_verified, 0), COALESCE(taken_by, '')
                FROM deo_tasks WHERE id = ?
                """,
                (selected_id,),
            ).fetchone()

        if task_row:
            report_owner = task_row[2]
            existing_otp = (task_row[11] or "").strip()
            is_verified = int(task_row[12]) == 1
            taken_by_user = (task_row[13] or "").strip()
            can_delete_this = is_admin or (report_owner == current_user)

            with st.form("update_task_form"):
                st.subheader(f"Editing Report ID: {selected_id}")
                new_title = st.text_input("Task Title", value=task_row[0])
                new_desc = st.text_area("Description", value=task_row[1] or "")

                col1, col2 = st.columns(2)
                with col1:
                    new_assignee = st.selectbox(
                        "Assigned To",
                        TEAM_MEMBERS,
                        index=TEAM_MEMBERS.index(report_owner) if report_owner in TEAM_MEMBERS else 0,
                    )
                    new_category = st.selectbox(
                        "Metric Category",
                        METRIC_CATEGORIES,
                        index=METRIC_CATEGORIES.index(task_row[4]) if task_row[4] in METRIC_CATEGORIES else 0,
                    )
                    new_requested_by = st.text_input("Requested By / Department", value=task_row[5] or "")
                    new_date = st.date_input("Task Date", value=datetime.datetime.strptime(task_row[3], "%Y-%m-%d").date())
                with col2:
                    new_priority = st.selectbox(
                        "Priority",
                        PRIORITY_LEVELS,
                        index=PRIORITY_LEVELS.index(task_row[9]) if task_row[9] in PRIORITY_LEVELS else 0,
                    )
                    new_status = st.selectbox(
                        "Status",
                        STATUS_OPTIONS,
                        index=STATUS_OPTIONS.index(task_row[10]) if task_row[10] in STATUS_OPTIONS else 0,
                    )

                    existing_way = task_row[6]
                    default_way_idx = WAY_OF_SENT_OPTIONS.index(existing_way) if existing_way in WAY_OF_SENT_OPTIONS else 3
                    new_way_select = st.selectbox("Way of Sent / Share", WAY_OF_SENT_OPTIONS, index=default_way_idx)
                    new_way_of_sent = new_way_select
                    if new_way_select == "Other (Specify)":
                        custom_w = st.text_input(
                            "Specify Other Channel",
                            value=existing_way if existing_way not in WAY_OF_SENT_OPTIONS else "",
                        )
                        if custom_w.strip():
                            new_way_of_sent = custom_w.strip()

                send_otp_on_update = st.checkbox(
                    "🔐 Send/Re-send OTP via Email on Update",
                    value=(new_assignee != report_owner),
                )

                st.markdown("---")
                st.subheader("Attached Script / Code Snippet")
                new_script = st.text_area("Modify Script", value=task_row[7] or "")
                current_file_path = task_row[8]

                update_btn = st.form_submit_button("Update Report Details")
                delete_btn = st.form_submit_button("🗑️ Delete Report") if can_delete_this else False

                if update_btn:
                    updated_otp = existing_otp or (generate_otp_code() if send_otp_on_update else "")

                    with get_db_connection() as conn:
                        conn.execute(
                            """
                            UPDATE deo_tasks
                            SET task_title = ?, task_description = ?, assigned_to = ?, task_date = ?,
                                metric_category = ?, requested_by = ?, way_of_sent = ?, script_content = ?,
                                priority = ?, status = ?, otp_code = ?
                            WHERE id = ?
                            """,
                            (
                                new_title,
                                new_desc,
                                new_assignee,
                                str(new_date),
                                new_category,
                                new_requested_by,
                                new_way_of_sent,
                                new_script,
                                new_priority,
                                new_status,
                                updated_otp,
                                selected_id,
                            ),
                        )
                        conn.commit()

                    _, email_notes = create_notification(
                        recipient=new_assignee,
                        sender=current_user,
                        division=selected_division,
                        task_title=new_title.strip(),
                        message=f"Report ID {selected_id} updated by {current_user} — Status: {new_status}, Priority: {new_priority}. OTP: {updated_otp or 'N/A'}.",
                        task_id=selected_id,
                        otp_code=updated_otp,
                        requested_by=new_requested_by.strip(),
                        send_email=bool(send_otp_on_update and updated_otp),
                    )
                    st.success("Report details successfully updated!")
                    for note in email_notes:
                        if "emailed to" in note:
                            st.success(note)
                        else:
                            st.warning(note)
                    st.rerun()

                if delete_btn and can_delete_this:
                    if task_row[8] and os.path.exists(task_row[8]):
                        try:
                            os.remove(task_row[8])
                        except Exception:
                            pass
                    with get_db_connection() as conn:
                        conn.execute("DELETE FROM deo_tasks WHERE id = ?", (selected_id,))
                        conn.commit()
                    st.success("Report successfully deleted!")
                    st.rerun()

            if existing_otp:
                st.markdown("---")
                st.subheader("🔐 OTP Task Verification & Take Task")
                if is_verified:
                    st.success(f"OTP `{existing_otp}` verified — Taken by **{taken_by_user or report_owner}**.")
                else:
                    st.info(f"Task OTP: `{existing_otp}`")
                    otp_c1, otp_c2 = st.columns([2, 2])
                    with otp_c1:
                        manage_otp_input = st.text_input(
                            "Confirm OTP to Take Task",
                            value=existing_otp,
                            max_chars=6,
                            key=f"manage_otp_{selected_id}",
                        )
                    with otp_c2:
                        st.markdown("<br>", unsafe_allow_html=True)
                        if st.button("✋ Take Task with OTP", key=f"manage_take_{selected_id}", use_container_width=True):
                            ok_take, msg_take = take_task_with_otp(
                                task_id=selected_id,
                                taker_user=current_user,
                                entered_otp=manage_otp_input,
                                division=selected_division,
                            )
                            if ok_take:
                                st.success(msg_take)
                                st.rerun()
                            else:
                                st.error(msg_take)

            if not can_delete_this:
                st.info("ℹ️ You can only delete reports created by you. (Admin can delete any report).")

            if current_file_path and os.path.exists(current_file_path):
                st.info(f"📎 Attached File: `{os.path.basename(current_file_path)}`")
                with open(current_file_path, "rb") as file_to_down:
                    st.download_button(
                        label="⬇️ Download Attached File",
                        data=file_to_down,
                        file_name=os.path.basename(current_file_path),
                        mime="application/octet-stream",
                    )
            else:
                st.write("No physical file attached to this report.")

            new_uploaded_file = st.file_uploader(
                "Replace or Add File for this Report",
                type=["sql", "py", "sh", "txt", "pdf", "docx", "csv", "xlsx"],
                key=f"replace_{selected_id}",
            )
            if new_uploaded_file is not None and st.button("Save Uploaded File"):
                target_path = save_uploaded_attachment(new_uploaded_file)
                with get_db_connection() as conn:
                    conn.execute("UPDATE deo_tasks SET file_path = ? WHERE id = ?", (target_path, selected_id))
                    conn.commit()
                st.success("File attached successfully!")
                st.rerun()
    else:
        st.info("No reports available to manage.")


# =========================================================
# 9. METRICS & AGGREGATED SUMMARY
# =========================================================

elif menu == "Metrics & Aggregated Summary":
    st.title("📊 NIB DEO Metrics & Aggregated Summary")
    st.markdown("Analyze team-wide operational output by Category, Daily, Weekly, and Monthly aggregates.")

    with get_db_connection() as conn:
        summary_df = pd.read_sql_query(
            """
            SELECT
                metric_category AS Category,
                assigned_to AS Team_Member,
                requested_by AS Requested_By,
                way_of_sent AS Sent_Via,
                task_date AS Date,
                strftime('%Y', task_date) AS Year,
                strftime('%Y-%m', task_date) AS Year_Month,
                strftime('%Y-%W', task_date) AS Year_Week,
                COUNT(id) AS Total_Tasks
            FROM deo_tasks
            GROUP BY metric_category, assigned_to, requested_by, way_of_sent, task_date
            """,
            conn,
        )

    if not summary_df.empty:
        st.subheader("🔍 Summary Filters")
        f_col1, f_col2, f_col3 = st.columns(3)

        all_years = ["All"] + sorted(summary_df["Year"].dropna().unique().tolist(), reverse=True)
        with f_col1:
            selected_year = st.selectbox("Filter by Year", all_years)

        filtered_summary = summary_df.copy()
        if selected_year != "All":
            filtered_summary = filtered_summary[filtered_summary["Year"] == selected_year]

        all_months = ["All"] + sorted(filtered_summary["Year_Month"].dropna().unique().tolist(), reverse=True)
        with f_col2:
            selected_month = st.selectbox("Filter by Month", all_months)
        if selected_month != "All":
            filtered_summary = filtered_summary[filtered_summary["Year_Month"] == selected_month]

        all_weeks = ["All"] + sorted(filtered_summary["Year_Week"].dropna().unique().tolist(), reverse=True)
        with f_col3:
            selected_week = st.selectbox("Filter by Week", all_weeks)
        if selected_week != "All":
            filtered_summary = filtered_summary[filtered_summary["Year_Week"] == selected_week]

        tab_daily, tab_weekly, tab_monthly, tab_category = st.tabs(
            [
                "📅 Daily Aggregate",
                "📈 Weekly Aggregate",
                "🗓️ Monthly Aggregate",
                "🏷️ By Category Aggregate",
            ]
        )

        with tab_daily:
            st.subheader("Daily Report Breakdown")
            daily_agg = (
                filtered_summary.groupby(["Date", "Category", "Team_Member", "Requested_By", "Sent_Via"])["Total_Tasks"]
                .sum()
                .reset_index()
            )
            st.dataframe(daily_agg, use_container_width=True, hide_index=True)
            st.download_button(
                "📥 Download Daily Summary (CSV)",
                daily_agg.to_csv(index=False).encode("utf-8"),
                "daily_summary.csv",
                "text/csv",
            )

        with tab_weekly:
            st.subheader("Weekly Report Summary (ISO Week Date Range: Mon–Sun)")
            weekly_agg = filtered_summary.groupby(["Year_Week", "Category"])["Total_Tasks"].sum().reset_index()
            if not weekly_agg.empty:
                weekly_agg["ISO Week Date Range (Mon–Sun)"] = weekly_agg["Year_Week"].apply(year_week_to_iso_range)
                weekly_display = weekly_agg[["ISO Week Date Range (Mon–Sun)", "Category", "Total_Tasks"]]
                st.dataframe(weekly_display, use_container_width=True, hide_index=True)
                chart_data_w = weekly_agg.pivot(index="ISO Week Date Range (Mon–Sun)", columns="Category", values="Total_Tasks").fillna(0)
                st.bar_chart(chart_data_w)
            else:
                st.dataframe(weekly_agg, use_container_width=True, hide_index=True)

        with tab_monthly:
            st.subheader("Monthly Report Summary (Year-Month)")
            monthly_agg = filtered_summary.groupby(["Year_Month", "Category"])["Total_Tasks"].sum().reset_index()
            st.dataframe(monthly_agg, use_container_width=True, hide_index=True)
            if not monthly_agg.empty:
                chart_data_m = monthly_agg.pivot(index="Year_Month", columns="Category", values="Total_Tasks").fillna(0)
                st.bar_chart(chart_data_m)

        with tab_category:
            st.subheader("Total Aggregated Output per Category")
            cat_agg = (
                filtered_summary.groupby("Category")["Total_Tasks"]
                .sum()
                .reset_index()
                .sort_values("Total_Tasks", ascending=False)
            )
            st.dataframe(cat_agg, use_container_width=True, hide_index=True)
            if not cat_agg.empty:
                st.bar_chart(cat_agg.set_index("Category")["Total_Tasks"])
    else:
        st.info("No report data available yet to generate summary aggregates.")


# =========================================================
# 10. DAILY SHIFT LOGS
# =========================================================

elif menu == "Daily Shift Logs":
    st.title("📝 Daily Shift Logs & Notes")
    st.markdown("Record and view shift notes or operational updates across the team.")

    with st.form("log_form"):
        author = st.selectbox(
            "Logged By",
            TEAM_MEMBERS,
            index=TEAM_MEMBERS.index(current_user) if current_user in TEAM_MEMBERS else 0,
        )
        log_content = st.text_area("Shift Notes / Execution Log")
        log_submitted = st.form_submit_button("Save Log Entry")

        if log_submitted and log_content.strip():
            with get_db_connection() as conn:
                conn.execute(
                    "INSERT INTO deo_logs (team_member, log_content) VALUES (?, ?)",
                    (author, log_content),
                )
                conn.commit()
            st.success("Log entry saved successfully!")

    st.divider()
    st.subheader("Team Shift Logs")
    with get_db_connection() as conn:
        logs_df = pd.read_sql_query("SELECT team_member, log_content, log_date FROM deo_logs ORDER BY log_id DESC", conn)

    if not logs_df.empty:
        st.dataframe(logs_df, use_container_width=True, hide_index=True)
        st.download_button(
            "📥 Download Shift Logs (CSV)",
            logs_df.to_csv(index=False).encode("utf-8"),
            "shift_logs.csv",
            "text/csv",
        )
    else:
        st.info("No shift logs recorded yet.")


# =========================================================
# 11. CREATE NEW USER & MANAGE ACCOUNTS (ADMIN ONLY)
# =========================================================

elif menu == "Create New User" and is_admin:
    st.title("👤 Create New User & Manage Accounts")
    st.markdown(
        "Add new members to the operations team, assign roles and divisions, reset passwords, or update account status."
    )

    with get_db_connection() as conn:
        _ensure_column(conn, "deo_users", "email", "TEXT DEFAULT ''")
        _ensure_column(conn, "deo_users", "division", "TEXT DEFAULT 'DEO'")
        _ensure_column(conn, "deo_users", "is_active", "INTEGER DEFAULT 1")

    st.subheader("➕ Create New User Account")
    with st.form("create_user_form", clear_on_submit=True):
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            new_username = st.text_input("Username / Full Name (e.g., Samuel T.)")
        with c2:
            new_email = st.text_input("Email Address (e.g., user@nibbank.com.et)")
        with c3:
            new_role = st.selectbox("Assign Role", ["Standard User", "Administrator"])
        with c4:
            new_division = st.selectbox("Assign Division", DEPARTMENT_DIVISIONS, index=0)

        p1, p2, p3 = st.columns([2, 2, 1])
        with p1:
            new_password = st.text_input("Initial Password", type="password")
        with p2:
            confirm_password = st.text_input("Confirm Password", type="password")
        with p3:
            new_active = st.checkbox("Active Account", value=True)

        create_submitted = st.form_submit_button("Create User Account")

        if create_submitted:
            clean_user = new_username.strip()
            clean_email = new_email.strip()
            if not clean_user:
                st.error("Username cannot be empty.")
            elif len(new_password) < 4:
                st.error("Password must be at least 4 characters long.")
            elif new_password != confirm_password:
                st.error("Passwords do not match.")
            else:
                try:
                    with get_db_connection() as conn:
                        conn.execute(
                            """
                            INSERT INTO deo_users (username, password, email, role, division, is_active)
                            VALUES (?, ?, ?, ?, ?, ?)
                            """,
                            (clean_user, new_password, clean_email, new_role, new_division, 1 if new_active else 0),
                        )
                        conn.commit()
                    st.success(
                        f"User account '{clean_user}' created with role '{new_role}' in division '{new_division}'."
                    )
                    st.rerun()
                except sqlite3.IntegrityError:
                    st.error(f"User '{clean_user}' already exists.")

    st.divider()

    st.subheader("📋 Existing System Users")
    with get_db_connection() as conn:
        users_df = pd.read_sql_query(
            """
            SELECT
                username AS Username,
                COALESCE(email, '') AS Email,
                role AS Role,
                COALESCE(division, 'DEO') AS Division,
                CASE WHEN COALESCE(is_active, 1) = 1 THEN 'Active' ELSE 'Inactive' END AS Status
            FROM deo_users
            ORDER BY username
            """,
            conn,
        )

    if not users_df.empty:
        st.dataframe(users_df, use_container_width=True, hide_index=True)
        st.divider()

        st.subheader("⚙️ Edit User Email, Role, Division, Status, or Password")
        all_usernames = users_df["Username"].tolist()
        target_user = st.selectbox("Select User to Manage", all_usernames, key="manage_user_select")

        with get_db_connection() as conn:
            u_row = conn.execute(
                "SELECT username, role, COALESCE(division, 'DEO'), COALESCE(is_active, 1), COALESCE(email, '') FROM deo_users WHERE username = ?",
                (target_user,),
            ).fetchone()

        if u_row:
            curr_role = u_row[1] if u_row[1] in ["Standard User", "Administrator"] else "Standard User"
            curr_div = u_row[2] if u_row[2] in DEPARTMENT_DIVISIONS else "DEO"
            curr_active = bool(u_row[3])
            curr_email = u_row[4] or TEAM_EMAILS.get(target_user, "")

            col_left, col_right = st.columns(2)

            with col_left:
                with st.form("edit_user_meta_form"):
                    st.markdown(f"**Account Settings: {target_user}**")
                    upd_email = st.text_input("Email Address", value=curr_email)
                    upd_role = st.selectbox(
                        "Role",
                        ["Standard User", "Administrator"],
                        index=0 if curr_role == "Standard User" else 1,
                    )
                    upd_div = st.selectbox(
                        "Division",
                        DEPARTMENT_DIVISIONS,
                        index=DEPARTMENT_DIVISIONS.index(curr_div),
                    )
                    upd_active = st.checkbox("Account Active", value=curr_active)
                    save_meta_btn = st.form_submit_button("Save Email, Role & Account Status")

                    if save_meta_btn:
                        if target_user == current_user and not upd_active:
                            st.error("You cannot deactivate your own active session account.")
                        else:
                            with get_db_connection() as conn:
                                conn.execute(
                                    """
                                    UPDATE deo_users
                                    SET email = ?, role = ?, division = ?, is_active = ?
                                    WHERE username = ?
                                    """,
                                    (upd_email.strip(), upd_role, upd_div, 1 if upd_active else 0, target_user),
                                )
                                conn.commit()
                            st.success(f"Updated settings for '{target_user}'.")
                            st.rerun()

            with col_right:
                with st.form("reset_user_pwd_form"):
                    st.markdown(f"**Reset Password: {target_user}**")
                    reset_pwd = st.text_input("New Password", type="password", key="admin_reset_pwd")
                    confirm_reset_pwd = st.text_input("Confirm New Password", type="password", key="admin_confirm_pwd")
                    reset_pwd_btn = st.form_submit_button("Reset Password")

                    if reset_pwd_btn:
                        if len(reset_pwd) < 4:
                            st.error("New password must be at least 4 characters long.")
                        elif reset_pwd != confirm_reset_pwd:
                            st.error("Passwords do not match.")
                        else:
                            with get_db_connection() as conn:
                                conn.execute("UPDATE deo_users SET password = ? WHERE username = ?", (reset_pwd, target_user))
                                conn.commit()
                            st.success(f"Password reset for '{target_user}'.")
