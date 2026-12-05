import os
import sys
import json
import time
import glob
import random
from datetime import datetime, timezone
import requests
from PIL import Image, ImageDraw, ImageFont, ImageEnhance

AMAZON_LINK = "https://www.amazon.com/dp/B0H3915YWH"
REPO = os.environ.get("GITHUB_REPOSITORY", "")
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
WEBHOOK_URL = os.environ.get("MAKE_WEBHOOK_URL", "").strip()
PAYLOAD_FILE = "latest_payload.json"
HISTORY_FILE = "history.json"
KEEP_LATEST_PINS = 60

BOARDS = [
    "UGC Creator Tips",
    "Content Planner Templates",
    "AI Creator Workflow",
    "Side Hustle Planner",
]

SALES_ANGLES = [
    "Pain Point: Stop losing brand deals and scripts across messy phone notes",
    "Beginner Roadmap: How new UGC creators organize their first 30 days to land paid deals",
    "Script Formula: Hook + Problem + Product Moment + CTA drafted on paper before filming",
    "AI Prompt System: Never lose a winning ChatGPT/Claude prompt again with a paper prompt log",
    "Weekly Outreach Tracker: Track 20 brand pitches a week, follow-ups, and invoices",
    "Creator Desk Aesthetic: Upgrade your UGC desk setup with a matte black 100-page workbook",
    "Time Management: Batch film 10 UGC videos in one afternoon using structured planning pages",
    "Affiliate & Campaign Log: Track links, clicks, post dates, and top-converting offers",
    "Direct Product Showcase: Inside the 100-page RebWell Co. AI & UGC Creator Workbook on Amazon",
    "Consistency System: Turn a casual content side hustle into a predictable monthly income",
]

FALLBACK_POSTS = [
    {
        "title": "UGC Creator Workbook: Organize Pitches, Scripts & Brand Deals",
        "description": "Stop running your UGC business from messy sticky notes. Track brand outreach, viral video scripts, AI prompts, and payments inside one sleek 100-page RebWell Co. workbook. Grab yours on Amazon today! #UGCcreator #ContentPlanner #SideHustle #CreatorTools",
        "hook": "YOUR UGC BUSINESS IN ONE WORKBOOK",
        "subhook": "100-Page AI & UGC Creator System",
        "tag": "AMAZON BESTSELLER FORMAT",
        "bullets": ["Track Brand Pitches & Follow-Ups", "Fill-In-The-Blank Script Pages", "AI Prompt & Content Calendar"],
        "cta": "GET THE WORKBOOK ON AMAZON  >",
    },
    {
        "title": "5 Things Every UGC Creator Must Track Weekly for Paid Brand Deals",
        "description": "Pitches sent, brand replies, scripts filmed, invoices due, and winning hooks—put everything in one place with the RebWell Co. AI & UGC Creator Workbook. Click to check it out on Amazon. #UGCtips #AIcreator #CreatorWorkflow #InfluencerPlanner",
        "hook": "5 THINGS EVERY UGC CREATOR TRACKS",
        "subhook": "Turn Random Pitches Into Paid Deals",
        "tag": "BEGINNER UGC MUST-HAVE",
        "bullets": ["Daily Brand Outreach Log", "Hook + Story + CTA Script Sheets", "Monthly Income & Deal Tracker"],
        "cta": "SEE INSIDE ON AMAZON  >",
    },
    {
        "title": "How to Organize Your AI Prompts & UGC Scripts on Paper",
        "description": "Tired of scrolling endless chats to find your best AI prompt? Log every prompt, tool, script hook, and result inside the RebWell Co. Creator Workbook. Available now on Amazon. #PromptTracking #AItools #ContentCreation #SideHustleIdeas",
        "hook": "STOP LOSING YOUR BEST AI PROMPTS",
        "subhook": "Create. Automate. Grow Faster.",
        "tag": "AI CREATOR WORKFLOW",
        "bullets": ["Dedicated AI Prompt Library", "Weekly Content Batching Planner", "Campaign & Affiliate Results Log"],
        "cta": "GRAB YOUR COPY ON AMAZON  >",
    },
    {
        "title": "Beginner UGC Script Blueprint: Write High-Converting Videos Fast",
        "description": "Great UGC videos start on paper. Plan your 2-second hook, problem, product demo, and call-to-action in minutes with the RebWell Co. 100-page workbook on Amazon. #UGCforbeginners #SocialMediaPlanner #CreatorEconomy #PlanWithMe",
        "hook": "PLAN VIRAL SCRIPTS IN 10 MINUTES",
        "subhook": "Built For Modern AI & UGC Creators",
        "tag": "CREATOR SYSTEM",
        "bullets": ["Proven 4-Step Script Templates", "Brand Deal Pipeline Tracker", "Zero Distraction Paper Planning"],
        "cta": "ORDER ON AMAZON NOW  >",
    },
]


