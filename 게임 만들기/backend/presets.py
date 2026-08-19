EXPRESSIONS = [
    ("smile", "웃음", "a warm joyful smile, bright expressive eyes"),
    ("cry", "울음", "crying with visible tears, sorrowful expression"),
    ("angry", "화남", "angry expression, furrowed brows"),
    ("surprised", "놀람", "surprised expression, widened eyes"),
    ("embarrassed", "당황", "flustered embarrassed expression, slight blush"),
    ("sleepy", "졸림", "sleepy expression, half-closed eyes"),
]

ACTIONS = [
    ("walk", "걷기", "walking naturally", "none"),
    ("run", "달리기", "running dynamically", "none"),
    ("read", "독서", "reading an open book held naturally in both hands", "book"),
    ("eat", "식사", "eating naturally at a table", "food, plate and cutlery"),
    ("cook", "요리", "cooking with a frying pan, hands interacting correctly", "frying pan and cooking utensils"),
    ("study", "공부", "studying attentively at a desk", "notebook, pencil and desk"),
    ("battle", "전투", "in a dynamic battle-ready pose", "appropriate fantasy weapon"),
    ("rest", "휴식", "resting comfortably in a relaxed pose", "cushion"),
]

def all_presets():
    return {
        "expressions": [{"id": i, "name": n, "prompt": p} for i, n, p in EXPRESSIONS],
        "actions": [{"id": i, "name": n, "prompt": p, "prop": prop} for i, n, p, prop in ACTIONS],
    }

