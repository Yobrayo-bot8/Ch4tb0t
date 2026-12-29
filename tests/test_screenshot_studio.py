import io

import pytest
from PIL import Image

from screenshot_studio import _json_payload, render_annotations, validate_actions


def sample_image():
    image = Image.new("RGB", (320, 240), "white")
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return buf.getvalue()


def test_json_payload_accepts_plain_model_json():
    payload = _json_payload('{"actions":[{"type":"circle","box":[0.1,0.1,0.2,0.2]}]}')
    assert payload["actions"][0]["type"] == "circle"


def test_validate_actions_rejects_out_of_bounds_and_keeps_valid():
    payload = {"actions": [
        {"type": "arrow", "points": [[0.1, 0.2], [0.8, 0.7]]},
        {"type": "circle", "box": [0.9, 0.9, 0.4, 0.4]},
        {"type": "bracket", "box": [0.2, 0.2, 0.5, 0.6], "side": "right"},
    ]}
    actions = validate_actions(payload)
    assert [item["type"] for item in actions] == ["arrow", "bracket"]
    assert actions[1]["side"] == "right"


def test_validate_actions_requires_real_marks():
    with pytest.raises(ValueError, match="could not identify"):
        validate_actions({"actions": [{"type": "arrow", "points": [[2, 2], [3, 3]]}]})


def test_render_annotations_keeps_dimensions_and_original_pixels_outside_marks():
    source = sample_image()
    actions = validate_actions({"actions": [
        {"type": "arrow", "points": [[0.1, 0.1], [0.5, 0.5]], "width": 0.008},
        {"type": "circle", "box": [0.6, 0.2, 0.2, 0.2], "style": "handdrawn"},
        {"type": "number", "points": [[0.2, 0.8]], "number": "1", "style": "circled"},
        {"type": "bracket", "box": [0.75, 0.55, 0.1, 0.3], "side": "left"},
    ]})
    output = render_annotations(source, actions)
    original = Image.open(io.BytesIO(source)).convert("RGB")
    annotated = Image.open(io.BytesIO(output)).convert("RGB")
    assert annotated.size == original.size == (320, 240)
    assert annotated.getpixel((310, 230)) == original.getpixel((310, 230))
    assert annotated.getpixel((150, 120)) != original.getpixel((150, 120))


def test_action_limit_is_enforced():
    with pytest.raises(ValueError, match="maximum 18"):
        validate_actions({"actions": [{"type": "number", "points": [[0.5, 0.5]], "number": str(i)} for i in range(19)]})