def load_history():
    if os.path.exists(HISTORY_FILE):
        try:
            with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, dict) else {"run_count": 0, "recent_hooks": []}
        except Exception:
            pass
    return {"run_count": 0, "recent_hooks": []}


def save_history(hist):
    hist["recent_hooks"] = hist.get("recent_hooks", [])[-40:]
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(hist, f, indent=2)


def get_ai_content(run_count, recent_hooks):
    angle = SALES_ANGLES[run_count % len(SALES_ANGLES)]
    board = BOARDS[run_count % len(BOARDS)]

    if not GEMINI_KEY:
        item = dict(FALLBACK_POSTS[run_count % len(FALLBACK_POSTS)])
        item["board"] = board
        return item

    avoid_str = "; ".join(recent_hooks[-15:]) if recent_hooks else "None"
    prompt = (
        f"You are a top Pinterest SEO & direct-response copywriter selling the Amazon paperback "
        f"'AI & UGC Creator Workbook' (100 pages) by RebWell Co. to US creators.\n"
        f"Angle for this pin: {angle}\n"
        f"Target board: {board}\n"
        f"Do NOT repeat these recent hooks: {avoid_str}\n\n"
        "Return ONLY valid JSON with these exact keys:\n"
        "- title: SEO-rich Pinterest title (55-90 chars, high click curiosity)\n"
        "- description: Persuasive US-English description with soft CTA to Amazon + 4 relevant hashtags (240-380 chars)\n"
        "- hook: Bold scroll-stopping headline in ALL CAPS (4-7 words max)\n"
        "- subhook: Short benefit subtitle (4-7 words, Title Case)\n"
        "- tag: Short badge text in ALL CAPS (2-3 words, e.g. 'UGC CREATOR SYSTEM')\n"
        "- bullets: JSON array of exactly 3 short punchy benefits (3-5 words each)\n"
        "- cta: Short button text in ALL CAPS (3-5 words ending with ' >', e.g. 'GET IT ON AMAZON >')"
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.9},
    }
    models = [
        "gemini-2.5-flash",
        "gemini-2.0-flash",
        "gemini-2.5-flash-lite",
        "gemini-2.0-flash-lite",
    ]

    for model in models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={GEMINI_KEY}"
        try:
            r = requests.post(url, json=payload, timeout=30)
            if r.status_code == 200:
                text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                data = json.loads(text)
                req_keys = ("title", "description", "hook", "subhook", "tag", "bullets", "cta")
                if all(k in data for k in req_keys) and isinstance(data["bullets"], list) and len(data["bullets"]) >= 3:
                    data["board"] = board
                    print(f"Gemini generated fresh pin via {model} | Angle #{run_count % len(SALES_ANGLES) + 1}")
                    return data
        except Exception as e:
            print(f"Gemini {model} error:", e)

    print("Using built-in high-converting fallback")
    item = dict(FALLBACK_POSTS[run_count % len(FALLBACK_POSTS)])
    item["board"] = board
    return item


def load_font(size):
    paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]
    for p in paths:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def wrap_text(text, font, max_width, draw):
    words = text.split()
    lines, current = [], ""
    for w in words:
        test = (current + " " + w).strip()
        bbox = draw.textbbox((0, 0), test, font=font)
        if bbox[2] - bbox[0] <= max_width:
            current = test
        else:
            if current:
                lines.append(current)
            current = w
    if current:
        lines.append(current)
    return lines


