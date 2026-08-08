import streamlit as st
import sqlite3
import io
import json
import re
import urllib.request
import urllib.error
from datetime import date

from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT

st.set_page_config(page_title="MR. JK Learning Space", page_icon="🎓", layout="wide")

conn = sqlite3.connect("database.db", check_same_thread=False)
cur = conn.cursor()

cur.execute("""CREATE TABLE IF NOT EXISTS admin (
    id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT, password TEXT
)""")
cur.execute("""CREATE TABLE IF NOT EXISTS students (
    id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, roll_no TEXT UNIQUE,
    password TEXT, phone TEXT, email TEXT
)""")
cur.execute("""CREATE TABLE IF NOT EXISTS attendance (
    id INTEGER PRIMARY KEY AUTOINCREMENT, roll_no TEXT, date TEXT,
    day TEXT, topic TEXT, status TEXT
)""")
cur.execute("""CREATE TABLE IF NOT EXISTS fees (
    id INTEGER PRIMARY KEY AUTOINCREMENT, roll_no TEXT, total_fee INTEGER,
    paid_fee INTEGER, remaining_fee INTEGER, payment_date TEXT,
    payment_method TEXT, status TEXT
)""")
conn.commit()

if not cur.execute("SELECT * FROM admin").fetchone():
    cur.execute("INSERT INTO admin (username,password) VALUES (?,?)", ("admin", "12345"))
    conn.commit()

if "login" not in st.session_state:
    st.session_state.login = False
if "role" not in st.session_state:
    st.session_state.role = None
if "student_roll" not in st.session_state:
    st.session_state.student_roll = None

course_weeks = {
    "Week 1: Digital Marketing Fundamentals": {
        "Day 1":"Introduction to Digital Marketing","Day 2":"Career Opportunities in Digital Marketing",
        "Day 3":"Digital Marketing Platforms Overview","Day 4":"Marketing Strategy & Planning",
        "Day 5":"Online Business Models","Day 6":"Website & Online Presence Basics","Day 7":"Holiday (Off)"
    },
    "Week 2: Google & Digital Tools": {
        "Day 8":"Creating Gmail & Google Account Security","Day 9":"Google Drive, Docs, Sheets & Forms",
        "Day 10":"Digital Marketing Tools Introduction","Day 11":"Business Email Setup",
        "Day 12":"Online Research Techniques","Day 13":"Professional Digital Workspace Setup","Day 14":"Holiday (Off)"
    },
    "Week 3: Social Media Marketing": {
        "Day 15":"Introduction to Social Media Marketing","Day 16":"Facebook Page Creation",
        "Day 17":"Facebook Page Optimization","Day 18":"Meta Business Suite Setup",
        "Day 19":"Content Strategy","Day 20":"Facebook Marketing Practical","Day 21":"Holiday (Off)"
    },
    "Week 4: Facebook Ads": {
        "Day 22":"Facebook Ads Introduction","Day 23":"Meta Ads Manager Setup","Day 24":"Campaign Structure",
        "Day 25":"Audience Targeting","Day 26":"Ad Creative Design","Day 27":"Budget & Ads Optimization","Day 28":"Holiday (Off)"
    },
    "Week 5: Instagram, LinkedIn & YouTube": {
        "Day 29":"Instagram Marketing Basics","Day 30":"Instagram Professional Account",
        "Day 31":"Instagram Reels Strategy","Day 32":"LinkedIn Marketing",
        "Day 33":"LinkedIn Profile Optimization","Day 34":"YouTube Marketing Basics","Day 35":"Holiday (Off)"
    },
    "Week 6: SEO & Content Marketing": {
        "Day 36":"SEO Introduction","Day 37":"Keyword Research","Day 38":"On Page SEO",
        "Day 39":"Off Page SEO","Day 40":"SEO Tools","Day 41":"Content Marketing","Day 42":"Holiday (Off)"
    },
    "Week 7: Copywriting & AI Marketing": {
        "Day 43":"Copywriting Basics","Day 44":"Blog Writing","Day 45":"Email Marketing",
        "Day 46":"Canva for Marketing","Day 47":"Video Marketing","Day 48":"AI Tools for Digital Marketing","Day 49":"Holiday (Off)"
    },
    "Week 8: WordPress & Shopify": {
        "Day 50":"ChatGPT for Marketing","Day 51":"WordPress Introduction","Day 52":"WordPress Website Setup",
        "Day 53":"E-Commerce Basics","Day 54":"Shopify Introduction","Day 55":"Shopify Store Setup","Day 56":"Holiday (Off)"
    },
    "Week 9: Freelancing & Business": {
        "Day 57":"Product Research","Day 58":"Digital Product Selling","Day 59":"Payment Methods Setup",
        "Day 60":"Freelancing Introduction","Day 61":"Client Finding Strategies","Day 62":"Portfolio Creation","Day 63":"Holiday (Off)"
    },
    "Week 10: Practical Projects": {
        "Day 64":"Digital Marketing Project","Day 65":"Marketing Campaign Creation","Day 66":"Analytics & Reporting",
        "Day 67":"Google Analytics Basics","Day 68":"Campaign Performance Analysis","Day 69":"Project Improvement","Day 70":"Holiday (Off)"
    },
    "Week 11: Advanced Skills": {
        "Day 71":"Advanced Marketing Strategies","Day 72":"AI Automation for Business","Day 73":"Client Project Practice",
        "Day 74":"Business Growth Strategy","Day 75":"Final Project Preparation","Day 76":"Student Presentation Practice","Day 77":"Holiday (Off)"
    },
    "Week 12: Final Assessment": {
        "Day 78":"Final Practical Project","Day 79":"Project Review","Day 80":"Digital Marketing Trends",
        "Day 81":"AI & Future Marketing","Day 82":"Final Revision","Day 83":"Final Assessment",
        "Day 84":"Course Completion & Certificate"
    }
}

TOTAL_DAYS = sum(len(days) for days in course_weeks.values())
TOTAL_CLASSES = sum(
    1 for days in course_weeks.values()
    for topic in days.values()
    if topic != "Holiday (Off)"
)

def topic_for_day(day_name):
    for days in course_weeks.values():
        if day_name in days:
            return days[day_name]
    return "Holiday (Off)"

def progress_data(roll_no):
    completed = cur.execute("""
        SELECT COUNT(DISTINCT day) FROM attendance
        WHERE roll_no=? AND status='Present' AND topic!='Holiday (Off)'
    """, (roll_no,)).fetchone()[0]
    remaining = max(TOTAL_CLASSES - completed, 0)
    progress = min(completed / TOTAL_CLASSES, 1.0) if TOTAL_CLASSES else 0
    return completed, remaining, progress


def get_simple_progress_rows(roll_no):
    """
    Simple progress view:
    - attendance already recorded stays Present/Absent/Leave
    - holidays stay Holiday
    - days after the latest recorded course day are Not Completed
    """
    attendance_map = {
        r[0]: r[1]
        for r in cur.execute(
            "SELECT day,status FROM attendance WHERE roll_no=?",
            (roll_no,)
        ).fetchall()
    }

    recorded_days = []
    for day_name in attendance_map:
        try:
            recorded_days.append(int(day_name.replace("Day ", "")))
        except Exception:
            pass

    latest_day = max(recorded_days) if recorded_days else 0
    rows = []

    for week, days in course_weeks.items():
        for day, topic in days.items():
            if topic == "Holiday (Off)":
                status = "Holiday"
            elif day in attendance_map:
                status = attendance_map[day]
            else:
                try:
                    day_no = int(day.replace("Day ", ""))
                except Exception:
                    day_no = 999999
                status = "Not Completed" if day_no > latest_day else "Not Completed"
            rows.append((week, day, topic, status))

    return rows, latest_day


def get_marked_attendance_rows(roll_no):
    """Return only attendance records that have been marked.

    Output columns are: Date, Day, Topic, Status.
    Rows are sorted by course day number so Day 1, Day 2, Day 3...
    Future/unmarked classes and holidays are not included.
    """
    records = cur.execute(
        """SELECT date, day, topic, status
           FROM attendance
           WHERE roll_no=?
             AND status IN ('Present','Absent','Leave')
           ORDER BY id ASC""",
        (roll_no,)
    ).fetchall()

    rows = []
    for record_date, day, topic, status in records:
        # Use the saved topic when available; otherwise get it from the roadmap.
        clean_topic = topic if topic and topic != "Holiday (Off)" else topic_for_day(day)
        rows.append((str(record_date), str(day), str(clean_topic), str(status)))

    def day_number(row):
        try:
            return int(str(row[1]).replace("Day ", ""))
        except Exception:
            return 999999

    rows.sort(key=day_number)
    return rows


def build_attendance_table(raw_rows, col_widths=None):
    """Create a clean wrapped Week/Day/Topic/Status table for PDFs."""
    cell_style = ParagraphStyle(
        "AttendanceCell",
        fontName="Helvetica",
        fontSize=8,
        leading=10,
        alignment=TA_LEFT,
    )
    header_style = ParagraphStyle(
        "AttendanceHeader",
        fontName="Helvetica-Bold",
        fontSize=8,
        leading=10,
        alignment=TA_LEFT,
    )

    wrapped = []
    for row_index, row in enumerate(raw_rows):
        style = header_style if row_index == 0 else cell_style
        wrapped.append([Paragraph(str(value), style) for value in row])

    if col_widths is None:
        col_widths = [150, 45, 260, 90]

    table = Table(
        wrapped,
        colWidths=col_widths,
        repeatRows=1,
        hAlign="LEFT",
    )
    table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.45, colors.HexColor("#6B7280")),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#DCE6F1")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    return table


