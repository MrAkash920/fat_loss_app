import streamlit as st
import pandas as pd
from datetime import date
import firebase_admin
from firebase_admin import credentials, firestore
from reportlab.platypus import SimpleDocTemplate, Paragraph
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.pagesizes import A4
import io

# ---------------- CONFIG ----------------
CAL_TARGET = 1600
PROTEIN_TARGET = 110
GOAL_WEIGHT = 80

st.set_page_config(page_title="Smart Fat Loss Tracker", layout="wide")

# ---------------- FIREBASE INIT ----------------
if not firebase_admin._apps:
    cred = credentials.Certificate("firebase_key.json")
    firebase_admin.initialize_app(cred)

db = firestore.client()

# ---------------- GOOGLE LOGIN ----------------
st.title("🔥 Smart Fat Loss Tracker")

# this works ONLY on Streamlit Cloud with authentication enabled
user = st.experimental_user

# ---- LOGIN CHECK ----
if not user or "email" not in user:
    st.warning("🔐 Please sign in with Google from the top-right corner to continue.")
    st.stop()

email = user["email"]
st.success(f"✔ Logged in as: {email}")

user_ref = db.collection("users").document(email)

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
    "Vegetables 1 bowl": (50, 3, 10),
}

# ---------------- DATE ----------------
selected_date = st.date_input("📅 Select Date", date.today())

def meal(title, key):
    food = st.selectbox(title, food_db.keys(), key=key)
    qty = st.number_input("Qty", 0.0, 5.0, 1.0, 0.5, key=key+"q")
    cal, pro, carb = food_db[food]
    return cal * qty, pro * qty, carb * qty

c1, c2, c3 = st.columns(3)
with c1:
    b = meal("🍳 Breakfast", "b")
with c2:
    l = meal("🍛 Lunch", "l")
with c3:
    d = meal("🌙 Dinner", "d")

total_cal = b[0] + l[0] + d[0]
total_pro = b[1] + l[1] + d[1]

burned = st.number_input("🔥 Calories Burned (steps/gym)", 0, 3000, 0)
weight = st.number_input("⚖️ Morning Weight (kg)", 60.0, 150.0, 95.0, 0.1)

net = total_cal - burned

# ---------------- VERDICT ----------------
if net <= CAL_TARGET and total_pro >= PROTEIN_TARGET:
    verdict = "Perfect Day"
    st.success("✅ Perfect Day – Burnout sufficient")
elif net > CAL_TARGET:
    verdict = "Burn More Calories"
    st.error(f"🔥 Burn {int(net - CAL_TARGET)} kcal more")
else:
    verdict = "Increase Protein"
    st.warning("⚠️ Increase protein intake")

# ---------------- SAVE DAY ----------------
if st.button("💾 Save Day"):
    user_ref.collection("logs").document(str(selected_date)).set(
        {
            "date": str(selected_date),
            "calories": total_cal,
            "burned": burned,
            "net": net,
            "protein": total_pro,
            "weight": weight,
            "verdict": verdict,
        }
    )
    st.success("Saved to cloud!")

# ---------------- LOAD HISTORY ----------------
docs = user_ref.collection("logs").stream()
data = [d.to_dict() for d in docs]

if data:
    df = pd.DataFrame(data)
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date")

    st.subheader("📊 History")
    st.dataframe(df)

    st.subheader("⚖️ Weight Progress")
    st.line_chart(df.set_index("date")["weight"])

    # ---------------- WEEKLY REPORT ----------------
    last7 = df.tail(7)
    avg_net = int(last7["net"].mean())
    avg_pro = int(last7["protein"].mean())
    wt_change = round(
        last7["weight"].iloc[0] - last7["weight"].iloc[-1], 2
    )

    st.subheader("📅 Weekly Fat Loss Report")
    st.write(f"Avg Net Calories: {avg_net}")
    st.write(f"Avg Protein: {avg_pro} g")
    st.write(f"Weight Change: {wt_change} kg")

    # ---------------- GOAL ETA ----------------
    weekly_deficit = (CAL_TARGET - avg_net) * 7
    remaining = last7["weight"].iloc[-1] - GOAL_WEIGHT

    if weekly_deficit > 0:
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
        mime="application/pdf",
    )
