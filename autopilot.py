import os
import sys
import json
import time
import glob
import random
import urllib.parse
from datetime import datetime
import requests
from PIL import Image, ImageDraw, ImageFont

AMAZON_LINK = "https://www.amazon.com/dp/B0H3915YWH"
REPO = os.environ.get("GITHUB_REPOSITORY", "")
GEMINI_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
WEBHOOK_URL = os.environ.get("MAKE_WEBHOOK_URL", "").strip()
PAYLOAD_FILE = "latest_payload.json"

FALLBACK_POSTS = [
    {
        "title": "UGC Creator Workbook: Organize Pitches, Scripts & Brand Deals",
        "description": "Stop running your UGC business from messy notes. Plan brand outreach, video hooks, scripts, and payments in one clean 100-page RebWell Co. workbook. #UGCcreator #ContentPlanner #SideHustle #CreatorTools",
        "hook": "YOUR UGC BUSINESS IN ONE WORKBOOK",
        "image_prompt": "stylish young woman content creator at bright aesthetic desk holding minimalist planner notebook, iced coffee, soft sunlight, vertical portrait photo"
    },
    {
        "title": "AI & UGC Content Planner: Weekly Script & Outreach Tracker",
        "description": "Turn random content ideas into consistent brand deals. Track every pitch, AI prompt, and filmed script effortlessly with the RebWell Co. Creator Workbook. #UGCtips #AIcreator #CreatorWorkflow #ContentStrategy",
        "hook": "STOP LOSING YOUR BEST BRAND PITCHES",
        "image_prompt": "young female digital creator aesthetic workspace with sleek workbook and smartphone on tripod, warm golden hour lighting, vertical editorial photo"
    },
    {
        "title": "Beginner UGC Creator Blueprint: Plan Scripts Like a Pro",
        "description": "Hook, story, and call to action—draft high-converting UGC scripts on paper before hitting record. Grab the RebWell Co. workbook and level up your creator routine. #UGCforbeginners #SocialMediaPlanner #CreatorLife",
        "hook": "PLAN VIRAL SCRIPTS IN 10 MINUTES",
        "image_prompt": "confident young woman influencer smiling at modern cafe table writing in sleek beige planner workbook, laptop and coffee, vertical aesthetic photo"
    },
    {
        "title": "5 Things Every UGC Creator Should Track Weekly to Land Paid Deals",
        "description": "Pitches sent, replies, deliverables, invoices, and top-performing hooks—keep everything in one dedicated RebWell Co. creator workbook. #UGCcommunity #SideHustleIdeas #InfluencerPlanner #SmallBusinessTips",
        "hook": "5 THINGS EVERY CREATOR MUST TRACK",
        "image_prompt": "aesthetic lifestyle portrait of fashionable female creator organizing desk with notebook and camera, clean beige neutral studio, vertical photography"
    },
    {
        "title": "How to Organize Your AI Prompts & Content Calendar on Paper",
        "description": "Never lose a winning AI prompt in endless chats again. Save your best prompts, hooks, and content calendar inside the RebWell Co. AI & UGC Workbook. #PromptTracking #AItools #ContentCreation #PlanWithMe",
        "hook": "SAVE EVERY WINNING AI PROMPT",
        "image_prompt": "chic young woman working at minimal sunlit home office desk with hardcover notebook and laptop, cozy modern aesthetic, vertical portrait"
    }
]


def get_ai_content():
    if not GEMINI_KEY:
        return random.choice(FALLBACK_POSTS)

    models = [
        "gemini-2.5-flash",
        "gemini-2.0-flash",
        "gemini-2.5-flash-lite",
        "gemini-2.0-flash-lite",
    ]
    prompt = (
        "Generate 1 fresh Pinterest pin idea for the Amazon book 'AI & UGC Creator Workbook' by RebWell Co. "
        "Return ONLY valid JSON with keys: title (max 90 chars), description (max 350 chars with 4 hashtags), "
        "hook (short bold 4-6 words in ALL CAPS for image overlay), and image_prompt (photorealistic vertical "
        "aesthetic lifestyle photo of a stylish young female creator with a sleek planner workbook, no text in image)."
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json"}
    }

    for model in models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={GEMINI_KEY}"
        try:
            r = requests.post(url, json=payload, timeout=30)
            if r.status_code == 200:
                text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
                data = json.loads(text)
                if all(k in data for k in ("title", "description", "hook", "image_prompt")):
                    print(f"Gemini success using {model}")
                    return data
            else:
                print(f"Gemini {model} returned {r.status_code}")
        except Exception as e:
            print(f"Gemini {model} error:", e)

    print("Using fallback post content")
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


