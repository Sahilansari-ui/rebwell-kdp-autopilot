import os
import sys
import json
import time
import random
import urllib.parse
from datetime import datetime
import requests
from PIL import Image, ImageDraw, ImageFont

AMAZON_LINK = "https://www.amazon.com/dp/B0H3915YWH"
REPO = os.environ.get("GITHUB_REPOSITORY", "")
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "")
WEBHOOK_URL = os.environ.get("MAKE_WEBHOOK_URL", "")
PAYLOAD_FILE = "latest_payload.json"

FALLBACK_POSTS = [
    {
        "title": "UGC Creator Workbook: Organize Pitches, Scripts & Brand Deals",
        "description": "Stop running your UGC business from messy notes. Plan brand outreach, video hooks, scripts, and payments in one clean 100-page RebWell Co. workbook. #UGCcreator #ContentPlanner #SideHustle",
        "hook": "YOUR UGC BUSINESS IN ONE WORKBOOK",
        "image_prompt": "stylish confident young woman content creator at a bright aesthetic desk holding a minimalist planner notebook, ring light, iced coffee, modern cozy studio, soft sunlight, vertical portrait photography, high quality"
    },
    {
        "title": "AI & UGC Content Planner: Weekly Script & Outreach Tracker",
        "description": "Turn random content ideas into consistent brand deals. Track every pitch, AI prompt, and filmed script effortlessly with the RebWell Co. Creator Workbook. #UGCtips #AIcreator #CreatorWorkflow",
        "hook": "STOP LOSING YOUR BEST BRAND PITCHES",
        "image_prompt": "glamorous young female digital creator filming lifestyle aesthetic workspace with sleek workbook and smartphone on tripod, warm golden hour lighting, luxury minimal desk, vertical editorial photo"
    },
    {
        "title": "Beginner UGC Creator Blueprint: Plan Scripts Like a Pro",
        "description": "Hook, story, and call to action—draft high-converting UGC scripts on paper before hitting record. Grab the RebWell Co. workbook and level up your creator routine. #UGCforbeginners #SocialMediaPlanner",
        "hook": "PLAN VIRAL SCRIPTS IN 10 MINUTES",
        "image_prompt": "attractive young woman influencer smiling at a chic modern cafe table writing in a sleek black and beige planner workbook, laptop and coffee beside her, crisp aesthetic photography, vertical shot"
    }
]


def get_ai_content():
    if not GEMINI_KEY:
        return random.choice(FALLBACK_POSTS)

    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={GEMINI_KEY}"
    prompt = (
        "Generate 1 fresh Pinterest pin idea for the Amazon book 'AI & UGC Creator Workbook' by RebWell Co. "
        "Return ONLY valid JSON with keys: title (max 90 chars), description (max 350 chars with 4 hashtags), "
        "hook (short bold 4-6 words in ALL CAPS for image overlay), and image_prompt (photorealistic vertical "
        "aesthetic lifestyle photo of a stylish young female creator with a sleek planner/workbook, no text in image)."
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json"}
    }
    try:
        r = requests.post(url, json=payload, timeout=30)
        r.raise_for_status()
        text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
        data = json.loads(text)
        if all(k in data for k in ("title", "description", "hook", "image_prompt")):
            return data
    except Exception as e:
        print("Gemini fallback triggered:", e)
    return random.choice(FALLBACK_POSTS)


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


def create_pin_image(image_prompt, hook, output_path):
    seed = random.randint(1, 999999)
    encoded = urllib.parse.quote(image_prompt)
    img_url = f"https://image.pollinations.ai/prompt/{encoded}?width=1000&height=1500&nologo=true&seed={seed}"

    r = requests.get(img_url, headers={"User-Agent": "Mozilla/5.0"}, timeout=90)
    r.raise_for_status()

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    raw_path = output_path + ".raw"
    with open(raw_path, "wb") as f:
        f.write(r.content)

    img = Image.open(raw_path).convert("RGBA").resize((1000, 1500))
    os.remove(raw_path)

    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # Bottom dark banner for crisp readability
    draw.rectangle([(40, 1080), (960, 1440)], fill=(15, 15, 20, 195))

    font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    try:
        hook_font = ImageFont.truetype(font_path, 62)
        brand_font = ImageFont.truetype(font_path, 34)
    except Exception:
        hook_font = ImageFont.load_default()
        brand_font = ImageFont.load_default()

    lines = wrap_text(hook.upper(), hook_font, 860, draw)[:3]
    y = 1125
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=hook_font)
        w = bbox[2] - bbox[0]
        draw.text(((1000 - w) // 2, y), line, font=hook_font, fill=(255, 255, 255, 255))
        y += 78

    brand = "REBWELL CO.  |  LINK IN PIN"
    bbox = draw.textbbox((0, 0), brand, font=brand_font)
    bw = bbox[2] - bbox[0]
    draw.text(((1000 - bw) // 2, 1375), brand, font=brand_font, fill=(255, 215, 110, 255))

    final = Image.alpha_composite(img, overlay).convert("RGB")
    final.save(output_path, "JPEG", quality=92)


def step_generate():
    content = get_ai_content()
    ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    rel_path = f"pins/pin_{ts}.jpg"
    create_pin_image(content["image_prompt"], content["hook"], rel_path)

    raw_url = f"https://raw.githubusercontent.com/{REPO}/main/{rel_path}"
    payload = {
        "title": content["title"][:100],
        "description": content["description"][:500],
        "image_url": raw_url,
        "link": AMAZON_LINK
    }
    with open(PAYLOAD_FILE, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    print("Generated:", rel_path)


def step_send():
    if not WEBHOOK_URL:
        raise ValueError("MAKE_WEBHOOK_URL secret is missing!")
    with open(PAYLOAD_FILE, "r", encoding="utf-8") as f:
        payload = json.load(f)

    # Wait until GitHub raw URL is publicly live
    for _ in range(5):
        check = requests.head(payload["image_url"], timeout=15)
        if check.status_code == 200:
            break
        time.sleep(5)

    res = requests.post(WEBHOOK_URL, json=payload, timeout=30)
    res.raise_for_status()
    print("Webhook sent successfully:", res.status_code, payload["image_url"])


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "generate"
    if mode == "generate":
        step_generate()
    elif mode == "send":
        step_send()
