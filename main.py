import streamlit as st
import os
from datetime import date
from io import BytesIO

# --- Library Imports for Image Processing ---
from PIL import Image, ImageDraw, ImageOps

# --- Library Imports for PDF generation ---
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_JUSTIFY
from reportlab.lib.utils import ImageReader
from pypdf import PdfWriter, PdfReader

# --- Library Imports for OpenAI ---
from dotenv import load_dotenv
from openai import OpenAI

# 1. SETUP & CONFIGURATION
# ---------------------------------------------------------
load_dotenv()

# Initialize OpenAI Client
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# Page Config
st.set_page_config(page_title="Profile Generator", layout="centered")

# 2. LOGIC HELPER FUNCTIONS
# ---------------------------------------------------------
def calculate_age(dob):
    today = date.today()
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))

def get_zodiac_sign(day, month):
    # Standard Zodiac date ranges
    if (month == 3 and day >= 21) or (month == 4 and day <= 19): return "Aries"
    elif (month == 4 and day >= 20) or (month == 5 and day <= 20): return "Taurus"
    elif (month == 5 and day >= 21) or (month == 6 and day <= 20): return "Gemini"
    elif (month == 6 and day >= 21) or (month == 7 and day <= 22): return "Cancer"
    elif (month == 7 and day >= 23) or (month == 8 and day <= 22): return "Leo"
    elif (month == 8 and day >= 23) or (month == 9 and day <= 22): return "Virgo"
    elif (month == 9 and day >= 23) or (month == 10 and day <= 22): return "Libra"
    elif (month == 10 and day >= 23) or (month == 11 and day <= 21): return "Scorpio"
    elif (month == 11 and day >= 22) or (month == 12 and day <= 21): return "Sagittarius"
    elif (month == 12 and day >= 22) or (month == 1 and day <= 19): return "Capricorn"
    elif (month == 1 and day >= 20) or (month == 2 and day <= 18): return "Aquarius"
    else: return "Pisces"

def process_circular_image(uploaded_file):
    """
    Crops image to a square, resizes to 400x400, and masks it to a circle.
    """
    try:
        img = Image.open(uploaded_file).convert("RGB")
        
        # 1. Center Crop to Square
        width, height = img.size
        new_size = min(width, height)
        
        left = (width - new_size) / 2
        top = (height - new_size) / 2
        right = (width + new_size) / 2
        bottom = (height + new_size) / 2
        
        img = img.crop((left, top, right, bottom))
        
        # 2. Resize to 400x400
        img = img.resize((400, 400), Image.LANCZOS)
        
        # 3. Create Circular Mask
        mask = Image.new('L', (400, 400), 0)
        draw = ImageDraw.Draw(mask)
        draw.ellipse((0, 0, 400, 400), fill=255)
        
        # 4. Apply Mask
        output = ImageOps.fit(img, mask.size, centering=(0.5, 0.5))
        output.putalpha(mask)
        
        return output
    except Exception as e:
        st.error(f"Error processing image: {e}")
        return None

def generate_ai_content(details):
    # Prompt for About Me
    prompt_about = (
        f"Write a professional 'About me' section for a person with these details: "
        f"Current Role: {details['position']} at {details['company']}. "
        f"Qualification: {details['qualification']}. Experience: {details['experience']} years. "
        f"Skills: {details['skills']}. Location: {details['location']}. "
        f"Strictly keep the length between 42 and 46 words. Do not use newlines."
    )

    # Prompt for Things I Love
    prompt_love = (
        f"Write a short creative sentence about 'Things I love' based on these hobbies: "
        f"{details['hobby1']}, {details['hobby2']} and this statement: '{details['love_line']}'. "
        f"Strictly keep the length between 10 and 15 words. Do not use newlines."
    )

    try:
        resp_about = client.chat.completions.create(
            model="chatgpt-4o-latest",
            messages=[{"role": "user", "content": prompt_about}]
        )
        about_text = resp_about.choices[0].message.content.strip()

        resp_love = client.chat.completions.create(
            model="chatgpt-4o-latest",
            messages=[{"role": "user", "content": prompt_love}]
        )
        love_text = resp_love.choices[0].message.content.strip()
        
        return about_text, love_text

    except Exception as e:
        st.error(f"Error connecting to OpenAI: {e}")
        return "", ""

