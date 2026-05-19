from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRONT = ROOT / "frontend"


def test_noir_frontend_contains_required_game_layout():
    html = (FRONT / "index.html").read_text(encoding="utf-8")
    required = [
        'id="startMenu"',
        'id="settingsPanel"',
        'id="micSelect"',
        'id="micMeter"',
        'id="gameScene"',
        'id="caseDiary"',
        'id="notebook"',
        'id="suspectSprite"',
        'id="deskLamp"',
        'Начать расследование',
        'Проверить голос',
        'Поймал на лжи',
    ]
    missing = [x for x in required if x not in html]
    assert not missing, missing


def test_noir_assets_and_styles_are_present():
    css = (FRONT / "style.css").read_text(encoding="utf-8")
    js = (FRONT / "app.js").read_text(encoding="utf-8")
    assert "black-paper.png" in css
    assert "@keyframes lampFlicker" in css
    assert "@keyframes menuRain" in css
    assert ".suspect.nervous" in css
    assert ".notebook.open" in css
    assert "navigator.mediaDevices.enumerateDevices" in js
    assert "getUserMedia" in js
    assert "localStorage" in js
    assert "setEmotion" in js
    assert "background-size:900px 420px" in css
    assert "background-position:-300px 0" in css
    assert "background-position:-600px 0" in css
    for rel in [
        "assets/textures/black-paper.png",
        "assets/photos/noir-city.jpg",
        "assets/photos/case-desk.jpg",
        "assets/photos/interrogation-room.jpg",
        "assets/icons/microphone.svg",
        "assets/icons/send.svg",
        "assets/icons/account-tie.svg",
        "assets/icons/fingerprint.svg",
        "assets/sprites/suspect-sprite.svg",
        "assets/sprites/lamp.svg",
        "assets/sprites/desk.svg",
        "assets/ATTRIBUTION.md",
    ]:
        assert (FRONT / rel).exists(), rel


def test_design_polish_contract_prevents_visible_overlap_regressions():
    html = (FRONT / "index.html").read_text(encoding="utf-8")
    css = (FRONT / "style.css").read_text(encoding="utf-8")
    required_html = [
        'class="scene-plate"',
        'class="action-caption"',
        'class="input-actions"',
        'class="case-stack-title"',
        'class="meter-label"',
        'Аудио-канал',
    ]
    required_css = [
        "DESIGN-POLISH-V2",
        "grid-template-areas",
        '"door diary room chat tools"',
        '"door diary input input tools"',
        "min-height:0",
        "overflow-y:auto",
        ".dialog-panel{grid-area:input",
        ".suspect{position:absolute",
        ".chat-ledger{grid-area:chat",
        ".case-stack{grid-area:tools",
        ".notebook-cover{position:static",
        ".notebook-pages{opacity:1",
        ".msg.suspect{position:static",
        "DESIGN-POLISH-V3.1",
        "minmax(238px,280px)",
        "minmax(300px,360px)",
    ]
    missing = [x for x in required_html if x not in html] + [x for x in required_css if x not in css]
    assert not missing, missing
