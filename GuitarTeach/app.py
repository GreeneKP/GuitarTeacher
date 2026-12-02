import random
import time

import streamlit as st

st.set_page_config(page_title="Fretboard Trainer", page_icon="🎸", layout="wide")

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
# Each function receives the current accidental style.
# ---------------------------------------------------------------------------
def ref_chromatic(style: str) -> None:
    st.markdown(" → ".join(f"**{note_name(pc, style)}**" for pc in range(12)) + " → **C**")
    st.caption("Every fret is one half step. There is no sharp/flat between **B–C** or **E–F**.")


REFERENCES = {
    "Chromatic scale": ref_chromatic,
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
st.title("🎸 Fretboard Trainer")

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
    st.stop()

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

        @st.fragment(run_every=1)
        def live_timer():
            st.metric("Time", fmt_time(time.time() - q["start"]))

        live_timer()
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
            REFERENCES[name](style)

    if q["end"] is not None and st.session_state.history:
        st.subheader("Your runs this session")
        st.dataframe(st.session_state.history, hide_index=True)
