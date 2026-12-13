import math
import random
import time

import streamlit as st

st.set_page_config(page_title="Fretboard Trainer (Shout Out to ma Boy Tre!)", page_icon="🎸", layout="wide")

# ---------------------------------------------------------------------------
# Music data
# ---------------------------------------------------------------------------
SHARP_NAMES = ["C", "C♯", "D", "D♯", "E", "F", "F♯", "G", "G♯", "A", "A♯", "B"]
FLAT_NAMES = ["C", "D♭", "D", "E♭", "E", "F", "G♭", "G", "A♭", "A", "B♭", "B"]

# Standard tunings, lowest string first: (label, pitch class 0=C .. 11=B)
TUNINGS = {
    "Bass": [("E", 4), ("A", 9), ("D", 2), ("G", 7)],
    "Guitar": [("E", 4), ("A", 9), ("D", 2), ("G", 7), ("B", 11), ("e", 4)],
}

PREFILL_OPTIONS = {"0%": 0.0, "33%": 1 / 3, "66%": 2 / 3}
SINGLE_DOTS = {3, 5, 7, 9, 15, 17, 19, 21}
DOUBLE_DOTS = {12, 24}
REVEAL_AFTER = 3  # misses on one cell before the answer is shown


def note_name(pc: int, style: str) -> str:
    if style == "Sharps (♯)":
        return SHARP_NAMES[pc]
    if style == "Flats (♭)":
        return FLAT_NAMES[pc]
    sharp, flat = SHARP_NAMES[pc], FLAT_NAMES[pc]
    return sharp if sharp == flat else f"{sharp}/{flat}"


def fmt_time(seconds: float) -> str:
    m, s = divmod(int(seconds), 60)
    return f"{m}:{s:02d}"


# ---------------------------------------------------------------------------
# References (toggleable help panels). Add new ones to REFERENCES.
# Each function receives the current accidental style and the active quiz.
# ---------------------------------------------------------------------------
WOOD, WOOD_DARK, CREAM, GOLD, GREEN = "#6b4226", "#4a2c17", "#f3e6cc", "#f5c542", "#4caf50"


def ref_chromatic(style, q):
    st.markdown(" → ".join(f"**{note_name(pc, style)}**" for pc in range(12)) + " → **C**")
    st.caption("Every fret is one half step. There is no sharp/flat between **B–C** or **E–F**.")


def ref_circle_of_fifths(style, q):
    majors = ["C", "G", "D", "A", "E", "B", "F♯/G♭", "D♭", "A♭", "E♭", "B♭", "F"]
    minors = ["Am", "Em", "Bm", "F♯m", "C♯m", "G♯m", "E♭m", "B♭m", "Fm", "Cm", "Gm", "Dm"]
    size, c = 280, 140
    parts = [
        f'<svg viewBox="0 0 {size} {size}" width="{size}" height="{size}" xmlns="http://www.w3.org/2000/svg">',
        f'<circle cx="{c}" cy="{c}" r="135" fill="{WOOD}"/>',
        f'<circle cx="{c}" cy="{c}" r="92" fill="{WOOD_DARK}"/>',
        f'<circle cx="{c}" cy="{c}" r="52" fill="{CREAM}"/>',
        f'<text x="{c}" y="{c - 4}" text-anchor="middle" font-size="13" font-weight="700" fill="{WOOD_DARK}">5ths ↻</text>',
        f'<text x="{c}" y="{c + 14}" text-anchor="middle" font-size="13" font-weight="700" fill="{WOOD_DARK}">4ths ↺</text>',
    ]
    for i in range(12):
        a = math.radians(i * 30)
        for r, label, fs, color in ((114, majors[i], 15 if len(majors[i]) < 3 else 10, "#fff"),
                                    (72, minors[i], 11 if len(minors[i]) < 4 else 9, "#e8d7b5")):
            x, y = c + r * math.sin(a), c - r * math.cos(a)
            parts.append(
                f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="middle" dominant-baseline="central" '
                f'font-size="{fs}" font-weight="700" fill="{color}">{label}</text>'
            )
    parts.append("</svg>")
    st.html("".join(parts))
    st.caption(
        "Outer ring: major keys. Inner ring: relative minors. Clockwise goes up a **5th**; "
        "counter-clockwise goes up a **4th**, which is the BEADGCF order."
    )