def local_course_answer(question):
    """Offline fallback so the course assistant still replies when API setup is unavailable."""
    q = question.lower().strip()
    answers = [
        (("what is digital marketing", "digital marketing", "digital marketing sa", "digital marketing څه"),
         "Digital Marketing da products, services ya brand online promote kawalo process de. Da social media, Google, websites, email aw online advertising pa shمول kege."),
        (("seo", "search engine optimization"),
         "SEO (Search Engine Optimization) hagha process de che website aw content da search engines dapara optimize she, tarso pa Google ke kha ranking wakri aw organic visitors zyat shi."),
        (("facebook ads", "meta ads"),
         "Facebook/Meta Ads paid advertising de. Ta campaign objective, audience, budget, ad creative aw placement select kawa, bia results monitor aw optimize kawa."),
        (("instagram", "reels"),
         "Instagram Marketing ke professional account, quality content, Reels, audience engagement aw consistent posting مهم دي. Reels da reach aw discovery dapara kha tool de."),
        (("content marketing", "content strategy"),
         "Content Marketing ke valuable aw relevant content jorawi che audience attract, educate aw convert kri. Strategy ke audience, goals, content types, schedule aw measurement ټاکل کېږي."),
        (("copywriting", "copywriting basics"),
         "Copywriting da persuasive text likلو skill de che audience action ta razi—laka click, message, signup ya purchase. Strong headline, clear benefit aw CTA مهم دي."),
        (("canva", "canva for marketing"),
         "Canva da marketing graphics, social posts, presentations, ads aw thumbnails jorولو dapara design tool de. Template, typography, images aw brand consistency use kawa."),
        (("shopify",),
         "Shopify da e-commerce store jorولو platform de. Store setup, products, theme, payments, shipping aw marketing pa ke manage kawalay she."),
        (("wordpress",),
         "WordPress da websites jorولو aw manage kawولو platform de. Ta pages, posts, themes, plugins aw basic website settings manage kawalay she."),
        (("freelancing",),
         "Freelancing ke ta khpal digital skill clients ta service pa tor warkaway. Portfolio, client finding, communication, pricing aw delivery مهم دي."),
        (("social media marketing",),
         "Social Media Marketing da social platforms pa zaria brand aw business promote kawal de. Content strategy, audience engagement, analytics aw paid ads ye مهم parts دي."),
        (("ai marketing", "ai tools", "artificial intelligence"),
         "AI Marketing ke AI tools da content ideas, copywriting, research, customer support, analysis aw automation dapara use kege. AI باید د marketing goal سره سم استعمال شي."),
        (("google analytics", "analytics"),
         "Analytics da marketing results measure kawولو process de. Website traffic, users, engagement, conversions aw campaign performance analyze kawalay شو."),
        (("email marketing",),
         "Email Marketing ke business relevant messages, offers, updates ya educational content email subscribers ta sendawi. Good subject line, useful content aw CTA مهم دي."),
    ]
    for keywords, answer in answers:
        if any(k in q for k in keywords):
            return answer
    return ("Da Digital Marketing Course pa hawala sta question ta za jawab darakawalay sham. "
            "Misal: Digital Marketing, SEO, Facebook Ads, Instagram, YouTube, Content Marketing, "
            "Copywriting, Canva, AI Marketing, WordPress, Shopify ya Freelancing pa bara ke question wakra.")



def ask_course_ai(question, history=None):
    """
    Offline professional Digital Marketing Course Assistant.
    No API key required. Answers in professional English and can handle
    broad questions across the complete 84-class course.
    """
    q = (question or "").strip()
    if not q:
        return "Please enter your question.", None

    # Course knowledge base: 84 days/classes, with holidays excluded from active classes.
    course = {
        1: ("Digital Marketing Fundamentals", "Introduction to Digital Marketing"),
        2: ("Digital Marketing Fundamentals", "Career Opportunities in Digital Marketing"),
        3: ("Digital Marketing Fundamentals", "Digital Marketing Platforms Overview"),
        4: ("Digital Marketing Fundamentals", "Marketing Strategy & Planning"),
        5: ("Digital Marketing Fundamentals", "Online Business Models"),
        6: ("Digital Marketing Fundamentals", "Website & Online Presence Basics"),
        7: ("Digital Marketing Fundamentals", "Holiday (Off)"),
        8: ("Google & Digital Tools", "Creating Gmail & Google Account Security"),
        9: ("Google & Digital Tools", "Google Drive, Docs, Sheets & Forms"),
        10: ("Google & Digital Tools", "Digital Marketing Tools Introduction"),
        11: ("Google & Digital Tools", "Business Email Setup"),
        12: ("Google & Digital Tools", "Online Research Techniques"),
        13: ("Google & Digital Tools", "Professional Digital Workspace Setup"),
        14: ("Google & Digital Tools", "Holiday (Off)"),
        15: ("Social Media Marketing", "Introduction to Social Media Marketing"),
        16: ("Social Media Marketing", "Facebook Page Creation"),
        17: ("Social Media Marketing", "Facebook Page Optimization"),
        18: ("Social Media Marketing", "Meta Business Suite Setup"),
        19: ("Social Media Marketing", "Content Strategy"),
        20: ("Social Media Marketing", "Facebook Marketing Practical"),
        21: ("Social Media Marketing", "Holiday (Off)"),
        22: ("Facebook Ads", "Facebook Ads Introduction"),
        23: ("Facebook Ads", "Meta Ads Manager Setup"),
        24: ("Facebook Ads", "Campaign Structure"),
        25: ("Facebook Ads", "Audience Targeting"),
        26: ("Facebook Ads", "Ad Creative Design"),
        27: ("Facebook Ads", "Budget & Ads Optimization"),
        28: ("Facebook Ads", "Holiday (Off)"),
        29: ("Instagram, LinkedIn & YouTube", "Instagram Marketing Basics"),
        30: ("Instagram, LinkedIn & YouTube", "Instagram Professional Account"),
        31: ("Instagram, LinkedIn & YouTube", "Instagram Reels Strategy"),
        32: ("Instagram, LinkedIn & YouTube", "LinkedIn Marketing"),
        33: ("Instagram, LinkedIn & YouTube", "LinkedIn Profile Optimization"),
        34: ("Instagram, LinkedIn & YouTube", "YouTube Marketing Basics"),
        35: ("Instagram, LinkedIn & YouTube", "Holiday (Off)"),
        36: ("SEO & Content Marketing", "SEO Introduction"),
        37: ("SEO & Content Marketing", "Keyword Research"),
        38: ("SEO & Content Marketing", "On Page SEO"),
        39: ("SEO & Content Marketing", "Off Page SEO"),
        40: ("SEO & Content Marketing", "SEO Tools"),
        41: ("SEO & Content Marketing", "Content Marketing"),
        42: ("SEO & Content Marketing", "Holiday (Off)"),
        43: ("Copywriting & AI Marketing", "Copywriting Basics"),
        44: ("Copywriting & AI Marketing", "Blog Writing"),
        45: ("Copywriting & AI Marketing", "Email Marketing"),
        46: ("Copywriting & AI Marketing", "Canva for Marketing"),
        47: ("Copywriting & AI Marketing", "Video Marketing"),
        48: ("Copywriting & AI Marketing", "AI Tools for Digital Marketing"),
        49: ("Copywriting & AI Marketing", "Holiday (Off)"),
        50: ("WordPress & Shopify", "ChatGPT for Marketing"),
        51: ("WordPress & Shopify", "WordPress Introduction"),
        52: ("WordPress & Shopify", "WordPress Website Setup"),
        53: ("WordPress & Shopify", "E-Commerce Basics"),
        54: ("WordPress & Shopify", "Shopify Introduction"),
        55: ("WordPress & Shopify", "Shopify Store Setup"),
        56: ("WordPress & Shopify", "Holiday (Off)"),
        57: ("Freelancing & Business", "Product Research"),
        58: ("Freelancing & Business", "Digital Product Selling"),
        59: ("Freelancing & Business", "Payment Methods Setup"),
        60: ("Freelancing & Business", "Freelancing Introduction"),
        61: ("Freelancing & Business", "Client Finding Strategies"),
        62: ("Freelancing & Business", "Portfolio Creation"),
        63: ("Freelancing & Business", "Holiday (Off)"),
        64: ("Practical Projects", "Digital Marketing Project"),
        65: ("Practical Projects", "Marketing Campaign Creation"),
        66: ("Practical Projects", "Analytics & Reporting"),
        67: ("Practical Projects", "Google Analytics Basics"),
        68: ("Practical Projects", "Campaign Performance Analysis"),
        69: ("Practical Projects", "Project Improvement"),
        70: ("Practical Projects", "Holiday (Off)"),
        71: ("Advanced Skills", "Advanced Marketing Strategies"),
        72: ("Advanced Skills", "AI Automation for Business"),
        73: ("Advanced Skills", "Client Project Practice"),
        74: ("Advanced Skills", "Business Growth Strategy"),
        75: ("Advanced Skills", "Final Project Preparation"),
        76: ("Advanced Skills", "Student Presentation Practice"),
        77: ("Advanced Skills", "Holiday (Off)"),
        78: ("Final Assessment", "Final Practical Project"),
        79: ("Final Assessment", "Project Review"),
        80: ("Final Assessment", "Digital Marketing Trends"),
        81: ("Final Assessment", "AI & Future Marketing"),
        82: ("Final Assessment", "Final Revision"),
        83: ("Final Assessment", "Final Assessment"),
        84: ("Final Assessment", "Course Completion & Certificate"),
    }

    # Natural-language topic map.
    topics = {
        "digital marketing": (
            "Digital marketing is the use of digital channels, platforms, and technologies "
            "to promote products, services, brands, or personal businesses. It includes SEO, "
            "social media marketing, paid advertising, content marketing, email marketing, "
            "websites, analytics, and online customer engagement."
        ),
        "youtube": (
            "YouTube is a video-sharing platform used by creators and businesses to publish "
            "educational, promotional, and entertainment content. In digital marketing, it "
            "can be used for video marketing, audience building, brand awareness, search "
            "visibility, lead generation, and product or service promotion."
        ),
        "youtube marketing": (
            "YouTube marketing is the use of YouTube to attract an audience and promote a "
            "brand, product, service, or personal business. A strong strategy includes choosing "
            "a clear niche, creating useful videos, writing searchable titles and descriptions, "
            "designing effective thumbnails, using relevant keywords, publishing consistently, "
            "and studying YouTube Analytics to improve performance."
        ),
        "tiktok": (
            "TikTok is a short-form video platform. In digital marketing it is used for "
            "content marketing, brand awareness, audience growth, trend-based promotion, "
            "creator marketing, and traffic generation. Good TikTok content should be relevant "
            "to a target audience, engaging in the first few seconds, and consistent."
        ),
        "tiktok marketing": (
            "TikTok marketing means using TikTok content and platform features to reach a "
            "target audience and promote a brand, product, service, or personal profile. "
            "Useful practices include a clear niche, strong hooks, short valuable videos, "
            "appropriate trends, relevant captions, consistent publishing, and performance analysis."
        ),
        "facebook": (
            "Facebook is a major social media platform used in digital marketing for community "
            "building, content distribution, lead generation, business pages, and paid advertising."
        ),
        "facebook marketing": (
            "Facebook marketing uses Facebook Pages, content, communities, Meta Business Suite, "
            "and advertising tools to reach a target audience. A professional approach combines "
            "consistent content, audience targeting, engagement, testing, and analytics."
        ),
        "facebook ads": (
            "Facebook Ads are paid advertisements managed through Meta's advertising system. "
            "A campaign normally includes an objective, audience, budget, creative, placement, "
            "and performance measurement. Good campaigns use clear targeting and continuously "
            "test and optimize creative and budget."
        ),
        "instagram": (
            "Instagram is a visual social platform used for brand awareness, community building, "
            "content marketing, Reels, Stories, product promotion, and customer engagement."
        ),
        "instagram marketing": (
            "Instagram marketing involves using posts, Reels, Stories, profiles, and other "
            "features to build an audience and promote a brand. Strong results depend on a clear "
            "content strategy, professional profile, consistent publishing, and analytics."
        ),
        "linkedin": (
            "LinkedIn is a professional social network. In digital marketing it is useful for "
            "personal branding, B2B marketing, networking, lead generation, recruitment, and "
            "professional content."
        ),
        "seo": (
            "SEO (Search Engine Optimization) is the process of improving a website or content "
            "so it can appear more prominently in search engine results. It includes keyword "
            "research, on-page optimization, technical improvements, content quality, and "
            "off-page activities such as earning relevant links."
        ),
        "keyword research": (
            "Keyword research is the process of finding and evaluating the search terms people "
            "use when looking for information, products, or services. Marketers consider search "
            "intent, relevance, competition, and potential value before selecting keywords."
        ),
        "content marketing": (
            "Content marketing is the strategic creation and distribution of useful, relevant "
            "content to attract, educate, engage, and retain a target audience. Examples include "
            "videos, blogs, social posts, guides, emails, and educational resources."
        ),
        "copywriting": (
            "Copywriting is writing persuasive marketing text designed to encourage an action, "
            "such as clicking, subscribing, contacting a business, or buying a product. Effective "
            "copy focuses on the audience's problem, benefits, proof, clarity, and a strong call to action."
        ),
        "canva": (
            "Canva is a graphic design platform commonly used by marketers to create social media "
            "posts, presentations, thumbnails, advertisements, flyers, and other visual content."
        ),
        "email marketing": (
            "Email marketing uses email communication to build relationships with subscribers, "
            "share useful information, nurture leads, promote products or services, and encourage "
            "repeat engagement. Effective campaigns use relevant content, clear calls to action, "
            "segmentation, and measurable results."
        ),
        "wordpress": (
            "WordPress is a content management system used to create websites and blogs. In digital "
            "marketing it can support business websites, landing pages, blogs, SEO, lead generation, "
            "and online content publishing."
        ),
        "shopify": (
            "Shopify is an e-commerce platform used to create and manage online stores. It provides "
            "tools for products, collections, checkout, payments, themes, orders, and store management."
        ),
        "ecommerce": (
            "E-commerce is the buying and selling of products or services through digital channels. "
            "A successful e-commerce operation normally includes a website or store, products, "
            "payment methods, customer support, marketing, analytics, and fulfillment."
        ),
        "freelancing": (
            "Freelancing is providing professional services to clients independently rather than "
            "working as a permanent employee. Digital marketing freelancers may offer SEO, social "
            "media management, advertising, content, design, analytics, or marketing strategy."
        ),
        "google analytics": (
            "Google Analytics is used to measure website and digital marketing activity. Marketers "
            "can use analytics to understand traffic sources, user behavior, conversions, and campaign "
            "performance, then use the data to improve marketing decisions."
        ),
        "chatgpt": (
            "ChatGPT is an AI assistant that can support digital marketers with brainstorming, "
            "content ideas, copywriting drafts, research assistance, campaign planning, customer "
            "communication drafts, and workflow automation. Human review is still important."
        ),
        "ai marketing": (
            "AI marketing uses artificial intelligence to support marketing activities such as "
            "content creation, customer analysis, personalization, idea generation, automation, "
            "research, and campaign optimization."
        ),
        "social media marketing": (
            "Social media marketing is the use of social platforms to build awareness, engage an "
            "audience, distribute content, generate leads, and promote products or services."
        ),
        "digital product": (
            "A digital product is a product delivered electronically, such as an e-book, template, "
            "course, design asset, software, or downloadable resource. Digital products can be "
            "marketed and sold through websites, marketplaces, or e-commerce platforms."
        ),
        "portfolio": (
            "A professional portfolio is a collection of work samples that demonstrates your skills "
            "and results to potential clients or employers. A digital marketing portfolio can include "
            "campaign examples, social media work, SEO projects, content, analytics reports, and case studies."
        ),
    }

    ql = q.lower()

    # Class/day questions.
    day_match = re.search(r"\b(?:day|class)\s*(?:no\.?\s*)?(\d{1,2})\b", ql)
    if day_match:
        day = int(day_match.group(1))
        if day in course:
            week, topic = course[day]
            if "holiday" in topic.lower():
                return f"Day {day} is a scheduled holiday/off day in Week {((day-1)//7)+1}. No class topic is scheduled for this day.", None
            return (
                f"**Day {day} — {topic}**\n\n"
                f"**Module:** {week}\n\n"
                f"This class focuses on {topic.lower()}. In this course, the goal is to understand "
                f"the concept and apply it practically in digital marketing."
            ), None

    # Direct topic matching, longest first.
    for key in sorted(topics, key=len, reverse=True):
        if key in ql:
            base = topics[key]
            return f"**{key.title()}**\n\n{base}\n\n**Practical tip:** Apply this concept to a real business or personal brand so you can understand how it works in practice.", None

    # Broad course-related question handling.
    course_terms = [
        "marketing", "social media", "facebook", "instagram", "youtube", "tiktok",
        "linkedin", "seo", "keyword", "content", "copywriting", "canva", "video",
        "email", "wordpress", "shopify", "ecommerce", "freelance", "client",
        "portfolio", "analytics", "campaign", "advertising", "ads", "ai", "chatgpt",
        "business", "website", "google", "digital", "online", "product"
    ]
    if any(term in ql for term in course_terms):
        return (
            "**Digital Marketing Course Assistant**\n\n"
            f"I understand your question as: **{q}**\n\n"
            "This topic is relevant to digital marketing. A professional answer depends on "
            "your exact goal, target audience, platform, and business model. "
            "For a more useful explanation, tell me what you want to achieve—for example, "
            "YouTube growth, TikTok marketing, Facebook Ads, SEO, Shopify, freelancing, "
            "content creation, or AI marketing."
        ), None

    # General questions: remain helpful rather than rejecting the student.
    return (
        f"**Your question:** {q}\n\n"
        "I can help you with this question in a practical way. If it is related to your "
        "Digital Marketing Course, I can explain the concept, give examples, and show "
        "step-by-step practical methods. You can ask about YouTube, TikTok, Facebook, "
        "Instagram, LinkedIn, SEO, Content Marketing, Copywriting, Canva, AI, WordPress, "
        "Shopify, E-commerce, Freelancing, Analytics, or any of the 84 course classes."
    ), None