# 3. PDF GENERATION LOGIC
# ---------------------------------------------------------
def create_overlay_pdf(data, page_width, page_height):
    packet = BytesIO()
    c = canvas.Canvas(packet, pagesize=(page_width, page_height))

    # Register Fonts
    try:
        pdfmetrics.registerFont(TTFont('Balsamiq', 'fonts/BalsamiqSans-Regular.ttf'))
        pdfmetrics.registerFont(TTFont('Poppins', 'fonts/Poppins-Regular.ttf'))
    except Exception as e:
        st.error(f"Font files not found in 'fonts/' folder. Error: {e}")
        return None

    # --- 1. Draw User Image ---
    if data.get('profile_image'):
        # Convert PIL Image to ReportLab ImageReader
        img_reader = ImageReader(data['profile_image'])
        
        # Center is (870, 1075), Diameter is 400
        # Bottom-Left X = Center X - Radius = 870 - 200 = 670
        # Bottom-Left Y = Center Y - Radius = 1075 - 200 = 875
        c.drawImage(img_reader, 660, 878, width=400, height=400, mask='auto')

    # --- 2. Draw Name ---
    name = data['name']
    name_len = len(name)
    
    if name_len <= 16:
        font_size = 120
        pos = (95, 1360)
    elif 16 < name_len < 20:
        font_size = 90
        pos = (95, 1370)
    else: 
        font_size = 75
        pos = (95, 1375)
        
    c.setFont("Balsamiq", font_size)
    c.drawString(pos[0], pos[1], name)

    # --- 3. Draw Stats ---
    c.setFont("Poppins", 43.6)
    c.drawString(95, 1280, f"DoB: {data['dob']}")
    c.drawString(95, 1210, f"Zodiac: {data['zodiac']}")
    c.drawString(95, 1140, f"Age: {data['age']}")
    c.drawString(95, 1070, f"Height: {data['height']} cm")

    # Define Style for Justified Text
    style_justified = ParagraphStyle(
        name='Justified',
        fontName='Poppins',
        fontSize=35.3,
        leading=45, 
        alignment=TA_JUSTIFY
    )

    # --- 4. Draw 'About Me' (Justified) ---
    about_text = data['about_me']
    width_about = 1075 - 95
    
    p_about = Paragraph(about_text, style_justified)
    w, h = p_about.wrap(width_about, page_height) 
    
    y_about = 795 - h + 45
    p_about.drawOn(c, 95, y_about)

    # --- 5. Draw 'Things I Love' (Justified) ---
    love_text = data['things_i_love']
    width_love = 1075 - 510
    
    p_love = Paragraph(love_text, style_justified)
    w_l, h_l = p_love.wrap(width_love, page_height)
    
    y_love = 320 - h_l + 45
    p_love.drawOn(c, 510, y_love)

    c.save()
    packet.seek(0)
    return packet

def merge_pdfs(overlay_pdf_stream):
    try:
        existing_pdf = PdfReader(open("template.pdf", "rb"))
        output = PdfWriter()
        
        new_pdf = PdfReader(overlay_pdf_stream)
        
        page = existing_pdf.pages[0]
        page.merge_page(new_pdf.pages[0])
        output.add_page(page)
        
        out_buffer = BytesIO()
        output.write(out_buffer)
        out_buffer.seek(0)
        return out_buffer
    except FileNotFoundError:
        st.error("Could not find 'template.pdf' in the directory.")
        return None

# 4. STREAMLIT UI
# ---------------------------------------------------------
st.title("📄 PDF Profile Generator")
st.markdown("Fill in the details below to generate your customized PDF.")

with st.form("user_input_form"):
    col1, col2 = st.columns(2)
    
    with col1:
        name = st.text_input("Name", max_chars=25, help="Max 25 characters")
        dob = st.date_input("Date of Birth", min_value=date(1950, 1, 1))
        height = st.number_input("Height (cm)", min_value=50, max_value=250, value=170)
        company = st.text_input("Current Company")
        position = st.text_input("Current Position")
        # Added File Uploader
        uploaded_image = st.file_uploader("Upload Profile Picture", type=['jpg', 'png', 'jpeg'])
        
    with col2:
        qualification = st.text_input("Highest Qualification")
        experience = st.number_input("Work Experience (Years)", min_value=0.0, step=0.1)
        skills = st.text_input("Technical Skills (comma separated)")
        location = st.text_input("Location")
        
    st.markdown("---")
    st.subheader("Personal Interests")
    h1 = st.text_input("Hobby 1")
    h2 = st.text_input("Hobby 2")
    love_line = st.text_input("Things I love (One line)")
    
    submitted = st.form_submit_button("Generate Profile")

if submitted:
    if not name or not company or not skills:
        st.warning("Please fill in all required fields.")
    else:
        with st.spinner("Processing data and generating content..."):
            # 1. Image Processing
            processed_img = None
            if uploaded_image:
                processed_img = process_circular_image(uploaded_image)

            # 2. Calculations
            age = calculate_age(dob)
            zodiac = get_zodiac_sign(dob.day, dob.month)
            
            # 3. AI Generation
            details_for_ai = {
                "company": company, "position": position, 
                "qualification": qualification, "experience": experience,
                "skills": skills, "location": location,
                "hobby1": h1, "hobby2": h2, "love_line": love_line
            }
            
            about_me, things_love = generate_ai_content(details_for_ai)
            
            # 4. Compile Data
            pdf_data = {
                "name": name,
                "dob": dob.strftime("%Y-%m-%d"),
                "age": age,
                "zodiac": zodiac,
                "height": height,
                "about_me": about_me,
                "things_i_love": things_love,
                "profile_image": processed_img
            }
            
            # Show preview
            st.success("Content Generated!")
            
            # 5. Generate PDF
            try:
                reader = PdfReader("template.pdf")
                page = reader.pages[0]
                template_width = float(page.mediabox.width)
                template_height = float(page.mediabox.height)
                
                overlay = create_overlay_pdf(pdf_data, template_width, template_height)
                
                if overlay:
                    final_pdf = merge_pdfs(overlay)
                    
                    if final_pdf:
                        st.download_button(
                            label="⬇️ Download Completed PDF",
                            data=final_pdf,
                            file_name=f"{name}_profile.pdf",
                            mime="application/pdf"
                        )
            except FileNotFoundError:
                st.error("Error: 'template.pdf' not found in the directory.")
            except Exception as e:
                st.error(f"An unexpected error occurred: {e}")