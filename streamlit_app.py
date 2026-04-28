import json
import streamlit as st

from app.pipeline import EmailTriagePipeline

st.set_page_config(page_title="Mumzworld Email Triage", layout="wide")

st.title("Mumzworld AI Email Triage")
st.write("Paste a customer email in English or Arabic and get a structured triage response.")

pipeline = EmailTriagePipeline()

col1, col2 = st.columns([1, 1])

with col1:
    email_text = st.text_area(
        "Customer Email",
        height=250,
        placeholder="Paste the email here..."
    )

    run_btn = st.button("Triage Email", type="primary")

with col2:
    st.subheader("Output")

    if run_btn:
        if not email_text.strip():
            st.error("Please paste an email first.")
        else:
            try:
                result = pipeline.process_email(email_text)
                st.success("Triage completed")
                st.json(result)

                st.markdown("### Human-readable summary")

                language = result.get("language")
                intent = result.get("intent")
                urgency = result.get("urgency")

                st.write(f"**Language:** {language.value if language else ''}")
                st.write(f"**Intent:** {intent.value if intent else ''}")
                st.write(f"**Urgency:** {urgency.value if urgency else ''}")
                st.write(f"**Escalate:** {result.get('escalate')}")
                st.write(f"**Reason:** {result.get('reason')}")

                if result.get("reply_en"):
                    st.markdown("### Suggested English Reply")
                    st.write(result["reply_en"])

                if result.get("reply_ar"):
                    st.markdown("### Suggested Arabic Reply")
                    st.write(result["reply_ar"])

            except Exception as e:
                st.error(f"Error: {e}")
    else:
        st.info("Results will appear here after you triage an email.")