def build_fee_pdf(student_name, roll_no):
    fee_row = cur.execute(
        """SELECT
               COALESCE(MAX(total_fee),0),
               COALESCE(SUM(paid_fee),0)
           FROM fees
           WHERE roll_no=?""",
        (roll_no,)
    ).fetchone()

    total_fee = fee_row[0] or 0
    total_paid = fee_row[1] or 0
    remaining_fee = max(total_fee - total_paid, 0)

    if total_fee <= 0:
        fee_status = "No Fee Record"
    elif remaining_fee <= 0:
        fee_status = "Paid"
    elif total_paid <= 0:
        fee_status = "Pending"
    else:
        fee_status = "Partial"

    records = cur.execute(
        """SELECT payment_date, paid_fee, payment_method
           FROM fees
           WHERE roll_no=?
           ORDER BY id DESC""",
        (roll_no,)
    ).fetchall()

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, rightMargin=35, leftMargin=35,
        topMargin=35, bottomMargin=35
    )
    styles = getSampleStyleSheet()

    elements = [
        Paragraph("<b>MR. JK LEARNING SPACE</b>", styles["Title"]),
        Paragraph("Digital Marketing Course<br/><b>FEE REPORT</b>", styles["Heading2"]),
        Spacer(1, 12),
        Paragraph(
            f"<b>Student:</b> {student_name} &nbsp;&nbsp; "
            f"<b>Roll No:</b> {roll_no}",
            styles["Normal"]
        ),
        Spacer(1, 14)
    ]

    summary = [
        ["Fee Summary", "Amount / Status"],
        ["Total Course Fee", f"Rs. {total_fee:,}"],
        ["Total Paid", f"Rs. {total_paid:,}"],
        ["Remaining Fee", f"Rs. {remaining_fee:,}"],
        ["Status", fee_status],
    ]

    table = Table(summary, colWidths=[220, 230])
    table.setStyle(TableStyle([
        ("GRID", (0,0), (-1,-1), 0.6, colors.black),
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#DCE6F1")),
        ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
        ("FONTNAME", (0,1), (0,-1), "Helvetica-Bold"),
        ("FONTSIZE", (0,0), (-1,-1), 9),
        ("TOPPADDING", (0,0), (-1,-1), 7),
        ("BOTTOMPADDING", (0,0), (-1,-1), 7),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 18))
    elements.append(Paragraph("<b>Payment History</b>", styles["Heading3"]))

    history = [["Date", "Paid Amount", "Payment Method"]]
    for payment_date, paid_fee, method in records:
        history.append([str(payment_date), f"Rs. {paid_fee:,}", str(method)])

    if len(history) == 1:
        history.append(["-", "No payment record", "-"])

    history_table = Table(history, colWidths=[150, 150, 150], repeatRows=1)
    history_table.setStyle(TableStyle([
        ("GRID", (0,0), (-1,-1), 0.5, colors.black),
        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#DCE6F1")),
        ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
        ("FONTSIZE", (0,0), (-1,-1), 8),
        ("TOPPADDING", (0,0), (-1,-1), 6),
        ("BOTTOMPADDING", (0,0), (-1,-1), 6),
    ]))
    elements.append(history_table)
    elements.append(Spacer(1, 18))
    elements.append(Paragraph(
        "MR. JK Learning Space | Digital Marketing Course",
        styles["Normal"]
    ))

    doc.build(elements)
    return buffer.getvalue()


def get_detailed_course_status(roll_no):
    """Return every course day with its topic and automatic status from attendance."""
    rows = []
    attendance_map = {
        r[0]: r[1]
        for r in cur.execute(
            "SELECT day,status FROM attendance WHERE roll_no=?",
            (roll_no,)
        ).fetchall()
    }

    for week, days in course_weeks.items():
        for day, topic in days.items():
            if topic == "Holiday (Off)":
                status = "Holiday"
            else:
                status = attendance_map.get(day, "Not Completed")
            rows.append((week, day, topic, status))
    return rows


def reset_all_data():
    """Delete all student, attendance and fee records, while keeping the admin account."""
    cur.execute("DELETE FROM attendance")
    cur.execute("DELETE FROM fees")
    cur.execute("DELETE FROM students")
    conn.commit()


def build_professional_pdf(title, subtitle, student_name, roll_no, rows, footer_extra=""):
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36
    )
    styles = getSampleStyleSheet()
    title_style = styles["Title"]
    heading_style = styles["Heading2"]
    normal_style = styles["Normal"]

    table = Table(rows, colWidths=[210, 230])
    table.setStyle(TableStyle([
        ("GRID", (0,0), (-1,-1), 0.8, colors.HexColor("#1F2937")),
        ("BACKGROUND", (0,0), (0,-1), colors.HexColor("#E8EEF7")),
        ("TEXTCOLOR", (0,0), (0,-1), colors.HexColor("#111827")),
        ("FONTNAME", (0,0), (-1,-1), "Helvetica"),
        ("FONTNAME", (0,0), (0,-1), "Helvetica-Bold"),
        ("FONTSIZE", (0,0), (-1,-1), 10),
        ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
        ("TOPPADDING", (0,0), (-1,-1), 8),
        ("BOTTOMPADDING", (0,0), (-1,-1), 8),
    ]))

    elements = [
        Paragraph("<b>MR. JK LEARNING SPACE</b>", title_style),
        Paragraph(f"Digital Marketing Course<br/><b>{title}</b>", heading_style),
        Spacer(1, 8),
        Paragraph(
            f"<b>Student:</b> {student_name} &nbsp;&nbsp;&nbsp; "
            f"<b>Roll No:</b> {roll_no}",
            normal_style
        ),
        Spacer(1, 18),
        table,
        Spacer(1, 22),
        Paragraph(
            "MR. JK Learning Space | Digital Marketing Course<br/>"
            "Phone: 03705504195 / 03409005753<br/>"
            "Email: jklearningspace@gmail.com<br/>"
            "Address: Tahsil Gadezai, Buner<br/>"
            f"{footer_extra}",
            normal_style
        )
    ]
    doc.build(elements)
    return buffer.getvalue()