def ref_beadgcf(style, q):
    present = {label.upper() for label, _ in q["strings"]} - {"B"}  # B string breaks the pattern
    chips = "".join(
        f'<span style="display:inline-block;margin:2px;padding:6px 12px;border-radius:8px;font-weight:700;'
        f'background:{GOLD if ch in present else WOOD};color:{WOOD_DARK if ch in present else CREAM}">{ch}</span>'
        for ch in "BEADGCF"
    )
    st.html(f"<div>{chips}<span style='margin-left:6px'>→</span></div>")
    st.caption(
        "Moving one string to the right at the **same fret** steps forward one letter in BEADGCF, "
        "because each string is a 4th above the last. Highlighted letters are your open strings."
        + (" On guitar, the **B string breaks the pattern**: G→B is a major 3rd." if q["instrument"] == "Guitar" else "")
    )


def interval_svg(d_string, d_fret, style):
    """Mini neck (E A D G, frets 0-5) showing root G at E/3 and the target note."""
    strings = TUNINGS["Bass"]
    rs, rf = 0, 3
    ts, tf = rs + d_string, rf + d_fret
    sx = lambda s: 44 + s * 38
    cy = lambda f: 45 + f * 30  # centre of the row for fret f
    w, h = 186, 30 + 6 * 30 + 6
    parts = [
        f'<svg viewBox="0 0 {w} {h}" width="{w}" height="{h}" xmlns="http://www.w3.org/2000/svg">',
        f'<rect x="0" y="0" width="{w}" height="{h}" rx="10" fill="{WOOD}"/>',
    ]
    for s, (label, _) in enumerate(strings):
        parts.append(f'<text x="{sx(s)}" y="20" text-anchor="middle" font-size="13" font-weight="700" fill="{CREAM}">{label}</text>')
    for f in range(6):
        y = 30 + (f + 1) * 30
        parts.append(f'<line x1="30" y1="{y}" x2="{w - 12}" y2="{y}" stroke="{CREAM if f == 0 else "#c8c8c8"}" stroke-width="{6 if f == 0 else 2}"/>')
        parts.append(f'<text x="16" y="{cy(f)}" text-anchor="middle" dominant-baseline="central" font-size="10" fill="#e8d7b5">{"0" if f == 0 else f}</text>')
    for s in range(len(strings)):
        parts.append(f'<line x1="{sx(s)}" y1="30" x2="{sx(s)}" y2="{h - 6}" stroke="#d8d0c0" stroke-width="1.5" opacity=".7"/>')
    parts.append(f'<line x1="{sx(rs)}" y1="{cy(rf)}" x2="{sx(ts)}" y2="{cy(tf)}" stroke="#fff" stroke-width="2" stroke-dasharray="4 3"/>')
    for s, f, fill, txt in ((rs, rf, GOLD, WOOD_DARK), (ts, tf, GREEN, "#fff")):
        name = note_name((strings[s][1] + f) % 12, style)
        parts.append(f'<circle cx="{sx(s)}" cy="{cy(f)}" r="13" fill="{fill}" stroke="#fff" stroke-width="1.5"/>')
        parts.append(
            f'<text x="{sx(s)}" y="{cy(f)}" text-anchor="middle" dominant-baseline="central" '
            f'font-size="{12 if len(name) <= 2 else 7}" font-weight="700" fill="{txt}">{name}</text>'
        )
    parts.append("</svg>")
    return "".join(parts)


