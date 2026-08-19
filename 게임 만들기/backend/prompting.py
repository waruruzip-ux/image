from .presets import all_presets

NEGATIVE = "extra fingers, malformed hands, duplicate props, duplicate character, multiple people, inconsistent outfit, inconsistent colors, text, watermark"

def plan_prompt(character, expression_id, action_id, user_prompt, design_changes):
    presets = all_presets()
    expression = next((x for x in presets["expressions"] if x["id"] == expression_id), presets["expressions"][0])
    action = next((x for x in presets["actions"] if x["id"] == action_id), presets["actions"][0])
    identity = character["trigger_word"]
    rules = character.get("design_rules") or "preserve the original anime character design, hairstyle, colors, art style and default outfit"
    change = f"Requested design or background change: {design_changes}. Override only those explicitly requested details." if design_changes.strip() else "Do not change the default outfit or art style."
    custom = f"Additional scene direction (preserve meaning): {user_prompt}." if user_prompt.strip() else ""
    prompt = ", ".join(filter(None, [
        f"single anime illustration of {identity}", expression["prompt"], action["prompt"],
        f"scene prop: {action['prop']}" if action["prop"] != "none" else "",
        rules, change, custom, "coherent anatomy, correct hand-to-object interaction, polished high-quality illustration",
        f"avoid: {NEGATIVE}"
    ]))
    return {"prompt": prompt, "prop": action["prop"], "expression": expression["name"], "action": action["name"]}

