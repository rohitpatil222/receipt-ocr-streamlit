import streamlit as st
import easyocr
import pandas as pd
import numpy as np
import re
from PIL import Image
import io

# -----------------------------------
# OCR Model
# -----------------------------------
@st.cache_resource
def load_ocr_model():
    return easyocr.Reader(['en'])

reader = load_ocr_model()

# -----------------------------------
# Parsing Logic
# -----------------------------------
def parse_receipt_text(raw_text: str):
    lines = [line.strip() for line in raw_text.split("\n") if line.strip()]
    
    data = {
        "vendor": None,
        "date": None,
        "time": None,
        "subtotal": None,
        "tax": None,
        "total": None,
        "invoice_number": None,
        "payment_type": None,
        "customer_name": None,
        "status": None,
        "items": [],
        "raw_text": raw_text
    }
    
    date_pattern = re.compile(r"\b\d{1,2}\s+\w+\s+\d{4}\b", re.IGNORECASE)
    time_pattern = re.compile(r"\b\d{1,2}[:.]\d{2}\s*(?:AM|PM)?\b", re.IGNORECASE)
    money_pattern = re.compile(r"(\d+\.\d{1,2})")

    for i, line in enumerate(lines):
        # Vendor (first line)
        if not data["vendor"] and i == 0:
            data["vendor"] = line

        # Date
        if not data["date"] and date_pattern.search(line):
            data["date"] = date_pattern.search(line).group()

        # Time
        if not data["time"] and time_pattern.search(line):
            data["time"] = time_pattern.search(line).group()

        # Subtotal
        if "sub" in line.lower() and "total" in line.lower():
            if i+1 < len(lines) and money_pattern.search(lines[i+1]):
                data["subtotal"] = float(money_pattern.search(lines[i+1]).group())

        # Tax
        if "tax" in line.lower():
            if i+1 < len(lines) and money_pattern.search(lines[i+1]):
                data["tax"] = float(money_pattern.search(lines[i+1]).group())

        # Total
        if "total" in line.lower():
            if i+1 < len(lines) and money_pattern.search(lines[i+1]):
                data["total"] = float(money_pattern.search(lines[i+1]).group())

        # Invoice Number
        if "invoice" in line.lower():
            if i+1 < len(lines) and re.match(r"\d{6,}", lines[i+1]):
                data["invoice_number"] = lines[i+1]

        # Payment Type
        if "payment" in line.lower() and i+1 < len(lines):
            data["payment_type"] = lines[i+1]

        # Customer Name
        if "customer" in line.lower() and i+1 < len(lines):
            data["customer_name"] = lines[i+1]

        # Status
        if "success" in line.lower() or "failed" in line.lower():
            data["status"] = line.strip()

        # Items
        if i+1 < len(lines) and money_pattern.fullmatch(lines[i+1]):
            item_name, price = lines[i], float(lines[i+1])
            if price < 10000:  # filter out phone/invoice numbers
                data["items"].append({"item": item_name, "price": price})

    return data

# -----------------------------------
# Streamlit UI
# -----------------------------------
st.title("🧾 Receipt OCR Extractor")

uploaded_file = st.file_uploader("Upload a receipt (image file)", type=["png", "jpg", "jpeg"])

if uploaded_file:
    # Show uploaded image
    image = Image.open(uploaded_file)
    st.image(image, caption="Uploaded Receipt", use_container_width=True)

    # Run OCR
    with st.spinner("Running OCR..."):
        image_bytes = np.array(image)
        results = reader.readtext(image_bytes, detail=0)
        raw_text = "\n".join(results)

    st.subheader("📜 Raw OCR Text")
    st.text_area("Raw OCR Output", raw_text, height=200)

    # Parse text
    parsed = parse_receipt_text(raw_text)

    st.subheader("📊 Parsed Receipt Data")
    st.write("**Vendor / Store:**", parsed["vendor"])
    st.write("**Date:**", parsed["date"])
    st.write("**Time:**", parsed["time"])
    st.write("**Subtotal:**", parsed["subtotal"])
    st.write("**Tax:**", parsed["tax"])
    st.write("**Total:**", parsed["total"])
    st.write("**Invoice Number:**", parsed["invoice_number"])
    st.write("**Payment Type:**", parsed["payment_type"])
    st.write("**Customer Name:**", parsed["customer_name"])
    st.write("**Status:**", parsed["status"])

    # Items table
    st.subheader("🛒 Extracted Items")
    if parsed["items"]:
        st.dataframe(pd.DataFrame(parsed["items"]))
    else:
        st.write("No items parsed.")

    # Download JSON
    st.subheader("⬇️ Download Data")
    st.download_button(
        label="Download JSON",
        data=io.BytesIO(str(parsed).encode()),
        file_name="receipt_data.json",
        mime="application/json"
    )