st.title("🎓 MR. JK Learning Space")
st.subheader("Digital Marketing Course")

if not st.session_state.login:
    st.subheader("🔐 Login")
    login_type = st.selectbox("Select Login Type", ["Admin", "Student"])
    username = st.text_input("Username / Roll No")
    password = st.text_input("Password", type="password")

    if st.button("🔐 Login"):
        if login_type == "Admin":
            admin = cur.execute(
                "SELECT * FROM admin WHERE username=? AND password=?",
                (username, password)
            ).fetchone()
            if admin:
                st.session_state.login = True
                st.session_state.role = "Admin"
                st.rerun()
            else:
                st.error("❌ Invalid Admin Login")
        else:
            student = cur.execute(
                "SELECT * FROM students WHERE roll_no=? AND password=?",
                (username, password)
            ).fetchone()
            if student:
                st.session_state.login = True
                st.session_state.role = "Student"
                st.session_state.student_roll = student[2]
                st.rerun()
            else:
                st.error("❌ Invalid Student Login")

elif st.session_state.role == "Admin":
    st.sidebar.title("📌 Admin Menu")
    menu = st.sidebar.selectbox("Select Menu", [
        "🏠 Dashboard","👨‍🎓 Add Student","👥 Students List","✏️ Edit Student",
        "📚 Course Roadmap","📅 Attendance","📈 Course Progress",
        "📄 Student Report","💰 Fee Management","🤖 AI Course Assistant","🚪 Logout"
    ])

    if menu == "🏠 Dashboard":
        st.title("🏠 Admin Dashboard")
        total_students = cur.execute("SELECT COUNT(*) FROM students").fetchone()[0]
        total_fee = cur.execute("""
            SELECT COALESCE(SUM(total_fee),0)
            FROM (
                SELECT roll_no, MAX(total_fee) AS total_fee
                FROM fees
                GROUP BY roll_no
            )
        """).fetchone()[0]
        total_paid = cur.execute("SELECT COALESCE(SUM(paid_fee),0) FROM fees").fetchone()[0]
        total_remaining = max(total_fee - total_paid, 0)

        a,b,c,d = st.columns(4)
        a.metric("👨‍🎓 Total Students", total_students)
        b.metric("📚 Total Classes", TOTAL_CLASSES)
        c.metric("📅 Total Days", TOTAL_DAYS)
        d.metric("🎓 Weeks", 12)

        st.subheader("💰 Fee Overview")
        f1,f2,f3 = st.columns(3)
        f1.metric("💰 Total Course Fees", f"Rs. {total_fee:,}")
        f2.metric("✅ Total Received", f"Rs. {total_paid:,}")
        f3.metric("⏳ Total Remaining", f"Rs. {total_remaining:,}")

        st.divider()
        st.subheader("⚡ Quick Admin Actions")
        st.info("Use Fee Management for payments, Fee Report PDF and receipts. Use Student Report for course progress and attendance only.")

        st.subheader("⚠️ Data Management")
        st.warning("Reset All Data will permanently delete ALL students, attendance records and fee records. The admin account will remain.")
        if "confirm_reset" not in st.session_state:
            st.session_state.confirm_reset = False

        if st.button("🗑️ Reset All Data"):
            st.session_state.confirm_reset = True

        if st.session_state.confirm_reset:
            st.error("⚠️ Are you sure? This action cannot be undone.")
            r1, r2 = st.columns(2)
            with r1:
                if st.button("❌ Cancel Reset"):
                    st.session_state.confirm_reset = False
                    st.rerun()
            with r2:
                if st.button("🔴 YES, DELETE ALL DATA"):
                    reset_all_data()
                    st.session_state.confirm_reset = False
                    st.success("✅ All student, attendance and fee data deleted. Admin account kept.")
                    st.rerun()

    elif menu == "👨‍🎓 Add Student":
        st.title("👨‍🎓 Add New Student")
        name = st.text_input("Student Name")
        roll_no = st.text_input("Roll No")
        password = st.text_input("Student Password", type="password")
        phone = st.text_input("Phone Number")
        email = st.text_input("Email")
        if st.button("💾 Save Student"):
            if not name or not roll_no or not password:
                st.warning("⚠️ Name, Roll No and Password are required.")
            else:
                try:
                    cur.execute("""INSERT INTO students
                        (name,roll_no,password,phone,email) VALUES (?,?,?,?,?)""",
                        (name,roll_no,password,phone,email))
                    conn.commit()
                    st.success("✅ Student Added Successfully")
                except sqlite3.IntegrityError:
                    st.error("❌ This Roll No already exists.")

    elif menu == "👥 Students List":
        st.title("👥 All Students Details")
        students = cur.execute(
            "SELECT name,roll_no,password,phone,email FROM students ORDER BY roll_no"
        ).fetchall()
        if students:
            for s in students:
                with st.container(border=True):
                    st.write(f"👤 **Name:** {s[0]}")
                    st.write(f"🎫 **Roll No:** {s[1]}")
                    st.write(f"🔐 **Password:** {s[2]}")
                    st.write(f"📱 **Phone:** {s[3]}")
                    st.write(f"📧 **Email:** {s[4]}")
        else:
            st.warning("No Students Found")

    elif menu == "✏️ Edit Student":
        st.title("✏️ Edit Student Details")
        students = cur.execute(
            "SELECT name,roll_no,password,phone,email FROM students ORDER BY roll_no"
        ).fetchall()
        if students:
            options = [f"{s[1]} - {s[0]}" for s in students]
            selected = st.selectbox("Select Student", options)
            old_roll = selected.split(" - ", 1)[0].strip()
            student = cur.execute(
                "SELECT name,roll_no,password,phone,email FROM students WHERE roll_no=?",
                (old_roll,)
            ).fetchone()
            if student:
                name = st.text_input("Name", value=student[0])
                new_roll = st.text_input("Roll No", value=student[1])
                password = st.text_input("Password", value=student[2])
                phone = st.text_input("Phone", value=student[3])
                email = st.text_input("Email", value=student[4])
                x,y = st.columns(2)
                with x:
                    if st.button("💾 Update Student"):
                        try:
                            cur.execute("""UPDATE students SET name=?,roll_no=?,password=?,phone=?,email=?
                                           WHERE roll_no=?""",
                                        (name,new_roll,password,phone,email,old_roll))
                            conn.commit()
                            st.success("✅ Student Updated Successfully")
                            st.rerun()
                        except sqlite3.IntegrityError:
                            st.error("❌ New Roll No already exists.")
                with y:
                    if st.button("🗑 Delete Student"):
                        cur.execute("DELETE FROM attendance WHERE roll_no=?", (old_roll,))
                        cur.execute("DELETE FROM fees WHERE roll_no=?", (old_roll,))
                        cur.execute("DELETE FROM students WHERE roll_no=?", (old_roll,))
                        conn.commit()
                        st.success("✅ Student Deleted Successfully")
                        st.rerun()
        else:
            st.warning("No Students Found")

    elif menu == "📚 Course Roadmap":
        st.title("📚 Digital Marketing Course Roadmap")
        st.info(f"🎓 12 Weeks | 📅 {TOTAL_DAYS} Days | 📚 {TOTAL_CLASSES} Classes")
        for week, days in course_weeks.items():
            with st.expander(f"📌 {week}"):
                for day, topic in days.items():
                    st.write(f"📅 **{day}** — {topic}")

    elif menu == "📅 Attendance":
        st.title("📅 Attendance Management")
        students = cur.execute("SELECT name,roll_no FROM students ORDER BY roll_no").fetchall()

        if students:
            options = [f"{s[1]} - {s[0]}" for s in students]
            selected = st.selectbox("Select Student", options)
            roll_no = selected.split(" - ", 1)[0]
            student_name = selected.split(" - ", 1)[1]

            day_number = st.selectbox("Select Course Day", range(1, TOTAL_DAYS + 1))
            day_name = f"Day {day_number}"
            topic = topic_for_day(day_name)

            st.info(f"📅 {day_name}")
            st.success(f"📖 Topic: {topic}")

            if topic == "Holiday (Off)":
                st.warning("🏖 Holiday - Attendance Not Required")
            else:
                status = st.radio("Attendance Status", ["Present", "Absent", "Leave"])

                if st.button("✅ Save Attendance"):
                    cur.execute("DELETE FROM attendance WHERE roll_no=? AND day=?", (roll_no, day_name))
                    cur.execute(
                        """INSERT INTO attendance
                           (roll_no,date,day,topic,status)
                           VALUES (?,?,?,?,?)""",
                        (roll_no, str(date.today()), day_name, topic, status)
                    )
                    conn.commit()
                    st.success("✅ Attendance Saved Successfully")
                    st.rerun()

            st.divider()
            st.subheader("📋 Attendance Summary")

            records = cur.execute(
                """SELECT date,day,topic,status FROM attendance
                   WHERE roll_no=? ORDER BY id DESC""",
                (roll_no,)
            ).fetchall()

            present = sum(1 for r in records if r[3] == "Present" and r[2] != "Holiday (Off)")
            absent = sum(1 for r in records if r[3] == "Absent" and r[2] != "Holiday (Off)")
            leave = sum(1 for r in records if r[3] == "Leave" and r[2] != "Holiday (Off)")
            marked = present + absent + leave
            attendance_pct = (present / marked * 100) if marked else 0

            a,b,c,d = st.columns(4)
            a.metric("✅ Present", present)
            b.metric("❌ Absent", absent)
            c.metric("📝 Leave", leave)
            d.metric("📊 Attendance", f"{attendance_pct:.1f}%")

            for r in records:
                st.write(f"📅 **{r[1]}** | 📖 {r[2]} | **{r[3]}** | {r[0]}")

            if st.button("📄 Generate Attendance PDF"):
                pdf_rows = [["Date", "Day", "Topic", "Status"]]
                for r in records:
                    if r[3] in ("Present", "Absent", "Leave"):
                        pdf_rows.append([r[0], r[1], r[2], r[3]])

                buffer = io.BytesIO()
                doc = SimpleDocTemplate(
                    buffer, rightMargin=24, leftMargin=24,
                    topMargin=32, bottomMargin=32
                )
                styles = getSampleStyleSheet()
                elements = [
                    Paragraph("<b>MR. JK LEARNING SPACE</b>", styles["Title"]),
                    Paragraph("Digital Marketing Course<br/><b>ATTENDANCE REPORT</b>", styles["Heading2"]),
                    Spacer(1, 8),
                    Paragraph(f"<b>Student:</b> {student_name} &nbsp;&nbsp; <b>Roll No:</b> {roll_no}", styles["Normal"]),
                    Spacer(1, 12),
                    Paragraph(
                        f"<b>Present:</b> {present} &nbsp;&nbsp; <b>Absent:</b> {absent} &nbsp;&nbsp; "
                        f"<b>Leave:</b> {leave} &nbsp;&nbsp; <b>Attendance:</b> {attendance_pct:.1f}%",
                        styles["Normal"]
                    ),
                    Spacer(1, 15)
                ]
                table = build_attendance_table(pdf_rows, [75, 48, 365, 70])
                table.setStyle(TableStyle([
                    ("GRID", (0,0), (-1,-1), 0.5, colors.black),
                    ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#DCE6F1")),
                    ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
                    ("FONTSIZE", (0,0), (-1,-1), 7.5),
                    ("VALIGN", (0,0), (-1,-1), "TOP"),
                    ("TOPPADDING", (0,0), (-1,-1), 5),
                    ("BOTTOMPADDING", (0,0), (-1,-1), 5),
                ]))
                elements.append(table)
                elements.append(Spacer(1, 18))
                elements.append(Paragraph(
                    "Only Present, Absent and Leave classes are shown.",
                    styles["Normal"]
                ))
                doc.build(elements)
                pdf = buffer.getvalue()

                st.download_button(
                    "⬇️ Download Attendance PDF",
                    data=pdf,
                    file_name=f"{roll_no}_Detailed_Attendance.pdf",
                    mime="application/pdf"
                )
        else:
            st.warning("No Students Found")

    elif menu == "📈 Course Progress":
        st.title("📈 Course Progress & Attendance")

        students = cur.execute(
            "SELECT name,roll_no FROM students ORDER BY roll_no"
        ).fetchall()

        if students:
            selected = st.selectbox(
                "Select Student",
                [f"{s[1]} - {s[0]}" for s in students],
                key="progress_student"
            )
            roll_no = selected.split(" - ", 1)[0]
            student_name = selected.split(" - ", 1)[1]

            rows, latest_day = get_simple_progress_rows(roll_no)
            active_rows = [r for r in rows if r[2] != "Holiday (Off)"]

            present = sum(1 for r in active_rows if r[3] == "Present")
            absent = sum(1 for r in active_rows if r[3] == "Absent")
            leave = sum(1 for r in active_rows if r[3] == "Leave")
            recorded = present + absent + leave
            remaining = max(TOTAL_CLASSES - recorded, 0)
            progress = min(present / TOTAL_CLASSES, 1.0) if TOTAL_CLASSES else 0
            attendance_pct = present / recorded * 100 if recorded else 0

            a,b,c,d,e = st.columns(5)
            a.metric("✅ Present", present)
            b.metric("❌ Absent", absent)
            c.metric("📝 Leave", leave)
            d.metric("⏳ Remaining", remaining)
            e.metric("📊 Progress", f"{progress*100:.1f}%")
            st.progress(progress)

            st.info(
                f"Recorded Classes: {recorded}/{TOTAL_CLASSES} | "
                f"Attendance: {attendance_pct:.1f}% | "
                f"Remaining: {remaining}"
            )

            # Only classes for which attendance has actually been entered.
            marked_rows = get_marked_attendance_rows(roll_no)

            st.subheader("📚 Attendance Topic Details")
            if marked_rows:
                st.dataframe(
                    marked_rows,
                    column_config={
                        0: "Date", 1: "Day", 2: "Topic", 3: "Status"
                    },
                    hide_index=True,
                    use_container_width=True
                )
            else:
                st.info("No attendance has been marked yet.")

            if st.button("📄 Download Course Progress + Attendance PDF", key="admin_progress_pdf"):
                pdf_rows = [["Date", "Day", "Topic", "Status"]] + marked_rows
                buffer = io.BytesIO()
                doc = SimpleDocTemplate(
                    buffer, rightMargin=25, leftMargin=25,
                    topMargin=30, bottomMargin=30
                )
                styles = getSampleStyleSheet()
                elements = [
                    Paragraph("<b>MR. JK LEARNING SPACE</b>", styles["Title"]),
                    Paragraph(
                        "Digital Marketing Course<br/><b>COURSE PROGRESS & ATTENDANCE REPORT</b>",
                        styles["Heading2"]
                    ),
                    Spacer(1, 8),
                    Paragraph(
                        f"<b>Student:</b> {student_name} &nbsp;&nbsp;"
                        f"<b>Roll No:</b> {roll_no}", styles["Normal"]
                    ),
                    Spacer(1, 8),
                    Paragraph(
                        f"<b>Total Classes:</b> {TOTAL_CLASSES} &nbsp;&nbsp;"
                        f"<b>Recorded:</b> {recorded} &nbsp;&nbsp;"
                        f"<b>Present:</b> {present} &nbsp;&nbsp;"
                        f"<b>Absent:</b> {absent} &nbsp;&nbsp;"
                        f"<b>Leave:</b> {leave}", styles["Normal"]
                    ),
                    Spacer(1, 7),
                    Paragraph(
                        f"<b>Remaining Classes:</b> {remaining} &nbsp;&nbsp;"
                        f"<b>Course Progress:</b> {progress*100:.1f}% &nbsp;&nbsp;"
                        f"<b>Attendance:</b> {attendance_pct:.1f}%", styles["Normal"]
                    ),
                    Spacer(1, 12),
                    Paragraph("<b>Attendance Details</b>", styles["Heading3"]),
                    Spacer(1, 6)
                ]

                if marked_rows:
                    table = build_attendance_table(pdf_rows, [75, 48, 365, 70])
                    table.setStyle(TableStyle([
                        ("GRID", (0,0), (-1,-1), 0.4, colors.black),
                        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#DCE6F1")),
                        ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
                        ("FONTSIZE", (0,0), (-1,-1), 8),
                        ("VALIGN", (0,0), (-1,-1), "TOP"),
                        ("TOPPADDING", (0,0), (-1,-1), 5),
                        ("BOTTOMPADDING", (0,0), (-1,-1), 5),
                    ]))
                    elements.append(table)
                else:
                    elements.append(Paragraph("No attendance has been marked yet.", styles["Normal"]))

                elements += [
                    Spacer(1, 12),
                    Paragraph(
                        "Only Present, Absent and Leave classes are shown.",
                        styles["Normal"]
                    ),
                    Spacer(1, 8),
                    Paragraph(
                        "MR. JK Learning Space | Digital Marketing Course<br/>"
                        "Phone: 03705504195 / 03409005753<br/>"
                        "Email: jklearningspace@gmail.com<br/>"
                        "Address: Tahsil Gadezai, Buner", styles["Normal"]
                    )
                ]
                doc.build(elements)
                st.download_button(
                    "⬇️ Download Course Progress + Attendance PDF",
                    data=buffer.getvalue(),
                    file_name=f"{roll_no}_Course_Progress_Attendance.pdf",
                    mime="application/pdf",
                    key="admin_progress_download"
                )
        else:
            st.warning("No Students Found")

    elif menu == "📄 Student Report":
        st.title("📄 Student Course Report")

        students = cur.execute(
            "SELECT name,roll_no,phone,email FROM students ORDER BY roll_no"
        ).fetchall()

        if students:
            selected = st.selectbox(
                "Select Student",
                [f"{s[1]} - {s[0]}" for s in students],
                key="final_report_student"
            )
            roll_no = selected.split(" - ", 1)[0]
            student = cur.execute(
                "SELECT name,roll_no,phone,email FROM students WHERE roll_no=?",
                (roll_no,)
            ).fetchone()
            student_name = student[0]

            rows, latest_day = get_simple_progress_rows(roll_no)
            active_rows = [r for r in rows if r[2] != "Holiday (Off)"]
            present = sum(1 for r in active_rows if r[3] == "Present")
            absent = sum(1 for r in active_rows if r[3] == "Absent")
            leave = sum(1 for r in active_rows if r[3] == "Leave")
            recorded = present + absent + leave
            remaining = max(TOTAL_CLASSES - recorded, 0)
            progress = min(present / TOTAL_CLASSES, 1.0) if TOTAL_CLASSES else 0
            attendance_pct = present / recorded * 100 if recorded else 0

            marked_rows = get_marked_attendance_rows(roll_no)

            a,b,c,d,e = st.columns(5)
            a.metric("✅ Present", present)
            b.metric("❌ Absent", absent)
            c.metric("📝 Leave", leave)
            d.metric("⏳ Remaining", remaining)
            e.metric("📊 Progress", f"{progress*100:.1f}%")
            st.progress(progress)

            st.info(
                f"Recorded Classes: {recorded}/{TOTAL_CLASSES} | "
                f"Attendance: {attendance_pct:.1f}%"
            )

            st.subheader("📚 Course Progress & Attendance")
            if marked_rows:
                st.dataframe(
                    marked_rows,
                    column_config={0:"Date",1:"Day",2:"Topic",3:"Status"},
                    hide_index=True,
                    use_container_width=True
                )
            else:
                st.info("No attendance has been marked yet.")

            if st.button("📄 Download Student Progress + Attendance PDF", key="final_report_pdf"):
                pdf_rows = [["Date", "Day", "Topic", "Status"]] + marked_rows
                buffer = io.BytesIO()
                doc = SimpleDocTemplate(
                    buffer, rightMargin=25, leftMargin=25,
                    topMargin=30, bottomMargin=30
                )
                styles = getSampleStyleSheet()
                elements = [
                    Paragraph("<b>MR. JK LEARNING SPACE</b>", styles["Title"]),
                    Paragraph(
                        "Digital Marketing Course<br/><b>STUDENT COURSE PROGRESS & ATTENDANCE REPORT</b>",
                        styles["Heading2"]
                    ),
                    Spacer(1,8),
                    Paragraph(
                        f"<b>Student:</b> {student_name} &nbsp;&nbsp;"
                        f"<b>Roll No:</b> {roll_no}", styles["Normal"]
                    ),
                    Spacer(1,8),
                    Paragraph(
                        f"<b>Total Classes:</b> {TOTAL_CLASSES} &nbsp;&nbsp;"
                        f"<b>Recorded:</b> {recorded} &nbsp;&nbsp;"
                        f"<b>Present:</b> {present} &nbsp;&nbsp;"
                        f"<b>Absent:</b> {absent} &nbsp;&nbsp;"
                        f"<b>Leave:</b> {leave}", styles["Normal"]
                    ),
                    Spacer(1,7),
                    Paragraph(
                        f"<b>Remaining:</b> {remaining} &nbsp;&nbsp;"
                        f"<b>Course Progress:</b> {progress*100:.1f}% &nbsp;&nbsp;"
                        f"<b>Attendance:</b> {attendance_pct:.1f}%", styles["Normal"]
                    ),
                    Spacer(1,12),
                    Paragraph("<b>Attendance Details</b>", styles["Heading3"]),
                    Spacer(1,6)
                ]
                if marked_rows:
                    table=build_attendance_table(pdf_rows, [75, 48, 365, 70])
                    table.setStyle(TableStyle([
                        ("GRID",(0,0),(-1,-1),0.4,colors.black),
                        ("BACKGROUND",(0,0),(-1,0),colors.HexColor("#DCE6F1")),
                        ("FONTNAME",(0,0),(-1,0),"Helvetica-Bold"),
                        ("FONTSIZE",(0,0),(-1,-1),8),
                        ("VALIGN",(0,0),(-1,-1),"TOP"),
                        ("TOPPADDING",(0,0),(-1,-1),5),
                        ("BOTTOMPADDING",(0,0),(-1,-1),5),
                    ]))
                    elements.append(table)
                else:
                    elements.append(Paragraph("No attendance has been marked yet.",styles["Normal"]))
                elements += [
                    Spacer(1,12),
                    Paragraph(
                        "Only Present, Absent and Leave classes are shown.",
                        styles["Normal"]
                    ),
                    Spacer(1,8),
                    Paragraph(
                        "MR. JK Learning Space | Digital Marketing Course<br/>"
                        "Phone: 03705504195 / 03409005753<br/>"
                        "Email: jklearningspace@gmail.com<br/>"
                        "Address: Tahsil Gadezai, Buner", styles["Normal"]
                    )
                ]
                doc.build(elements)
                st.download_button(
                    "⬇️ Download Student Progress + Attendance PDF",
                    data=buffer.getvalue(),
                    file_name=f"{roll_no}_Student_Progress_Attendance.pdf",
                    mime="application/pdf",
                    key="final_report_download"
                )
        else:
            st.warning("No Students Found")

    elif menu == "💰 Fee Management":
        st.title("💰 Student Fee Management")
        students = cur.execute("SELECT name,roll_no FROM students ORDER BY roll_no").fetchall()
        if students:
            selected = st.selectbox("Select Student",[f"{s[1]} - {s[0]}" for s in students])
            roll_no, student_name = selected.split(" - ",1)
            payment_date = st.date_input("Payment Date")
            total_fee_input = st.number_input("Total Course Fee",min_value=0,step=500)
            paid_fee = st.number_input("Paid Fee",min_value=0,step=500)
            payment_method = st.selectbox("Payment Method",["Cash","Easypaisa","JazzCash","Bank Transfer"])

            if st.button("💾 Save Fee"):
                old = cur.execute(
                    "SELECT MAX(total_fee),COALESCE(SUM(paid_fee),0) FROM fees WHERE roll_no=?",
                    (roll_no,)
                ).fetchone()
                total_fee = old[0] or total_fee_input
                total_paid = (old[1] or 0) + paid_fee
                remaining = total_fee - total_paid
                status = "Paid" if remaining <= 0 else ("Pending" if total_paid == 0 else "Partial")
                cur.execute("""INSERT INTO fees
                    (roll_no,total_fee,paid_fee,remaining_fee,payment_date,payment_method,status)
                    VALUES (?,?,?,?,?,?,?)""",
                    (roll_no,total_fee,paid_fee,remaining,str(payment_date),payment_method,status))
                conn.commit()
                st.success("✅ Fee Saved Successfully")
                st.rerun()

            summary = cur.execute(
                "SELECT COALESCE(MAX(total_fee),0),COALESCE(SUM(paid_fee),0) FROM fees WHERE roll_no=?",
                (roll_no,)
            ).fetchone()
            total_fee,total_paid = summary
            remaining = total_fee-total_paid
            if total_fee:
                status = "Paid" if remaining <= 0 else ("Pending" if total_paid == 0 else "Partial")
                a,b,c,d=st.columns(4)
                a.metric("💰 Total Course Fee",f"Rs. {total_fee:,}")
                b.metric("✅ Total Paid",f"Rs. {total_paid:,}")
                c.metric("⏳ Remaining Fee",f"Rs. {max(remaining,0):,}")
                d.metric("📌 Status",status)

                if remaining <= 0:
                    st.success("🎉 Fee Fully Paid")
                else:
                    st.warning(f"⏳ Rs. {remaining:,} fee is still remaining.")

                st.subheader("💳 Payment History")
                records = cur.execute("""SELECT id,paid_fee,payment_date,payment_method,status
                    FROM fees WHERE roll_no=? ORDER BY id DESC""",(roll_no,)).fetchall()
                for fee in records:
                    x,y=st.columns([6,1])
                    with x:
                        st.write(f"📅 {fee[2]} | 💰 Rs. {fee[1]} | 💳 {fee[3]} | 📌 {fee[4]}")
                    with y:
                        if st.button("🗑",key=f"delete_fee_{fee[0]}"):
                            cur.execute("DELETE FROM fees WHERE id=?",(fee[0],))
                            conn.commit()
                            st.rerun()

                if st.button("📄 Generate Fee Receipt PDF"):
                    buffer=io.BytesIO()
                    doc=SimpleDocTemplate(buffer,rightMargin=40,leftMargin=40,topMargin=40,bottomMargin=40)
                    styles=getSampleStyleSheet()
                    data=[["Student Name",student_name],["Roll No",roll_no],
                          ["Payment Date",str(payment_date)],["Payment Method",payment_method],
                          ["Total Course Fee",f"Rs. {total_fee}"],["Total Paid",f"Rs. {total_paid}"],
                          ["Remaining",f"Rs. {remaining}"],["Status",status]]
                    table=Table(data,colWidths=[180,250])
                    table.setStyle(TableStyle([
                        ("GRID",(0,0),(-1,-1),1,colors.black),
                        ("BACKGROUND",(0,0),(0,-1),colors.lightgrey),
                        ("FONTNAME",(0,0),(-1,-1),"Helvetica-Bold"),
                        ("BOTTOMPADDING",(0,0),(-1,-1),10)
                    ]))
                    elements=[Paragraph("<b>MR. JK LEARNING SPACE</b>",styles["Title"]),
                              Paragraph("Digital Marketing Course<br/><b>FEE RECEIPT</b>",styles["Heading2"]),
                              Spacer(1,25),table,Spacer(1,30),
                              Paragraph("MR. JK Learning Space<br/>Phone: 03705504195 / 03409005753<br/>"
                                        "Email: jklearningspace@gmail.com<br/>Address: Tahsil Gadezai, Buner",
                                        styles["Normal"])]
                    doc.build(elements)
                    st.download_button("⬇️ Download Fee Receipt PDF",buffer.getvalue(),
                                       file_name=f"{roll_no}_Fee_Receipt.pdf",mime="application/pdf")

                st.divider()
                if st.button("📄 Generate Fee Report PDF", key=f"fee_report_{roll_no}"):
                    fee_pdf = build_fee_pdf(student_name, roll_no)
                    st.download_button(
                        "⬇️ Download Fee Report PDF",
                        data=fee_pdf,
                        file_name=f"{roll_no}_Fee_Report.pdf",
                        mime="application/pdf",
                        key=f"fee_report_download_{roll_no}"
                    )
        else:
            st.warning("No Students Found")

    elif menu == "💰 My Fee & Receipt":
        st.title("💰 My Fee & Receipt")

        roll_no = st.session_state.student_roll
        student = cur.execute(
            "SELECT name FROM students WHERE roll_no=?",
            (roll_no,)
        ).fetchone()

        if student:
            student_name = student[0]

            fee_row = cur.execute(
                """SELECT
                       COALESCE(MAX(total_fee),0),
                       COALESCE(SUM(paid_fee),0)
                   FROM fees
                   WHERE roll_no=?""",
                (roll_no,)
            ).fetchone()

            total_fee = fee_row[0] or 0
            total_paid = fee_row[1] or 0
            remaining_fee = max(total_fee - total_paid, 0)

            fee_status = (
                "No Fee Record" if total_fee <= 0
                else "Paid" if remaining_fee <= 0
                else "Pending" if total_paid <= 0
                else "Partial"
            )

            c1,c2,c3,c4 = st.columns(4)
            c1.metric("Total Fee", f"Rs. {total_fee:,}")
            c2.metric("Paid", f"Rs. {total_paid:,}")
            c3.metric("Remaining", f"Rs. {remaining_fee:,}")
            c4.metric("Status", fee_status)

            if st.button("📄 Download Separate Fee PDF"):
                fee_pdf = build_fee_pdf(student_name, roll_no)
                st.download_button(
                    "⬇️ Download Fee Report PDF",
                    data=fee_pdf,
                    file_name=f"{roll_no}_Fee_Report.pdf",
                    mime="application/pdf"
                )

            if st.button("🧾 Download My Fee Receipt"):
                latest = cur.execute(
                    """SELECT payment_date, paid_fee, payment_method
                       FROM fees
                       WHERE roll_no=?
                       ORDER BY id DESC LIMIT 1""",
                    (roll_no,)
                ).fetchone()

                payment_date = latest[0] if latest else "-"
                paid_amount = latest[1] if latest else 0
                method = latest[2] if latest else "-"

                buffer = io.BytesIO()
                doc = SimpleDocTemplate(
                    buffer,
                    rightMargin=40, leftMargin=40,
                    topMargin=40, bottomMargin=40
                )
                styles = getSampleStyleSheet()

                elements = [
                    Paragraph("<b>MR. JK LEARNING SPACE</b>", styles["Title"]),
                    Paragraph(
                        "Digital Marketing Course<br/><b>FEE RECEIPT</b>",
                        styles["Heading2"]
                    ),
                    Spacer(1, 20)
                ]

                receipt_data = [
                    ["Student Name", student_name],
                    ["Roll No", roll_no],
                    ["Payment Date", str(payment_date)],
                    ["Payment Method", str(method)],
                    ["Total Course Fee", f"Rs. {total_fee:,}"],
                    ["Paid Amount", f"Rs. {paid_amount:,}"],
                    ["Total Paid", f"Rs. {total_paid:,}"],
                    ["Remaining Amount", f"Rs. {remaining_fee:,}"],
                    ["Status", fee_status],
                ]

                table = Table(
                    receipt_data,
                    colWidths=[190,240]
                )
                table.setStyle(TableStyle([
                    ("GRID", (0,0), (-1,-1), 0.6, colors.black),
                    ("BACKGROUND", (0,0), (0,-1),
                     colors.HexColor("#DCE6F1")),
                    ("FONTNAME", (0,0), (0,-1),
                     "Helvetica-Bold"),
                    ("FONTSIZE", (0,0), (-1,-1), 9),
                    ("TOPPADDING", (0,0), (-1,-1), 8),
                    ("BOTTOMPADDING", (0,0), (-1,-1), 8),
                ]))
                elements.append(table)
                elements.append(Spacer(1, 30))
                elements.append(
                    Paragraph(
                        "MR. JK Learning Space | Digital Marketing Course<br/>"
                        "Phone: 03705504195 / 03409005753<br/>"
                        "Email: jklearningspace@gmail.com<br/>"
                        "Address: Tahsil Gadezai, Buner",
                        styles["Normal"]
                    )
                )
                elements.append(Spacer(1, 30))

                sign = Table(
                    [
                        ["Student Signature", "Administrator Signature"],
                        ["__________________", "__________________"]
                    ],
                    colWidths=[215,215]
                )
                sign.setStyle(
                    TableStyle([
                        ("ALIGN", (0,0), (-1,-1), "CENTER")
                    ])
                )
                elements.append(sign)

                doc.build(elements)

                st.download_button(
                    "⬇️ Download My Fee Receipt",
                    data=buffer.getvalue(),
                    file_name=f"{roll_no}_Fee_Receipt.pdf",
                    mime="application/pdf"
                )
        else:
            st.warning("Student record not found.")


    elif menu == "🤖 AI Course Assistant":
        st.title("🤖 AI Course Assistant")
        st.write("Ask anything about the Digital Marketing Course.")

        question = st.text_area(
            "Enter your question",
            placeholder="Example: What is YouTube Marketing?"
        )

        if st.button("💬 Get Answer"):
            if question.strip():
                answer, error = ask_course_ai(question, [])
                if error:
                    st.error(error)
                else:
                    st.markdown(answer)
            else:
                st.warning("Please enter a question.")

    elif menu == "🚪 Logout":
        st.session_state.clear()
        st.rerun()