def load_font(size):
    paths = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]
    for p in paths:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def fetch_base_image(image_prompt, raw_path):
    # 1) Agar repo me custom 'backgrounds/' folder me photos hain toh pehle wo try karega
    local_bgs = glob.glob("backgrounds/*.jpg") + glob.glob("backgrounds/*.jpeg") + glob.glob("backgrounds/*.png")
    if local_bgs:
        chosen = random.choice(local_bgs)
        print("Using custom background:", chosen)
        return Image.open(chosen).convert("RGBA").resize((1000, 1500))

    # 2) Pollinations.ai se AI photo (3 retries taaki 503 se crash na ho)
    encoded = urllib.parse.quote(image_prompt[:220])
    for attempt in range(1, 4):
        seed = random.randint(1, 999999)
        img_url = f"https://image.pollinations.ai/prompt/{encoded}?width=1000&height=1500&nologo=true&seed={seed}"
        try:
            print(f"Pollinations attempt {attempt}...")
            r = requests.get(img_url, headers={"User-Agent": "Mozilla/5.0"}, timeout=60)
            if r.status_code == 200 and len(r.content) > 10000:
                with open(raw_path, "wb") as f:
                    f.write(r.content)
                img = Image.open(raw_path).convert("RGBA").resize((1000, 1500))
                os.remove(raw_path)
                print("Pollinations image generated!")
                return img
            print(f"Pollinations status {r.status_code}, retrying...")
        except Exception as e:
            print(f"Pollinations error on attempt {attempt}:", e)
        time.sleep(8)

    # 3) Zero-fail fallback: Clean luxury aesthetic Pinterest graphic card
    print("Pollinations unavailable, building aesthetic designer card fallback.")
    palettes = [
        ((24, 20, 28), (58, 42, 62), (242, 204, 143)),
        ((28, 35, 33), (54, 73, 66), (233, 216, 166)),
        ((42, 26, 31), (82, 48, 56), (247, 217, 196)),
    ]
    top_c, bot_c, accent = random.choice(palettes)
    img = Image.new("RGBA", (1000, 1500), top_c + (255,))
    draw = ImageDraw.Draw(img)
    for y in range(1500):
        ratio = y / 1500
        r_c = int(top_c[0] + (bot_c[0] - top_c[0]) * ratio)
        g_c = int(top_c[1] + (bot_c[1] - top_c[1]) * ratio)
        b_c = int(top_c[2] + (bot_c[2] - top_c[2]) * ratio)
        draw.line([(0, y), (1000, y)], fill=(r_c, g_c, b_c, 255))

    # Minimalist luxury editorial frame
    draw.rectangle([(60, 60), (940, 1440)], outline=accent + (180,), width=4)
    badge_font = load_font(34)
    sub_font = load_font(42)
    title_text = "AI & UGC CREATOR WORKBOOK"
    tb = draw.textbbox((0, 0), title_text, font=badge_font)
    draw.text(((1000 - (tb[2] - tb[0])) // 2, 160), title_text, font=badge_font, fill=accent + (255,))

    bullets = ["• Brand Outreach Tracker", "• Viral Script Templates", "• AI Prompt Log & Calendar"]
    by = 430
    for b in bullets:
        bb = draw.textbbox((0, 0), b, font=sub_font)
        draw.text(((1000 - (bb[2] - bb[0])) // 2, by), b, font=sub_font, fill=(245, 240, 235, 235))
        by += 110

    return img


def create_pin_image(image_prompt, hook, output_path):
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    raw_path = output_path + ".raw"
    img = fetch_base_image(image_prompt, raw_path)

    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # Bottom dark banner for crisp readability
    draw.rectangle([(50, 1040), (950, 1420)], fill=(15, 15, 20, 210))

    hook_font = load_font(60)
    brand_font = load_font(34)

    lines = wrap_text(hook.upper(), hook_font, 840, draw)[:3]
    y = 1090
    for line in lines:
        bbox = draw.textbbox((0, 0), line, font=hook_font)
        w = bbox[2] - bbox[0]
        draw.text(((1000 - w) // 2, y), line, font=hook_font, fill=(255, 255, 255, 255))
        y += 76

    brand = "REBWELL CO.  |  GET IT ON AMAZON"
    bbox = draw.textbbox((0, 0), brand, font=brand_font)
    bw = bbox[2] - bbox[0]
    draw.text(((1000 - bw) // 2, 1345), brand, font=brand_font, fill=(255, 215, 110, 255))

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