def make_formula_ref(d_string, d_fret, description):
    def ref(style, q):
        img_col, text_col = st.columns([1, 1], vertical_alignment="center")
        with img_col:
            st.html(interval_svg(d_string, d_fret, style))
        with text_col:
            st.markdown(f"**{description}**")
            st.caption("Gold = root, green = target. \"Up\" means toward the body (a higher fret).")
            if q["instrument"] == "Guitar":
                st.caption("Crossing from the **G string to the B string**? Go **one fret further up**.")

    return ref


def ref_full_board(style, q):
    head = "".join(f'<th style="color:{CREAM};padding:4px 0">{label}</th>' for label, _ in q["strings"])
    rows = []
    for f in range(q["frets"] + 1):
        # the nut gets a thick cream line, every other fret a thin silver wire
        base = "padding:3px 0;text-align:center;font-weight:700;" + (
            f"border-bottom:6px solid {CREAM};" if f == 0 else "border-bottom:2px solid #c8c8c8;"
        )
        tds = [
            f'<td style="{base}color:#e8d7b5;font-size:.75em;font-weight:400;text-align:right;padding-right:8px">'
            f'{"Open" if f == 0 else f}</td>'
        ]
        for _, open_pc in q["strings"]:
            pc = (open_pc + f) % 12
            natural = SHARP_NAMES[pc] == FLAT_NAMES[pc]
            look = f"color:{CREAM};" if natural else "color:#cdb894;font-size:.75em;"
            tds.append(f'<td style="{base}{look}">{note_name(pc, style)}</td>')
        rows.append(f"<tr>{''.join(tds)}</tr>")
    st.html(
        f'<table style="border-collapse:collapse;width:100%;max-width:360px;background:{WOOD};border-radius:8px">'
        f"<tr><th></th>{head}</tr>{''.join(rows)}</table>"
    )
    st.caption("Natural notes are bright; sharps/flats are dimmed.")



REFERENCES = {
    "Chromatic scale": ref_chromatic,
    "Circle of fifths": ref_circle_of_fifths,
    "Across the neck": ref_beadgcf,
    "Octave formula": make_formula_ref(2, 2, "Two strings right, two frets up"),
    "Fourth formula": make_formula_ref(1, 0, "One string right, same fret"),
    "Fifth formula": make_formula_ref(1, 2, "One string right, two frets up"),
    "Major third formula": make_formula_ref(1, -1, "One string right, one fret down"),
    "Minor third formula": make_formula_ref(1, -2, "One string right, two frets down"),
    "Major seventh formula": make_formula_ref(2, 1, "Two strings right, one fret up"),
    "Full completed fretboard": ref_full_board,
}




# ---------------------------------------------------------------------------
# Quiz state & callbacks
# ---------------------------------------------------------------------------
if "quiz" not in st.session_state:
    st.session_state.quiz = None
if "history" not in st.session_state:
    st.session_state.history = []


def next_blank(q, after=None):
    """Next unsolved cell, walking up the current string, then the next string."""
    order = [(s, f) for s in range(len(q["strings"])) for f in range(q["frets"] + 1)]
    open_cells = [c for c in order if c not in q["given"] and c not in q["solved"]]
    if not open_cells:
        return None
    if after is None:
        return open_cells[0]
    later = [c for c in open_cells if order.index(c) > order.index(after)]
    return later[0] if later else open_cells[0]


def start_quiz():
    ss = st.session_state
    strings = TUNINGS[ss.instrument]
    frets = ss.num_frets
    cells = [(s, f) for s in range(len(strings)) for f in range(frets + 1)]
    given = set(random.sample(cells, round(len(cells) * PREFILL_OPTIONS[ss.prefill])))
    q = {
        "instrument": ss.instrument,
        "strings": strings,
        "frets": frets,
        "prefill": ss.prefill,
        "answers": {(s, f): (strings[s][1] + f) % 12 for s, f in cells},
        "given": given,
        "solved": set(),
        "misses": {},
        "mistakes": 0,
        "wrong_cell": None,
        "feedback": None,
        "start": time.time(),
        "end": None,
        "recorded": False,
    }
    q["selected"] = next_blank(q)
    if q["selected"] is None:  # nothing to fill in (shouldn't happen, but be safe)
        q["end"] = q["start"]
    ss.quiz = q