elif st.session_state.role == "Student":
    st.sidebar.title("🎓 Student Menu")
    student_menu = st.sidebar.selectbox("Select Menu",
        ["🏠 Dashboard","📚 Course Roadmap","📅 My Attendance","📈 My Progress","📄 My Report",
        "💰 My Fee & Receipt","🤖 AI Course Assistant","🚪 Logout"])
    student_roll = st.session_state.student_roll
    student_data = cur.execute(
        "SELECT name,roll_no,phone,email FROM students WHERE roll_no=?",
        (student_roll,)
    ).fetchone()

    if student_menu == "🏠 Dashboard":
        st.title("🎓 Student Dashboard")
        if student_data:
            st.success(f"Welcome {student_data[0]} 🎓")
            st.write(f"🎫 Roll No: {student_data[1]}")
            st.write(f"📱 Phone: {student_data[2]}")
            st.write(f"📧 Email: {student_data[3]}")

    elif student_menu == "📚 Course Roadmap":
        st.title("📚 Course Roadmap")
        st.info(f"12 Weeks | {TOTAL_DAYS} Days | {TOTAL_CLASSES} Classes")
        for week,days in course_weeks.items():
            with st.expander(week):
                for day,topic in days.items():
                    st.write(f"📅 **{day}** — {topic}")

    elif student_menu == "📅 My Attendance":
        st.title("📅 My Attendance")
        records=cur.execute("""SELECT date,day,topic,status FROM attendance
                               WHERE roll_no=? ORDER BY id DESC""",(student_roll,)).fetchall()
        if records:
            for r in records:
                st.write(f"📅 {r[0]} | 📚 {r[1]} | {r[2]} | **{r[3]}**")
        else:
            st.info("No attendance records found.")

    elif student_menu == "📈 My Progress":
        st.title("📈 My Course Progress")
        completed,remaining,progress=progress_data(student_roll)
        a,b,c=st.columns(3)
        a.metric("✅ Completed",f"{completed}/{TOTAL_CLASSES}")
        b.metric("⏳ Remaining",remaining)
        c.metric("📊 Progress",f"{progress*100:.1f}%")
        st.progress(progress)
        if completed>=TOTAL_CLASSES:
            st.success("🎓 Course Completed")
        else:
            st.info(f"📚 {remaining} classes remaining.")

    elif student_menu == "📄 My Report":
        st.title("📄 My Course Progress & Attendance Report")

        if not student_data:
            st.warning("Student record not found.")
        else:
            student_name = student_data[0]

            roadmap_rows, latest_day = get_simple_progress_rows(student_roll)
            active_rows = [r for r in roadmap_rows if r[2] != "Holiday (Off)"]

            present = sum(1 for r in active_rows if r[3] == "Present")
            absent = sum(1 for r in active_rows if r[3] == "Absent")
            leave = sum(1 for r in active_rows if r[3] == "Leave")
            not_completed = sum(1 for r in active_rows if r[3] == "Not Completed")
            total_active = len(active_rows)
            progress = (present / total_active) if total_active else 0
            marked = present + absent + leave
            attendance_pct = (present / marked * 100) if marked else 0

            # Only classes that have an attendance result are shown here.
            # Not Completed classes are intentionally hidden from the table.
            marked_rows = get_marked_attendance_rows(student_roll)

            st.subheader("📊 Course Progress & Attendance")
            a,b,c,d,e = st.columns(5)
            a.metric("✅ Present", present)
            b.metric("❌ Absent", absent)
            c.metric("📝 Leave", leave)
            d.metric("⏳ Remaining", not_completed)
            e.metric("📈 Progress", f"{progress*100:.1f}%")
            st.progress(progress)

            st.info(
                f"Attendance: {attendance_pct:.1f}% | "
                f"Completed: {present}/{total_active} | "
                f"Remaining: {not_completed}"
            )

            st.subheader("📚 Attendance Topic Details")
            if marked_rows:
                st.dataframe(
                    marked_rows,
                    column_config={
                        0: "Date",
                        1: "Day",
                        2: "Topic",
                        3: "Attendance Status",
                    },
                    hide_index=True,
                    use_container_width=True
                )
            else:
                st.info("No attendance has been marked yet.")

            # ----------------------------------------------------------
            # SIMPLE COURSE PROGRESS + ATTENDANCE PDF
            # Only marked attendance rows are included.
            # ----------------------------------------------------------
            if st.button("📄 Generate Course Progress + Attendance PDF"):
                pdf_rows = [["Date", "Day", "Topic", "Status"]] + marked_rows

                buffer = io.BytesIO()
                doc = SimpleDocTemplate(
                    buffer,
                    rightMargin=25,
                    leftMargin=25,
                    topMargin=30,
                    bottomMargin=30
                )
                styles = getSampleStyleSheet()

                elements = [
                    Paragraph("<b>MR. JK LEARNING SPACE</b>", styles["Title"]),
                    Paragraph(
                        "Digital Marketing Course<br/>"
                        "<b>STUDENT COURSE PROGRESS & ATTENDANCE REPORT</b>",
                        styles["Heading2"]
                    ),
                    Spacer(1, 8),
                    Paragraph(
                        f"<b>Student:</b> {student_name} &nbsp;&nbsp;"
                        f"<b>Roll No:</b> {student_roll}",
                        styles["Normal"]
                    ),
                    Spacer(1, 8),
                    Paragraph(
                        f"<b>Total Active Classes:</b> {total_active} &nbsp;&nbsp;"
                        f"<b>Present:</b> {present} &nbsp;&nbsp;"
                        f"<b>Absent:</b> {absent} &nbsp;&nbsp;"
                        f"<b>Leave:</b> {leave}",
                        styles["Normal"]
                    ),
                    Spacer(1, 7),
                    Paragraph(
                        f"<b>Course Progress:</b> {progress*100:.1f}% &nbsp;&nbsp;"
                        f"<b>Attendance:</b> {attendance_pct:.1f}% &nbsp;&nbsp;"
                        f"<b>Remaining:</b> {not_completed}",
                        styles["Normal"]
                    ),
                    Spacer(1, 12),
                    Paragraph("<b>Attendance Details</b>", styles["Heading3"]),
                    Spacer(1, 6),
                ]

                if marked_rows:
                    table = build_attendance_table(
                        pdf_rows,
                        [75, 48, 365, 70]
                    )
                    table.setStyle(TableStyle([
                        ("GRID", (0,0), (-1,-1), 0.4, colors.black),
                        ("BACKGROUND", (0,0), (-1,0), colors.HexColor("#DCE6F1")),
                        ("FONTNAME", (0,0), (-1,0), "Helvetica-Bold"),
                        ("FONTSIZE", (0,0), (-1,-1), 8),
                        ("VALIGN", (0,0), (-1,-1), "TOP"),
                        ("TOPPADDING", (0,0), (-1,-1), 5),
                        ("BOTTOMPADDING", (0,0), (-1,-1), 5),
                    ]))
                    elements.append(table)
                else:
                    elements.append(
                        Paragraph("No attendance has been marked yet.", styles["Normal"])
                    )

                elements.append(Spacer(1, 12))
                elements.append(Paragraph(
                    "Only Present, Absent and Leave classes are shown.",
                    styles["Normal"]
                ))
                elements.append(Spacer(1, 8))
                elements.append(Paragraph(
                    "MR. JK Learning Space | Digital Marketing Course<br/>"
                    "Phone: 03705504195 / 03409005753<br/>"
                    "Email: jklearningspace@gmail.com<br/>"
                    "Address: Tahsil Gadezai, Buner",
                    styles["Normal"]
                ))

                doc.build(elements)

                st.download_button(
                    "⬇️ Download Course Progress + Attendance PDF",
                    data=buffer.getvalue(),
                    file_name=f"{student_roll}_Course_Progress_Attendance.pdf",
                    mime="application/pdf"
                )

    elif student_menu == "💰 My Fee & Receipt":
        st.title("💰 My Fee & Receipt")

        if not student_data:
            st.warning("Student record not found.")
        else:
            student_name = student_data[0]

            fee_row = cur.execute(
                """SELECT COALESCE(MAX(total_fee),0),
                          COALESCE(SUM(paid_fee),0)
                   FROM fees WHERE roll_no=?""",
                (student_roll,)
            ).fetchone()

            total_fee = fee_row[0] or 0
            total_paid = fee_row[1] or 0
            remaining_fee = max(total_fee - total_paid, 0)

            if total_fee <= 0:
                fee_status = "No Fee Record"
            elif remaining_fee <= 0:
                fee_status = "Paid"
            elif total_paid <= 0:
                fee_status = "Pending"
            else:
                fee_status = "Partial"

            st.subheader("💰 My Fee Details")
            f1,f2,f3,f4 = st.columns(4)
            f1.metric("Total Fee", f"Rs. {total_fee:,}")
            f2.metric("Total Paid", f"Rs. {total_paid:,}")
            f3.metric("Remaining Fee", f"Rs. {remaining_fee:,}")
            f4.metric("Status", fee_status)

            payments = cur.execute(
                """SELECT payment_date, paid_fee, payment_method
                   FROM fees WHERE roll_no=? ORDER BY id DESC""",
                (student_roll,)
            ).fetchall()

            st.subheader("🧾 Payment History")
            if payments:
                st.dataframe(
                    [[p[0], f"Rs. {p[1]:,}", p[2]] for p in payments],
                    column_config={
                        0: "Payment Date",
                        1: "Paid Amount",
                        2: "Payment Method",
                    },
                    hide_index=True,
                    use_container_width=True
                )
            else:
                st.info("No fee payment record found.")

            # Separate fee report PDF
            if st.button("📄 Generate My Fee Report PDF"):
                fee_pdf = build_fee_pdf(student_name, student_roll)
                st.download_button(
                    "⬇️ Download Fee Report PDF",
                    data=fee_pdf,
                    file_name=f"{student_roll}_Fee_Report.pdf",
                    mime="application/pdf"
                )

            # Separate latest payment receipt
            if st.button("🧾 Generate My Fee Receipt"):
                latest = cur.execute(
                    """SELECT payment_date, paid_fee, payment_method
                       FROM fees WHERE roll_no=?
                       ORDER BY id DESC LIMIT 1""",
                    (student_roll,)
                ).fetchone()

                payment_date = latest[0] if latest else "-"
                paid_amount = latest[1] if latest else 0
                method = latest[2] if latest else "-"

                receipt_buffer = io.BytesIO()
                receipt_doc = SimpleDocTemplate(
                    receipt_buffer,
                    rightMargin=40, leftMargin=40,
                    topMargin=40, bottomMargin=40
                )
                receipt_styles = getSampleStyleSheet()

                receipt_elements = [
                    Paragraph("<b>MR. JK LEARNING SPACE</b>", receipt_styles["Title"]),
                    Paragraph(
                        "Digital Marketing Course<br/><b>FEE RECEIPT</b>",
                        receipt_styles["Heading2"]
                    ),
                    Spacer(1, 18)
                ]

                receipt_data = [
                    ["Student Name", student_name],
                    ["Roll No", student_roll],
                    ["Payment Date", str(payment_date)],
                    ["Payment Method", str(method)],
                    ["Total Course Fee", f"Rs. {total_fee:,}"],
                    ["This Payment", f"Rs. {paid_amount:,}"],
                    ["Total Paid", f"Rs. {total_paid:,}"],
                    ["Remaining Fee", f"Rs. {remaining_fee:,}"],
                    ["Status", fee_status],
                ]

                receipt_table = Table(receipt_data, colWidths=[190,240])
                receipt_table.setStyle(TableStyle([
                    ("GRID", (0,0), (-1,-1), 0.6, colors.black),
                    ("BACKGROUND", (0,0), (0,-1), colors.HexColor("#DCE6F1")),
                    ("FONTNAME", (0,0), (0,-1), "Helvetica-Bold"),
                    ("FONTSIZE", (0,0), (-1,-1), 9),
                    ("TOPPADDING", (0,0), (-1,-1), 8),
                    ("BOTTOMPADDING", (0,0), (-1,-1), 8),
                ]))
                receipt_elements.append(receipt_table)
                receipt_elements.append(Spacer(1, 25))
                receipt_elements.append(Paragraph(
                    "MR. JK Learning Space | Digital Marketing Course<br/>"
                    "Phone: 03705504195 / 03409005753<br/>"
                    "Email: jklearningspace@gmail.com<br/>"
                    "Address: Tahsil Gadezai, Buner",
                    receipt_styles["Normal"]
                ))
                receipt_elements.append(Spacer(1, 25))
                sign = Table(
                    [["Student Signature", "Administrator Signature"],
                     ["__________________", "__________________"]],
                    colWidths=[215,215]
                )
                sign.setStyle(TableStyle([("ALIGN", (0,0), (-1,-1), "CENTER")]))
                receipt_elements.append(sign)
                receipt_doc.build(receipt_elements)

                st.download_button(
                    "⬇️ Download My Fee Receipt",
                    data=receipt_buffer.getvalue(),
                    file_name=f"{student_roll}_Fee_Receipt.pdf",
                    mime="application/pdf"
                )


    elif student_menu == "🤖 AI Course Assistant":
        st.title("🤖 AI Course Assistant")
        st.caption("Ask anything about your Digital Marketing Course.")

        if "course_chat" not in st.session_state:
            st.session_state.course_chat = []

        for msg in st.session_state.course_chat:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])

        question = st.chat_input("Ask your course question...")
        if question:
            st.session_state.course_chat.append({"role": "user", "content": question})
            with st.chat_message("user"):
                st.markdown(question)

            history = st.session_state.course_chat[:-1]
            answer, error = ask_course_ai(question, history)
            with st.chat_message("assistant"):
                if error:
                    st.error(error)
                else:
                    st.markdown(answer)
                    st.session_state.course_chat.append({"role": "assistant", "content": answer})

        if st.session_state.course_chat and st.button("🗑️ Clear Chat"):
            st.session_state.course_chat = []
            st.rerun()

    elif student_menu == "🚪 Logout":
        st.session_state.clear()
        st.rerun()

st.divider()
st.caption("🎓 MR. JK LEARNING SPACE | Digital Marketing Course Management System | Developed by Kamran Khan")
st.caption("Developed by Kamran Khan | Trainer & Digital Marketing Instructor | Python + Streamlit + SQLite")