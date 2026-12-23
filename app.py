import json
import os
import re
import requests
from flask import Flask, render_template, request

app = Flask(__name__)

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
MODEL_NAME = os.getenv("OLLAMA_MODEL", "gemma4:latest")


def _clean_json_text(raw_text):
    text = raw_text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    return text.strip()


def _normalize_ingredient_list(items):
    normalized = []
    if not isinstance(items, list):
        return normalized
    for entry in items:
        if isinstance(entry, dict):
            item = str(entry.get("item", "")).strip()
            quantity = str(entry.get("quantity", "")).strip()
            note = str(entry.get("note", "")).strip()
            if item:
                normalized.append({"item": item, "quantity": quantity, "note": note})
        elif isinstance(entry, str) and entry.strip():
            normalized.append({"item": entry.strip(), "quantity": "", "note": ""})
    return normalized


def _normalize_steps(steps):
    normalized = []
    if not isinstance(steps, list):
        return normalized
    for idx, step in enumerate(steps, start=1):
        if isinstance(step, dict):
            instruction = str(step.get("instruction", "")).strip()
            if not instruction:
                continue
            raw_timer = step.get("timer_minutes", 0)
            try:
                timer_minutes = max(0, min(int(float(raw_timer)), 180))
            except (TypeError, ValueError):
                timer_minutes = 0
            normalized.append(
                {
                    "step_number": idx,
                    "title": str(step.get("title", f"Step {idx}")).strip() or f"Step {idx}",
                    "instruction": instruction,
                    "explanation": str(step.get("explanation", "")).strip(),
                    "flame": str(step.get("flame", "Medium")).strip() or "Medium",
                    "timer_minutes": timer_minutes,
                }
            )
        elif isinstance(step, str) and step.strip():
            normalized.append(
                {
                    "step_number": idx,
                    "title": f"Step {idx}",
                    "instruction": step.strip(),
                    "explanation": "",
                    "flame": "Medium",
                    "timer_minutes": 0,
                }
            )
    return normalized


def _fallback_parse_text(raw_text, servings):
    lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
    steps = []
    for line in lines:
        cleaned = re.sub(r"^\d+[\).\s-]+", "", line).strip()
        if cleaned:
            steps.append(
                {
                    "step_number": len(steps) + 1,
                    "title": f"Step {len(steps) + 1}",
                    "instruction": cleaned,
                    "explanation": "",
                    "flame": "Medium",
                    "timer_minutes": 0,
                }
            )
    return {
        "recipe_name": "Simple Home-Style Recipe",
        "short_description": "An easy recipe made from the items in your kitchen.",
        "prep_time": "10 mins",
        "cook_time": "20 mins",
        "servings": servings,
        "spice_level": "Medium",
        "available_ingredients_used": [],
        "optional_missing_ingredients": [],
        "steps": steps,
        "cooking_tips": ["Taste at the end and add a little more salt or lemon juice if needed."],
        "serving_suggestion": "Serve warm and enjoy fresh.",
        "raw_text": raw_text,
    }


def parse_recipe_response(raw_text, servings):
    try:
        data = json.loads(_clean_json_text(raw_text))
        if not isinstance(data, dict):
            return _fallback_parse_text(raw_text, servings)
    except json.JSONDecodeError:
        return _fallback_parse_text(raw_text, servings)

    tips = data.get("cooking_tips", [])
    if isinstance(tips, str):
        tips = [tips] if tips.strip() else []
    elif isinstance(tips, list):
        tips = [str(tip).strip() for tip in tips if str(tip).strip()]
    else:
        tips = []

    steps = _normalize_steps(data.get("steps", []))
    if not steps:
        return _fallback_parse_text(raw_text, servings)

    return {
        "recipe_name": str(data.get("recipe_name", "Simple Home-Style Recipe")).strip()
        or "Simple Home-Style Recipe",
        "short_description": str(data.get("short_description", "")).strip(),
        "prep_time": str(data.get("prep_time", "10 mins")).strip() or "10 mins",
        "cook_time": str(data.get("cook_time", "20 mins")).strip() or "20 mins",
        "servings": servings,
        "spice_level": str(data.get("spice_level", "Medium")).strip() or "Medium",
        "available_ingredients_used": _normalize_ingredient_list(
            data.get("available_ingredients_used", [])
        ),
        "optional_missing_ingredients": _normalize_ingredient_list(
            data.get("optional_missing_ingredients", [])
        ),
        "steps": steps,
        "cooking_tips": tips,
        "serving_suggestion": str(data.get("serving_suggestion", "")).strip(),
        "raw_text": "",
    }


