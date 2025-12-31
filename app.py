import streamlit as st
import pandas as pd
from datetime import date
import firebase_admin
from firebase_admin import credentials, firestore
from reportlab.platypus import SimpleDocTemplate, Paragraph
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.pagesizes import A4
import io

# ---------------- PAGE CONFIG ----------------
st.set_page_config(
    page_title="Smart Fat Loss Tracker",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# ---------------- STYLES ----------------
st.markdown("""
<style>
body { background-color: #f6f8fb; }
.card {
    background: white;
    padding: 20px;
    border-radius: 16px;
    box-shadow: 0px 8px 24px rgba(0,0,0,0.06);
    margin-bottom: 16px;
}
.metric { font-size: 28px; font-weight: 800; }
.sub { color: #6b7280; font-size: 14px; }
.good { color: #16a34a; font-weight: 700; }
.warn { color: #f59e0b; font-weight: 700; }
.bad  { color: #dc2626; font-weight: 700; }
.title { font-size: 36px; font-weight: 900; }
</style>
""", unsafe_allow_html=True)

# ---------------- CONFIG ----------------
CAL_TARGET = 1600
PROTEIN_TARGET = 110
GOAL_WEIGHT = 80

# ---------------- FIREBASE INIT (SECRETS) ----------------
if not firebase_admin._apps:
    cred = credentials.Certificate(dict(st.secrets["firebase"]))
    firebase_admin.initialize_app(cred)

db = firestore.client()

# ---------------- GOOGLE LOGIN ----------------
st.markdown("<div class='title'>🔥 Smart Fat Loss Tracker</div>", unsafe_allow_html=True)
st.markdown("<div class='sub'>Calories • Protein • Burnout • Weight • Weekly Coach Report</div>", unsafe_allow_html=True)
st.divider()

user = st.experimental_user
if not user or not user.email:
    st.warning("Please sign in with Google to continue.")
    st.stop()

user_email = user.email
user_ref = db.collection("users").document(user_email)

st.success(f"Logged in as {user_email}")

# ---------------- FOOD DATABASE ----------------
food_db = {
    "Egg (1)": (70, 6, 1),
    "Chicken Breast 100g": (165, 31, 0),
    "Rice Cooked 100g": (130, 2.7, 28),
    "Chapati (1)": (120, 4, 18),
    "Oats 50g": (190, 7, 33),
    "Milk 200ml": (100, 6, 10),
    "Curd 100g": (60, 4, 4),
    "Soy Chunks 50g": (170, 25, 15),
    "Chickpeas 100g": (160, 9, 27),
    "Sprouts 100g": (80, 7, 13),
    "Dal 1 bowl": (140, 8, 20),
    "Vegetables 1 bowl": (50, 3, 10)
}

# ---------------- DATE ----------------
selected_date = st.date_input("📅 Select Date", date.today())

# ---------------- MEAL CARD ----------------
def meal_card(icon, title, key):
    st.markdown("<div class='card'>", unsafe_allow_html=True)
    st.markdown(f"### {icon} {title}")
    food = st.selectbox("Food", food_db.keys(), key=key)
    qty = st.number_input("Quantity", 0.0, 5.0, 1.0, 0.5, key=key+"q")
    cal, pro, carb = food_db[food]
    cal *= qty
    pro *= qty
    carb *= qty
    st.markdown(f"<div class='sub'>🔥 {int(cal)} kcal | 💪 {int(pro)} g | 🍞 {int(carb)} g</div>", unsafe_allow_html=True)
    st.markdown("</div>", unsafe_allow_html=True)
    return cal, pro, carb

c1, c2, c3 = st.columns(3)
with c1: b = meal_card("🍳", "Breakfast", "b")
with c2: l = meal_card("🍛", "Lunch", "l")
with c3: d = meal_card("🌙", "Dinner", "d")

total_cal = b[0] + l[0] + d[0]
total_pro = b[1] + l[1] + d[1]

burned = st.number_input("🔥 Calories Burned (steps / gym)", 0, 3000, 0)
weight = st.number_input("⚖️ Morning Weight (kg)", 60.0, 150.0, 95.0, 0.1)

net = total_cal - burned

# ---------------- SUMMARY ----------------
st.divider()
s1, s2, s3, s4 = st.columns(4)

def summary(label, value):
    st.markdown(
        f"<div class='card'><div class='metric'>{value}</div><div class='sub'>{label}</div></div>",
        unsafe_allow_html=True
    )

with s1: summary("Calories", f"{int(total_cal)} / {CAL_TARGET}")
with s2: summary("Protein", f"{int(total_pro)} g")
with s3: summary("Burned", f"{burned} kcal")
with s4: summary("Weight", f"{weight} kg")

# ---------------- VERDICT ----------------
st.divider()
st.markdown("### 🧠 Coach Verdict")

if net <= CAL_TARGET and total_pro >= PROTEIN_TARGET:
    verdict = "Perfect Day"
    st.markdown("<div class='card good'>✅ Perfect Day – Burnout sufficient</div>", unsafe_allow_html=True)
elif net > CAL_TARGET:
    verdict = "Burn More Calories"
    st.markdown(f"<div class='card bad'>🔥 Burn {int(net - CAL_TARGET)} kcal more today</div>", unsafe_allow_html=True)
else:
    verdict = "Increase Protein"
    st.markdown("<div class='card warn'>⚠️ Increase protein intake</div>", unsafe_allow_html=True)

# ---------------- SAVE DAY ----------------
if st.button("💾 Save Day"):
    user_ref.collection("logs").document(str(selected_date)).set({
        "date": str(selected_date),
        "calories": total_cal,
        "burned": burned,
        "net": net,
        "protein": total_pro,
        "weight": weight,
        "verdict": verdict
    })
    st.success("Day saved to cloud successfully!")

# ---------------- LOAD HISTORY ----------------
docs = user_ref.collection("logs").stream()
records = [d.to_dict() for d in docs]

if records:
    df = pd.DataFrame(records)
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date")

    st.divider()
    st.subheader("📅 History")
    st.dataframe(df)

    st.subheader("⚖️ Weight Progress")
    st.line_chart(df.set_index("date")["weight"])

    # ---------------- WEEKLY REPORT ----------------
    last7 = df.tail(7)
    avg_net = int(last7["net"].mean())
    avg_pro = int(last7["protein"].mean())
    wt_change = round(last7["weight"].iloc[0] - last7["weight"].iloc[-1], 2)

    st.subheader("📊 Weekly Fat Loss Report")
    st.markdown(f"""
    <div class='card'>
    <b>Avg Net Calories:</b> {avg_net} kcal<br>
    <b>Avg Protein:</b> {avg_pro} g<br>
    <b>Weight Change:</b> {wt_change} kg
    </div>
    """, unsafe_allow_html=True)

    # ---------------- GOAL ETA ----------------
    weekly_deficit = max(1, (CAL_TARGET - avg_net) * 7)
    remaining = last7["weight"].iloc[-1] - GOAL_WEIGHT
    weeks = int((remaining * 7700) / weekly_deficit)

    st.success(f"🎯 Estimated time to reach 80 kg: {weeks} weeks")

    # ---------------- PDF REPORT ----------------
    def generate_pdf():
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4)
        styles = getSampleStyleSheet()
        story = []
        story.append(Paragraph("<b>Weekly Fat Loss Report</b>", styles["Title"]))
        story.append(Paragraph(f"Avg Net Calories: {avg_net}", styles["Normal"]))
        story.append(Paragraph(f"Avg Protein: {avg_pro} g", styles["Normal"]))
        story.append(Paragraph(f"Weight Change: {wt_change} kg", styles["Normal"]))
        story.append(Paragraph(f"Goal ETA: {weeks} weeks", styles["Normal"]))
        doc.build(story)
        buffer.seek(0)
        return buffer

    pdf = generate_pdf()
    st.download_button(
        "📄 Download Weekly PDF Report",
        data=pdf,
        file_name="weekly_fat_loss_report.pdf",
        mime="application/pdf"
    )