def stop_quiz():
    st.session_state.quiz = None


def select_cell(cell):
    q = st.session_state.quiz
    q["selected"] = cell
    q["wrong_cell"] = None
    q["feedback"] = None


def guess(pc):
    q = st.session_state.quiz
    cell = q["selected"]
    if cell is None or q["end"] is not None:
        return
    style = st.session_state.accidentals
    correct = q["answers"][cell]
    string_label = q["strings"][cell[0]][0]
    where = f"{string_label} string, {'open' if cell[1] == 0 else f'fret {cell[1]}'}"

    if pc == correct:
        q["solved"].add(cell)
        q["wrong_cell"] = None
        q["feedback"] = ("success", f"✓ {note_name(pc, style)} — {where}")
        q["selected"] = next_blank(q, cell)
        if q["selected"] is None:
            q["end"] = time.time()
    else:
        q["misses"][cell] = q["misses"].get(cell, 0) + 1
        q["mistakes"] += 1
        q["wrong_cell"] = cell
        msg = f"✗ Not {note_name(pc, style)} ({where}). Try again."
        if q["misses"][cell] >= REVEAL_AFTER:
            msg += f" Hint: it's **{note_name(correct, style)}** — click it to lock it in."
        q["feedback"] = ("error", msg)


# ---------------------------------------------------------------------------
# Scales tab
# ---------------------------------------------------------------------------
# Semitones above the root, with the degree label for each note.
SCALES = {
    "Major": ([0, 2, 4, 5, 7, 9, 11], ["1", "2", "3", "4", "5", "6", "7"]),
    "Minor": ([0, 2, 3, 5, 7, 8, 10], ["1", "2", "♭3", "4", "5", "♭6", "♭7"]),
    "Pentatonic": ([0, 3, 5, 7, 10], ["1", "♭3", "4", "5", "♭7"]),  # minor pentatonic
}
# Semitones from root to its relative major/minor root, and what that scale is called.
RELATIVE = {
    "Major": (9, "minor"),
    "Minor": (3, "major"),
    "Pentatonic": (3, "major pentatonic"),
}
STEP_NAMES = {1: "H", 2: "W", 3: "W+H"}
ROOT_STRINGS = 2  # roots can be picked on the two lowest strings (low E and A)


def scale_positions(strings, root, intervals, max_fret=24):
    """One octave of the scale, ascending from root (string, fret).

    Each next note stays on the current string if it fits in a 4-fret hand
    position around the root, otherwise moves to the next string up.
    """
    opens = [0]  # absolute pitch of each open string, in semitones above the lowest
    for (_, a), (_, b) in zip(strings, strings[1:]):
        opens.append(opens[-1] + (b - a) % 12)
    rs, rf = root
    lo, hi = max(0, rf - 1), rf + 3
    root_pitch = opens[rs] + rf
    positions, cur = [root], rs
    for iv in intervals[1:] + [12]:
        pitch = root_pitch + iv
        cands = [(s, pitch - opens[s]) for s in range(cur, len(strings)) if 0 <= pitch - opens[s] <= max_fret]
        if not cands:
            break
        in_box = [c for c in cands if lo <= c[1] <= hi]
        pick = in_box[0] if in_box else min(cands, key=lambda c: (max(lo - c[1], c[1] - hi), c[0]))
        positions.append(pick)
        cur = pick[0]
    return positions


def select_root(cell):
    ss = st.session_state
    ss.scale_root = None if ss.get("scale_root") == cell else cell