def split_2x2_grid(img, margin_pct=0.025):
    w, h = img.size
    mx, my = int(w * margin_pct), int(h * margin_pct)
    hw, hh = w // 2, h // 2
    boxes = [
        (0, 0, hw - mx, hh - my),
        (hw + mx, 0, w, hh - my),
        (0, hh + my, hw - mx, h),
        (hw + mx, hh + my, w, h),
    ]
    return [img.crop(b) for b in boxes]


def load_model_pool():
    patterns = [
        "backgrounds/*.jpg", "backgrounds/*.jpeg", "backgrounds/*.png", "backgrounds/*.webp",
        "backgrounds/*.JPG", "backgrounds/*.JPEG", "backgrounds/*.PNG", "backgrounds/*.WEBP",
    ]
    files = sorted({p for pat in patterns for p in glob.glob(pat)})
    pool = []
    for fpath in files:
        try:
            im = Image.open(fpath).convert("RGBA")
            fname = os.path.basename(fpath).lower()
            if "grid" in fname or "collage" in fname:
                for idx, part in enumerate(split_2x2_grid(im)):
                    pool.append((f"{fname}_part{idx+1}", part))
            else:
                pool.append((fname, im))
        except Exception as e:
            print("Could not load background:", fpath, e)
    return pool


def fit_cover(img, target_w, target_h, zoom=1.0, x_bias=0.0):
    w, h = img.size
    scale = max(target_w / w, target_h / h) * zoom
    nw, nh = int(w * scale), int(h * scale)
    img = img.resize((nw, nh), Image.LANCZOS)
    max_left = max(0, nw - target_w)
    left = int((max_left / 2) + (max_left * x_bias * 0.2))
    left = max(0, min(max_left, left))
    top = 0  # Keep model head/face safe at top
    return img.crop((left, top, left + target_w, top + target_h))


def subtle_grade(img, run_count):
    # Subtle brightness/contrast/color shift so every pin has a unique hash for Pinterest
    rgb = img.convert("RGB")
    c_mod = [1.0, 1.04, 0.98, 1.06, 1.02][run_count % 5]
    b_mod = [1.0, 1.02, 0.99, 1.01, 1.03][run_count % 5]
    s_mod = [1.0, 1.05, 0.97, 1.08, 1.03][run_count % 5]
    rgb = ImageEnhance.Contrast(rgb).enhance(c_mod)
    rgb = ImageEnhance.Brightness(rgb).enhance(b_mod)
    rgb = ImageEnhance.Color(rgb).enhance(s_mod)
    return rgb.convert("RGBA")


def draw_gradient(img, y_start, y_end, max_alpha=245, color=(10, 14, 24)):
    grad = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(grad)
    span = max(1, y_end - y_start)
    for y in range(y_start, y_end):
        ratio = ((y - y_start) / span) ** 1.3
        d.line([(0, y), (img.size[0], y)], fill=color + (int(max_alpha * ratio),))
    return Image.alpha_composite(img, grad)