def generate_recipe(ingredients, meal, cuisine, diet, servings, spice):
    prompt = f"""
You are a friendly home cook who teaches beginners using very simple, clear, everyday English.
Create ONE realistic, tasty recipe using as many of the user's available items as possible.

User choices:
- Available items: {ingredients}
- Meal time: {meal}
- Cooking style: {cuisine}
- Food preference: {diet}
- Spice level: {spice}
- People (servings): {servings}

Important rules for language and clarity:
- Use very simple, common English words and short sentences so anyone can follow easily.
- Avoid fancy chef jargon (use simple words like "cut into small pieces", "wash well", "cook until soft", "stir gently", "turn off the stove", "keep aside").
- When cooking style is Tamil Nadu or South Indian (or when Tamil Nadu ingredients like small onion/shallots, curry leaves, tamarind, sambar powder, rasam powder, drumstick, toor dal, moong dal, urad dal, or sesame oil are listed), make an authentic, comforting Tamil Nadu home-style dish (such as sambar, rasam, poriyal, kootu, pongal, variety rice, upma, sundal, or tiffin).
- Make every step point-wise (one clear action per step).
- For EVERY step, write a plain, helpful "explanation" saying WHY we do it and WHAT to see or smell (example: "Wait for the mustard seeds to pop. If you add other items too early, the seeds will taste raw.").
- Give practical prep or easy swap notes for ingredients (example: "No small onions? Use 1 normal big onion instead.").
- Do NOT say an item is already available unless it is in the user's list. Keep extra items optional.
- Strictly follow the food preference (for example, if Pure Veg (No Onion/Garlic), do not use onion or garlic at all).
- Set "timer_minutes" to a whole number (0 if no waiting timer is needed for that step).

Return ONLY valid JSON matching this exact structure:
{{
  "recipe_name": "string",
  "short_description": "1-2 simple sentences describing the dish",
  "prep_time": "string (e.g. 10 mins)",
  "cook_time": "string (e.g. 15 mins)",
  "servings": {servings},
  "spice_level": "{spice}",
  "available_ingredients_used": [
    {{"item": "string", "quantity": "string", "note": "simple prep tip like washed and chopped"}}
  ],
  "optional_missing_ingredients": [
    {{"item": "string", "quantity": "string", "note": "why optional or simple kitchen swap"}}
  ],
  "steps": [
    {{
      "step_number": 1,
      "title": "short 3-5 word step title",
      "instruction": "one clear step in simple everyday English",
      "explanation": "simple explanation of why this helps and what to look for",
      "flame": "Low | Medium | High | Off",
      "timer_minutes": 3
    }}
  ],
  "cooking_tips": [
    "simple helpful tip 1",
    "simple helpful tip 2"
  ],
  "serving_suggestion": "what goes well with this dish (e.g. hot rice, idli, dosai, or chapati)"
}}
"""
    response = requests.post(
        f"{OLLAMA_URL.rstrip('/')}/api/generate",
        json={
            "model": MODEL_NAME,
            "prompt": prompt,
            "format": "json",
            "stream": False,
        },
        timeout=180,
    )
    response.raise_for_status()
    data = response.json()
    result = data.get("response", "").strip()
    if not result:
        raise RuntimeError("The model returned an empty response.")
    return parse_recipe_response(result, servings)


@app.route("/", methods=["GET", "POST"])
def index():
    if request.method == "GET":
        return render_template("index.html")

    ingredients = request.form.get("ingredients", "").strip()
    meal = request.form.get("meal", "Any")
    cuisine = request.form.get("cuisine", "Tamil Nadu")
    diet = request.form.get("diet", "No restriction")
    spice = request.form.get("spice", "Medium")
    servings = request.form.get("servings", "2")

    if not ingredients:
        return render_template("index.html", error="Please type or tap at least one kitchen item.")
    if len(ingredients) > 1000:
        return render_template("index.html", error="Please keep your item list under 1000 characters.")

    try:
        servings = max(1, min(int(servings), 12))
    except ValueError:
        servings = 2

    try:
        recipe = generate_recipe(ingredients, meal, cuisine, diet, servings, spice)
        return render_template(
            "result.html",
            recipe=recipe,
            ingredients=ingredients,
            meal=meal,
            cuisine=cuisine,
            diet=diet,
            spice=spice,
        )
    except requests.exceptions.ConnectionError:
        error = (
            "Cannot connect to Ollama. Please make sure Ollama is running. "
            "Open a terminal and run: ollama serve"
        )
    except requests.exceptions.Timeout:
        error = "It took a bit too long to respond. Please try again."
    except requests.exceptions.HTTPError as exc:
        error = f"Ollama returned an error: {exc}. Check your model using: ollama list"
    except Exception as exc:
        error = f"Something went wrong: {exc}"

    return render_template("index.html", error=error)


if __name__ == "__main__":
    port = int(os.getenv("PORT", "5001"))
    app.run(debug=True, host="127.0.0.1", port=port)