def render_scales():
    ss = st.session_state
    style = ss.accidentals
    strings = TUNINGS[ss.instrument]
    st.radio("Scale", list(SCALES), key="scale_type", horizontal=True)
    intervals, degrees = SCALES[ss.scale_type]

    root = ss.get("scale_root")
    marks = {}
    if root is not None:
        positions = scale_positions(strings, root, intervals)
        marks = {cell: i for i, cell in enumerate(positions)}
    frets = max([ss.num_frets] + [f for _, f in marks])

    left, right = st.columns([3, 2], gap="large")
    with left:
        n_strings = len(strings)
        col_spec = [0.7] + [1] * n_strings
        with st.container(key="scale_neck"):
            with st.container(key="scale_neck_head"):
                head = st.columns(col_spec, gap="small")
                for s, (label, _) in enumerate(strings):
                    head[s + 1].markdown(label)
            for f in range(frets + 1):
                with st.container(key=f"sfret_{f}"):
                    cols = st.columns(col_spec, gap="small", vertical_alignment="center")
                    dots = " ••" if f in DOUBLE_DOTS else " •" if f in SINGLE_DOTS else ""
                    cols[0].markdown(
                        f"<div class='fret-label'>{'Open' if f == 0 else f}{dots}</div>",
                        unsafe_allow_html=True,
                    )
                    for s, (_, open_pc) in enumerate(strings):
                        cell = (s, f)
                        name = note_name((open_pc + f) % 12, style)
                        pickable = s < ROOT_STRINGS
                        if cell in marks:
                            # intervals stop below 12, so only the root and its octave share its pitch class
                            is_root = (open_pc + f) % 12 == (strings[root[0]][1] + root[1]) % 12
                            kind, label = ("root" if is_root else "note"), name
                        elif pickable:
                            kind, label = "pick", name
                        else:
                            kind, label = "off", "·"
                        cols[s + 1].button(
                            label,
                            key=f"sc_{kind}_{s}_{f}",
                            on_click=select_root if pickable else None,
                            args=(cell,) if pickable else None,
                            disabled=not pickable,
                            width="stretch",
                        )

    with right:
        if root is None:
            st.info(
                "Pick a **scale type** above, then click a note on the **low E** or **A** string "
                "to use it as the root. The scale is highlighted from that root up to its octave."
            )
            return
        root_pc = (strings[root[0]][1] + root[1]) % 12
        root_name = note_name(root_pc, style)
        title = f"{root_name} {ss.scale_type.lower()}" + (" (minor pentatonic)" if ss.scale_type == "Pentatonic" else "")
        st.subheader(title)

        notes = [note_name((root_pc + iv) % 12, style) for iv in intervals] + [root_name]
        chips = "".join(
            f'<span style="display:inline-block;margin:2px;padding:6px 10px;border-radius:8px;font-weight:700;'
            f'text-align:center;background:{GOLD if i in (0, len(notes) - 1) else GREEN};'
            f'color:{WOOD_DARK if i in (0, len(notes) - 1) else "#fff"}">{n}'
            f'<br><span style="font-size:.7em;font-weight:400">{deg}</span></span>'
            for i, (n, deg) in enumerate(zip(notes, degrees + ["8"]))
        )
        st.html(f"<div>{chips}</div>")

        steps = [b - a for a, b in zip(intervals, intervals[1:] + [12])]
        st.markdown("**Steps:** " + " – ".join(STEP_NAMES[x] for x in steps))
        st.caption("W = whole step (2 frets), H = half step (1 fret).")

        shift, rel_kind = RELATIVE[ss.scale_type]
        rel_name = note_name((root_pc + shift) % 12, style)
        st.markdown(
            f"**Relative {rel_kind}:** {rel_name} {rel_kind} — same notes, starting from **{rel_name}**."
        )
        st.caption("Gold = root and octave, green = scale notes. Click the root again to clear it.")
        if len(marks) < len(intervals) + 1:
            st.warning("Part of this scale runs off the neck from this root. Try a root lower down.")