def draw_centered_lines(draw, lines, font, y_start, line_h, fill, width=1000):
    y = y_start
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=font)
        lw = bbox[2] - bbox[0]
        draw.text(((width - lw) // 2, y), line, font=font, fill=fill)
        y += line_h
    return y


def draw_pill(draw, text, y_top, font, bg_fill, text_fill, border_fill=None, width=1000):
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pw, ph = tw + 70, th + 34
    x1 = (width - pw) // 2
    draw.rounded_rectangle(
        [(x1, y_top), (x1 + pw, y_top + ph)],
        radius=ph // 2,
        fill=bg_fill,
        outline=border_fill,
        width=2 if border_fill else 0,
    )
    draw.text((x1 + 35, y_top + 13), text, font=font, fill=text_fill)
    return y_top + ph


def render_pin(base_img, content, run_count, output_path):
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    template_id = run_count % 5
    NEON_BLUE = (37, 150, 255, 255)
    GOLD = (245, 206, 118, 255)
    DARK_BG = (13, 15, 22, 255)
    WHITE = (255, 255, 255, 255)
    CREAM = (247, 243, 236, 255)

    zoom = 1.0 + ((run_count % 3) * 0.03)
    x_bias = [-0.4, 0.0, 0.4][run_count % 3]

    if template_id == 0:
        # Template 1: Full-Bleed Cinematic Gradient + Neon Blue CTA Pill
        canvas = subtle_grade(fit_cover(base_img, 1000, 1500, zoom, x_bias), run_count)
        canvas = draw_gradient(canvas, 680, 1500, max_alpha=248, color=(10, 13, 22))
        d = ImageDraw.Draw(canvas)
        draw_pill(d, content["tag"].upper(), 55, load_font(28), (13, 15, 22, 210), (135, 206, 255, 255), border_fill=NEON_BLUE)
        lines = wrap_text(content["hook"].upper(), load_font(62), 880, d)[:3]
        y_after = draw_centered_lines(d, lines, load_font(62), 980, 76, WHITE)
        draw_centered_lines(d, [content["subhook"]], load_font(34), y_after + 14, 42, GOLD)
        draw_pill(d, content["cta"].upper(), 1320, load_font(32), NEON_BLUE, WHITE)
        draw_centered_lines(d, ["REBWELL CO.  •  100-PAGE WORKBOOK"], load_font(24), 1425, 30, (200, 210, 225, 220))

    elif template_id == 1:
        # Template 2: Top Editorial Headline Header + Full Studio Photo Below
        canvas = Image.new("RGBA", (1000, 1500), DARK_BG)
        photo = subtle_grade(fit_cover(base_img, 1000, 1040, zoom, x_bias), run_count)
        canvas.paste(photo, (0, 460))
        canvas = draw_gradient(canvas, 1240, 1500, max_alpha=225, color=(10, 13, 22))
        d = ImageDraw.Draw(canvas)
        d.rectangle([(0, 452), (1000, 462)], fill=NEON_BLUE)
        draw_pill(d, content["tag"].upper(), 42, load_font(26), (25, 34, 52, 255), (120, 198, 255, 255), border_fill=NEON_BLUE)
        lines = wrap_text(content["hook"].upper(), load_font(58), 880, d)[:3]
        draw_centered_lines(d, lines, load_font(58), 135, 72, WHITE)
        draw_centered_lines(d, [content["subhook"]], load_font(32), 380, 40, GOLD)
        draw_pill(d, content["cta"].upper(), 1340, load_font(32), NEON_BLUE, WHITE)

    elif template_id == 2:
        # Template 3: High-CTR 3-Bullet Benefit Checklist Card
        canvas = Image.new("RGBA", (1000, 1500), DARK_BG)
        photo = subtle_grade(fit_cover(base_img, 1000, 820, zoom, x_bias), run_count)
        canvas.paste(photo, (0, 0))
        canvas = draw_gradient(canvas, 620, 830, max_alpha=255, color=(13, 15, 22))
        d = ImageDraw.Draw(canvas)
        d.rounded_rectangle([(45, 760), (955, 1455)], radius=30, fill=(20, 24, 36, 255), outline=NEON_BLUE, width=3)
        lines = wrap_text(content["hook"].upper(), load_font(52), 840, d)[:2]
        y = draw_centered_lines(d, lines, load_font(52), 805, 66, WHITE)
        y += 28
        b_font = load_font(34)
        for bullet in content["bullets"][:3]:
            d.rounded_rectangle([(95, y), (905, y + 66)], radius=16, fill=(30, 38, 56, 255))
            d.text((130, y + 14), f"+  {bullet[:36]}", font=b_font, fill=(235, 245, 255, 255))
            y += 84
        draw_pill(d, content["cta"].upper(), 1315, load_font(32), NEON_BLUE, WHITE)

    elif template_id == 3:
        # Template 4: Luxury Cream Magazine Frame (High Scroll-Stop Contrast)
        canvas = Image.new("RGBA", (1000, 1500), CREAM)
        photo = subtle_grade(fit_cover(base_img, 900, 880, zoom, x_bias), run_count)
        canvas.paste(photo, (50, 50))
        d = ImageDraw.Draw(canvas)
        d.rectangle([(50, 50), (950, 930)], outline=(24, 24, 28, 255), width=4)
        draw_pill(d, "REBWELL CO.  •  AMAZON WORKBOOK", 965, load_font(26), DARK_BG, GOLD)
        lines = wrap_text(content["hook"].upper(), load_font(54), 860, d)[:3]
        y_after = draw_centered_lines(d, lines, load_font(54), 1055, 68, (18, 20, 26, 255))
        draw_centered_lines(d, [content["subhook"]], load_font(32), y_after + 12, 40, (65, 72, 85, 255))
        draw_pill(d, content["cta"].upper(), 1365, load_font(32), DARK_BG, WHITE)

    else:
        # Template 5: Bold Split-Screen Promo Banner
        canvas = Image.new("RGBA", (1000, 1500), (16, 18, 26, 255))
        photo = subtle_grade(fit_cover(base_img, 1000, 880, zoom, x_bias), run_count)
        canvas.paste(photo, (0, 0))
        d = ImageDraw.Draw(canvas)
        d.rectangle([(0, 880), (1000, 892)], fill=NEON_BLUE)
        draw_pill(d, content["tag"].upper(), 930, load_font(28), (28, 36, 54, 255), GOLD, border_fill=GOLD)
        lines = wrap_text(content["hook"].upper(), load_font(58), 880, d)[:3]
        y_after = draw_centered_lines(d, lines, load_font(58), 1020, 72, WHITE)
        draw_centered_lines(d, [content["subhook"]], load_font(34), y_after + 14, 42, (160, 210, 255, 255))
        draw_pill(d, content["cta"].upper(), 1345, load_font(32), NEON_BLUE, WHITE)

    canvas.convert("RGB").save(output_path, "JPEG", quality=92)


def cleanup_old_pins():
    pins = sorted(glob.glob("pins/pin_*.jpg"))
    if len(pins) > KEEP_LATEST_PINS:
        for old in pins[:-KEEP_LATEST_PINS]:
            try:
                os.remove(old)
                print("Cleaned old pin:", old)
            except Exception:
                pass


def step_generate():
    hist = load_history()
    run_count = int(hist.get("run_count", 0))
    pool = load_model_pool()
    if not pool:
        raise RuntimeError("No model photos found in backgrounds/ folder! Upload studio_1.png and grid_1.png first.")

    photo_name, base_img = pool[run_count % len(pool)]
    print(f"Run #{run_count + 1} | Selected model shot: {photo_name} | Template #{(run_count % 5) + 1}")

    content = get_ai_content(run_count, hist.get("recent_hooks", []))
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    rel_path = f"pins/pin_{ts}.jpg"
    render_pin(base_img, content, run_count, rel_path)
    cleanup_old_pins()

    raw_url = f"https://raw.githubusercontent.com/{REPO}/main/{rel_path}"
    payload = {
        "title": content["title"][:100],
        "description": content["description"][:500],
        "image_url": raw_url,
        "link": AMAZON_LINK,
        "board": content["board"],
    }
    with open(PAYLOAD_FILE, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)

    hist["run_count"] = run_count + 1
    hist.setdefault("recent_hooks", []).append(content["hook"])
    save_history(hist)
    print("Generated pin successfully:", rel_path)


def step_send():
    if not WEBHOOK_URL:
        raise ValueError("MAKE_WEBHOOK_URL secret is missing!")
    with open(PAYLOAD_FILE, "r", encoding="utf-8") as f:
        payload = json.load(f)

    # Confirm raw image is live on GitHub CDN before triggering Make
    for _ in range(6):
        check = requests.head(payload["image_url"], timeout=15)
        if check.status_code == 200:
            break
        time.sleep(5)

    # 3x retry on Make webhook so transient glitches never lose a pin
    last_err = None
    for attempt in range(1, 4):
        try:
            res = requests.post(WEBHOOK_URL, json=payload, timeout=30)
            res.raise_for_status()
            print("Webhook delivered:", res.status_code, "| Board:", payload.get("board"), "| Image:", payload["image_url"])
            return
        except Exception as e:
            last_err = e
            print(f"Webhook attempt {attempt} failed:", e)
            time.sleep(10)
    raise RuntimeError(f"Webhook failed after 3 attempts: {last_err}")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "generate"
    if mode == "generate":
        step_generate()
    elif mode == "send":
        step_send()