# ---------------------------------------------------------------------------
# Styling
# ---------------------------------------------------------------------------
st.markdown(
    """
<style>
.st-key-neck {
    max-width: 620px;
    background: linear-gradient(90deg, #4a2c17, #6b4226 50%, #4a2c17);
    padding: 10px 14px 14px;
    border-radius: 10px;
    box-shadow: 0 4px 14px rgba(0,0,0,.35);
}
.st-key-neck_head p { color: #f3e6cc; font-weight: 700; text-align: center; margin: 0; }
[class*="st-key-fret_"] { border-bottom: 3px solid #c8c8c8; padding: 4px 0; }
.st-key-fret_0 { border-bottom: 8px solid #f1ead8; }  /* the nut */
[class*="st-key-fret_"] .fret-label { color: #e8d7b5; font-size: .8rem; text-align: right; white-space: nowrap; }

[class*="st-key-cell_"] button {
    min-height: 2.3rem; padding: 0 2px; border-radius: 999px; font-weight: 700;
}
[class*="st-key-cell_"] button p { color: inherit !important; font-weight: 700; font-size: .95rem; }
[class*="st-key-cell_blank"] button {
    background: rgba(0,0,0,.25); color: #cdb894; border: 1px dashed rgba(255,255,255,.35);
}
[class*="st-key-cell_blank"] button:hover { background: rgba(255,255,255,.12); color: #fff; }
[class*="st-key-cell_sel"] button {
    background: #f5c542; color: #2a1d10; border: 2px solid #fff; box-shadow: 0 0 10px #f5c542;
}
[class*="st-key-cell_wrong"] button {
    background: #d9534f; color: #fff; border: 2px solid #fff; box-shadow: 0 0 10px #d9534f;
}
[class*="st-key-cell_given"] button,
[class*="st-key-cell_given"] button:disabled {
    background: #efe6d2 !important; color: #3b2a1a !important; border: none !important; opacity: 1 !important;
}
[class*="st-key-cell_solved"] button,
[class*="st-key-cell_solved"] button:disabled {
    background: #4caf50 !important; color: #fff !important; border: none !important; opacity: 1 !important;
}
[class*="st-key-pick_"] button { min-height: 2.8rem; font-size: 1.1rem; font-weight: 700; }

/* Scales tab neck (reuses the trainer neck look) */
.st-key-scale_neck {
    max-width: 620px;
    background: linear-gradient(90deg, #4a2c17, #6b4226 50%, #4a2c17);
    padding: 10px 14px 14px;
    border-radius: 10px;
    box-shadow: 0 4px 14px rgba(0,0,0,.35);
}
.st-key-scale_neck_head p { color: #f3e6cc; font-weight: 700; text-align: center; margin: 0; }
[class*="st-key-sfret_"] { border-bottom: 3px solid #c8c8c8; padding: 4px 0; }
.st-key-sfret_0 { border-bottom: 8px solid #f1ead8; }
[class*="st-key-sfret_"] .fret-label { color: #e8d7b5; font-size: .8rem; text-align: right; white-space: nowrap; }
[class*="st-key-sc_"] button {
    min-height: 2.3rem; padding: 0 2px; border-radius: 999px; font-weight: 700;
}
[class*="st-key-sc_"] button p { color: inherit !important; font-weight: 700; font-size: .95rem; }
[class*="st-key-sc_pick"] button {
    background: rgba(0,0,0,.25); color: #cdb894; border: 1px dashed rgba(255,255,255,.35);
}
[class*="st-key-sc_pick"] button:hover { background: rgba(255,255,255,.12); color: #fff; }
[class*="st-key-sc_off"] button:disabled {
    background: transparent !important; color: rgba(255,255,255,.25) !important; border: none !important;
}
[class*="st-key-sc_root"] button,
[class*="st-key-sc_root"] button:disabled {
    background: #f5c542 !important; color: #2a1d10 !important; border: 2px solid #fff !important;
    box-shadow: 0 0 10px #f5c542; opacity: 1 !important;
}
[class*="st-key-sc_note"] button,
[class*="st-key-sc_note"] button:disabled {
    background: #4caf50 !important; color: #fff !important; border: none !important; opacity: 1 !important;
}

/* Phones: Streamlit stacks columns on narrow screens; keep the neck and keypad as grids */
.st-key-neck [data-testid="stHorizontalBlock"],
.st-key-scale_neck [data-testid="stHorizontalBlock"],
.st-key-picker [data-testid="stHorizontalBlock"] {
    flex-wrap: nowrap !important; gap: 4px !important;
}
.st-key-neck [data-testid="stColumn"],
.st-key-scale_neck [data-testid="stColumn"],
.st-key-picker [data-testid="stColumn"] {
    min-width: 0 !important;
}
@media (max-width: 640px) {
    .st-key-neck, .st-key-scale_neck { padding: 8px 6px 10px; }
    [class*="st-key-cell_"] button, [class*="st-key-sc_"] button { min-height: 2rem; }
    [class*="st-key-cell_"] button p, [class*="st-key-sc_"] button p { font-size: .75rem; }
    [class*="st-key-sfret_"] .fret-label { font-size: .65rem; }
    [class*="st-key-pick_"] button { min-height: 2.4rem; padding: 0 2px; }
    [class*="st-key-pick_"] button p { font-size: .8rem; }
    [class*="st-key-fret_"] .fret-label { font-size: .65rem; }
}
</style>
""",
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Sidebar: settings
# ---------------------------------------------------------------------------
with st.sidebar:
    st.header("Settings")
    st.radio("Instrument", ["Guitar", "Bass"], key="instrument", horizontal=True)
    st.radio("Prefilled notes", list(PREFILL_OPTIONS), key="prefill", horizontal=True, index=1)
    st.slider("Frets shown (after open string)", 3, 15, 12, key="num_frets")
    st.radio("Note names", ["Sharps (♯)", "Flats (♭)", "Both"], key="accidentals")

    st.subheader("References")
    shown_refs = [name for name in REFERENCES if st.toggle(name, key=f"ref_{name}")]

    if st.session_state.quiz is not None:
        st.caption("Instrument, prefill and fret changes apply on the next Start.")

# ---------------------------------------------------------------------------
# Main area
# ---------------------------------------------------------------------------
def render_trainer():
    q = st.session_state.quiz
    style = st.session_state.accidentals

    c1, c2, _ = st.columns([1, 1, 4])
    c1.button("Start!" if q is None else "Restart", type="primary", on_click=start_quiz, width="stretch")
    if q is not None:
        c2.button("Stop", on_click=stop_quiz, width="stretch")

    if q is None:
        st.info(
            "Choose your settings in the sidebar and press **Start!**. Fill in every blank cell "
            "on the neck: click a cell (or use the highlighted one), then pick its note."
        )
        if st.session_state.history:
            st.subheader("Your runs this session")
            st.dataframe(st.session_state.history, hide_index=True)
        return

    left, right = st.columns([3, 2], gap="large")

    # ----- Neck + note picker ---------------------------------------------------
    with left:
        n_strings = len(q["strings"])
        col_spec = [0.7] + [1] * n_strings

        with st.container(key="neck"):
            with st.container(key="neck_head"):
                head = st.columns(col_spec, gap="small")
                for s, (label, _) in enumerate(q["strings"]):
                    head[s + 1].markdown(label)

            for f in range(q["frets"] + 1):
                with st.container(key=f"fret_{f}"):
                    cols = st.columns(col_spec, gap="small", vertical_alignment="center")
                    dots = " ••" if f in DOUBLE_DOTS else " •" if f in SINGLE_DOTS else ""
                    cols[0].markdown(
                        f"<div class='fret-label'>{'Open' if f == 0 else f}{dots}</div>",
                        unsafe_allow_html=True,
                    )
                    for s in range(n_strings):
                        cell = (s, f)
                        name = note_name(q["answers"][cell], style)
                        if cell in q["given"]:
                            cols[s + 1].button(name, key=f"cell_given_{s}_{f}", disabled=True, width="stretch")
                        elif cell in q["solved"]:
                            cols[s + 1].button(name, key=f"cell_solved_{s}_{f}", disabled=True, width="stretch")
                        else:
                            if cell == q["selected"]:
                                state = "wrong" if cell == q["wrong_cell"] else "sel"
                                label = "✗" if state == "wrong" else "?"
                            else:
                                state, label = "blank", "·"
                            cols[s + 1].button(
                                label,
                                key=f"cell_{state}_{s}_{f}",
                                on_click=select_cell,
                                args=(cell,),
                                width="stretch",
                                disabled=q["end"] is not None,
                            )

        if q["end"] is None:
            st.markdown("#### Which note is the highlighted cell?")
            with st.container(key="picker"):
                for row in (range(0, 6), range(6, 12)):
                    pick_cols = st.columns(6, gap="small")
                    for i, pc in enumerate(row):
                        pick_cols[i].button(
                            note_name(pc, style),
                            key=f"pick_{pc}",
                            on_click=guess,
                            args=(pc,),
                            width="stretch",
                            disabled=q["selected"] is None,
                        )

    # ----- Status, feedback, references ----------------------------------------
    with right:
        total_blank = len(q["answers"]) - len(q["given"])
        solved = len(q["solved"])

        if q["end"] is None:

            # Tick in the browser so the timer doesn't need a server round trip every second
            # (that constant rerunning left phones stuck "loading").
            elapsed = time.time() - q["start"]
            st.iframe(
                f"""
    <style>
      body {{ margin: 0; font-family: "Source Sans Pro", sans-serif; color: #31333f; }}
      @media (prefers-color-scheme: dark) {{ body {{ color: #fafafa; }} }}
      .label {{ font-size: 14px; }}
      .value {{ font-size: 36px; line-height: 1.3; }}
    </style>
    <div class="label">Time</div>
    <div class="value" id="t"></div>
    <script>
      const start = Date.now() - {elapsed * 1000:.0f};
      const el = document.getElementById("t");
      function tick() {{
        const s = Math.floor((Date.now() - start) / 1000);
        el.textContent = Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0");
      }}
      tick();
      setInterval(tick, 250);
    </script>
    """,
                height=72,
            )
        else:
            st.metric("Final time", fmt_time(q["end"] - q["start"]))

        m1, m2 = st.columns(2)
        m1.metric("Filled", f"{solved} / {total_blank}")
        m2.metric("Mistakes", q["mistakes"])
        st.progress(solved / total_blank if total_blank else 1.0)

        if q["feedback"]:
            kind, msg = q["feedback"]
            (st.success if kind == "success" else st.error)(msg)

        if q["end"] is not None:
            first_try = total_blank - len(q["misses"])
            accuracy = 100 * first_try / total_blank if total_blank else 100
            st.success(
                f"🎉 Neck complete in **{fmt_time(q['end'] - q['start'])}** with "
                f"**{q['mistakes']}** mistake(s). First-try accuracy: **{accuracy:.0f}%**."
            )
            if not q["recorded"]:
                q["recorded"] = True
                st.session_state.history.append(
                    {
                        "Instrument": q["instrument"],
                        "Frets": q["frets"],
                        "Prefilled": q["prefill"],
                        "Notes filled": total_blank,
                        "Time": fmt_time(q["end"] - q["start"]),
                        "Mistakes": q["mistakes"],
                        "First-try %": round(accuracy),
                    }
                )
                st.balloons()

        for name in shown_refs:
            with st.container(border=True):
                st.markdown(f"**{name}**")
                REFERENCES[name](style, q)

        if q["end"] is not None and st.session_state.history:
            st.subheader("Your runs this session")
            st.dataframe(st.session_state.history, hide_index=True)


st.title("🎸 Fretboard Trainer (Shout out to my boy Tre!)")
trainer_tab, scales_tab = st.tabs(["Fretboard Trainer", "Relative Scales"])
with trainer_tab:
    render_trainer()
with scales_tab:
    render_scales()
