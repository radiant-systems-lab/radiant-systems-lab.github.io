import marimo

__generated_with = "0.24.0"
app = marimo.App(width="medium", app_title="Week 9 - Too Big for the Doorbell")


@app.cell(hide_code=True)
def _():
    import marimo as mo
    import json
    return json, mo


@app.cell(hide_code=True)
async def _(json, mo):
    # Progress saving. On the course site, labs/gate/gate.js signs the student in
    # and tags this tab with an "rl" query parameter. The notebook runs in a web
    # worker, so it talks to that script over a BroadcastChannel named after the
    # tag, and the script makes the API calls. Opened any other way (marimo edit,
    # a plain export) there is no tag and nothing is saved.
    import sys as _sys

    class LabSync:
        def __init__(self, tab):
            from js import BroadcastChannel
            from pyodide.ffi import create_proxy

            self.state = {}
            self.last_submitted = None
            self._waiting = {}
            self._channel = BroadcastChannel.new("radiant-lab-" + tab)
            self._listener = create_proxy(self._receive)
            self._channel.onmessage = self._listener

        def _receive(self, event):
            try:
                message = json.loads(event.data)
            except (TypeError, ValueError):
                return
            waiting = self._waiting.pop(message.get("id"), None)
            if waiting is not None and not waiting.done():
                waiting.set_result(message)

        def _send(self, op, message_id, **fields):
            message = {"id": message_id, "op": op, "from": "notebook"}
            message.update(fields)
            self._channel.postMessage(json.dumps(message))

        async def _request(self, op, timeout=None, **fields):
            import asyncio
            import uuid

            message_id = uuid.uuid4().hex
            reply = asyncio.get_event_loop().create_future()
            self._waiting[message_id] = reply
            self._send(op, message_id, **fields)
            try:
                return await (reply if timeout is None else asyncio.wait_for(reply, timeout))
            except asyncio.TimeoutError:
                return {"ok": False, "error": "the page did not answer in time"}
            finally:
                self._waiting.pop(message_id, None)

        async def load(self):
            """Wait for sign-in, then return what this student saved before."""
            reply = await self._request("load")
            self.state = dict(reply.get("state") or {})
            return reply

        def record(self, **answers):
            """Remember these answers; the page saves them a moment later."""
            import uuid

            changed = {k: v for k, v in answers.items()
                       if k not in self.state or self.state[k] != v}
            if changed:
                self.state.update(changed)
                self._send("save", uuid.uuid4().hex, state=self.state)

        def record_once(self, **answers):
            """For marked questions: the first answer is the one that counts."""
            fresh = {k: v for k, v in answers.items()
                     if v is not None and self.state.get(k) is None}
            if fresh:
                self.record(**fresh)

        async def submit(self, **answers):
            """Save everything now and mark the lab as submitted."""
            self.state.update(answers)
            reply = await self._request("submit", timeout=45, state=self.state)
            if reply.get("ok"):
                self.last_submitted = reply.get("submittedAt") or "today"
            return reply

    def pick(options, value):
        """The label a radio should show for a saved value, or None."""
        return next((label for label, v in options.items() if v == value), None)

    lab_sync = None
    lab_status = {}
    saved = {}
    locked = False
    _tab = mo.query_params().get("rl") if "pyodide" in _sys.modules else None
    if _tab:
        lab_sync = LabSync(_tab)
        lab_status = await lab_sync.load()
        saved = dict(lab_sync.state)
        # Handed in means read-only: the server refuses any further writes,
        # so every control on the page is disabled to match.
        locked = bool(lab_status.get("locked") or lab_status.get("submitted"))
    return lab_status, lab_sync, locked, pick, saved


@app.cell(hide_code=True)
def _(mo):
    # Which marked questions have been answered. These count towards the grade, so
    # each one takes a single answer and then stops accepting input.
    get_given, set_given = mo.state({})
    return get_given, set_given


@app.cell(hide_code=True)
def _(get_given, locked, mo, pick, saved, set_given):
    def ask(prompt, options, correct, because, key):
        """A marked question. One answer, then the explanation. No second go."""
        labels = {value: label for label, value in options.items()}
        BREAK = chr(10) + chr(10)
        given = get_given().get(key, saved.get(key))

        def choose(value):
            if value is not None and get_given().get(key, saved.get(key)) is None:
                set_given(lambda d: dict(d, **{key: value}))

        radio = mo.ui.radio(
            options=options, label=prompt,
            value=pick(options, given),
            disabled=locked or given is not None,
            on_change=choose,
        )

        def render(value):
            answer = given if given is not None else value
            if answer is None:
                return mo.callout(
                    mo.md("This one is marked, so you get one answer. Take a moment."),
                    kind="neutral")
            ok = answer == correct
            head = ("**Right.** " if ok
                    else f"**Not quite. The answer is _{labels[correct]}_.** ")
            return mo.callout(mo.md(head + BREAK + because),
                              kind="success" if ok else "warn")

        def summarise(value):
            answer = given if given is not None else value
            if answer is None:
                return "not answered", None
            return labels[answer], answer == correct

        return radio, render, summarise
    return (ask,)


@app.cell(hide_code=True)
def _(mo):
    LAB_CSS = mo.Html(
        """
        <style>
          .w9-hero { border: 1px solid #e6e6e6; border-left: 6px solid #f1b82d;
                     background: #fffef8; border-radius: 12px; padding: 20px 24px; }
          .w9-eyebrow { color: #6a5314; font-size: .76rem; font-weight: 800;
                        letter-spacing: .08em; text-transform: uppercase; margin: 0 0 8px; }
          .w9-hero h1 { margin: 0 0 8px; font-size: 1.75rem; color: #111; line-height: 1.2; }
          .w9-hero p.sub { margin: 0; color: #3a3a3a; font-size: 1.02rem; line-height: 1.65; }
          .w9-hero p.sub code { background: #fff3cc; border: 1px solid #f2dfaa; padding: 0 5px;
                                border-radius: 4px; font-size: .92rem; }
          .w9-chips { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 14px; }
          .w9-chip { border: 1px solid #f2dfaa; background: #fff3cc; color: #62490a;
                     border-radius: 999px; padding: 4px 11px; font-size: .72rem;
                     font-weight: 800; letter-spacing: .04em; text-transform: uppercase; }
          .w9-chip-plain { border-color: #e0e0e0; background: #f4f4f4; color: #4a4a4a; }

          .w9-split { display: grid; grid-template-columns: 1.6fr 1fr; gap: 24px;
                      align-items: start; margin: 4px 0; }
          @media (max-width: 900px) { .w9-split { grid-template-columns: 1fr; } }
          .w9-split > .body p { margin: 0 0 12px; color: #2f2f2f;
                                font-size: 1rem; line-height: 1.7; }
          .w9-split > .body p:last-child { margin-bottom: 0; }
          .w9-split > .body ul { margin: 0 0 12px; padding-left: 24px;
                                 list-style: disc outside; }
          .w9-split > .body li { color: #2f2f2f; font-size: 1rem; line-height: 1.7;
                                 margin-bottom: 4px; }
          .w9-split > .body li:last-child { margin-bottom: 0; }
          .w9-split > .body li::marker { color: #6a5314; }
          .w9-split code { background: #f4f4f4; padding: 1px 5px; border-radius: 4px;
                           font-size: .88rem; }

          .w9-aside { border: 1px solid #e6e6e6; border-top: 4px solid #f1b82d;
                      border-radius: 12px; background: #fcfcfc; padding: 15px 17px; }
          .w9-aside h4 { margin: 0 0 10px; padding-left: 24px; font-size: .76rem;
                         color: #6a5314; font-weight: 800; letter-spacing: .06em;
                         text-transform: uppercase; }
          .w9-aside ol { margin: 0; padding-left: 24px; list-style: decimal outside; }
          .w9-aside li { color: #2f2f2f; font-size: .91rem; line-height: 1.5;
                         margin-bottom: 9px; }
          .w9-aside li:last-child { margin-bottom: 0; }
          .w9-aside li::marker { color: #6a5314; font-weight: 800; }
          .w9-aside .meta { border-top: 1px solid #ececec; margin-top: 13px;
                            padding-top: 11px; padding-left: 24px; }
          .w9-aside .meta div { display: flex; justify-content: space-between;
                                gap: 10px; font-size: .85rem; margin-bottom: 6px; }
          .w9-aside .meta div:last-child { margin-bottom: 0; }
          .w9-aside .meta dt { color: #6f6f6f; }
          .w9-aside .meta dd { margin: 0; color: #111; font-weight: 700; text-align: right; }

          .w9-question { border: 1px solid #f2dfaa; background: #fffdf5;
                         border-radius: 12px; padding: 14px 18px; margin: 18px 0; }
          .w9-question .lbl { color: #6a5314; font-size: .74rem; font-weight: 800;
                              letter-spacing: .06em; text-transform: uppercase; }
          .w9-question p { margin: 6px 0 0; color: #111; font-size: 1.06rem;
                           line-height: 1.55; font-style: italic; }

          .w9-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
                     gap: 12px; margin: 14px 0; }
          .w9-stat { border: 1px solid #e6e6e6; border-radius: 10px; background: #fff;
                     padding: 11px 13px; }
          .w9-stat .k { color: #6a5314; font-size: .72rem; font-weight: 800;
                        letter-spacing: .05em; text-transform: uppercase; }
          .w9-stat .v { display: block; color: #111; font-size: 1.45rem; font-weight: 800;
                        line-height: 1.2; margin-top: 2px; }
          .w9-stat .why { display: block; color: #6f6f6f; font-size: .78rem; margin-top: 3px;
                          line-height: 1.4; }
          .w9-stat.green .v { color: #2e7d32; }
          .w9-stat.red .v { color: #c62828; }
          .w9-stat.green { border-color: #cfe4d0; background: #f7fbf7; }
          .w9-stat.red { border-color: #f0c9c9; background: #fdf6f6; }

          .w9-bars { display: flex; flex-direction: column; gap: 10px; margin: 16px 0; }
          .w9-bar { display: grid; grid-template-columns: 180px 1fr 120px;
                    align-items: center; gap: 12px; }
          @media (max-width: 640px) { .w9-bar { grid-template-columns: 100px 1fr 84px; } }
          .w9-bar .t { color: #4a4a4a; font-size: .87rem; line-height: 1.3; }
          .w9-bar .track { display: block; background: #f4f4f4; border: 1px solid #ececec;
                           border-radius: 6px; height: 26px; overflow: hidden;
                           position: relative; }
          .w9-bar .fill { display: block; height: 100%; background: #c9c9c9; }
          .w9-bar.good .fill { background: #7cb47f; }
          .w9-bar.bad .fill { background: #d98080; }
          .w9-bar.gold .fill { background: #f1b82d; }
          .w9-bar .n { text-align: right; font-weight: 800; font-size: .9rem; color: #111; }

          .w9-flow { display: flex; flex-wrap: wrap; align-items: stretch; gap: 0;
                     margin: 18px 0; }
          .w9-flow .step { flex: 1 1 130px; border: 1px solid #e6e6e6; background: #fff;
                           border-radius: 10px; padding: 11px 13px; margin: 4px; }
          .w9-flow .step .n { color: #6a5314; font-size: .68rem; font-weight: 800;
                              letter-spacing: .06em; text-transform: uppercase; }
          .w9-flow .step h5 { margin: 3px 0 5px; font-size: .9rem; color: #111; }
          .w9-flow .step p { margin: 0; color: #5a5a5a; font-size: .8rem; line-height: 1.45; }
          .w9-flow .step.drop { border-color: #f0c9c9; background: #fdf6f6; }
          .w9-flow .step.keep { border-color: #cfe4d0; background: #f7fbf7; }

          table.w9-table { border-collapse: collapse; margin: 14px 0; font-size: .92rem;
                           width: 100%; }
          table.w9-table th, table.w9-table td { border: 1px solid #e6e6e6;
                                                 padding: 9px 13px; text-align: left;
                                                 vertical-align: top; }
          table.w9-table th { background: #fffdf5; color: #6a5314; font-size: .76rem;
                              text-transform: uppercase; letter-spacing: .04em; }
          table.w9-table td.num { text-align: right; font-variant-numeric: tabular-nums; }
          table.w9-table tr.on td { background: #fffdf5; font-weight: 700; }
          table.w9-table tr.off td { color: #9a9a9a; }
          table.w9-table code { background: #f4f4f4; padding: 1px 5px; border-radius: 4px;
                                font-size: .85rem; }
          table.w9-table .tick { color: #2e7d32; font-weight: 800; }
          table.w9-table .cross { color: #c62828; font-weight: 800; }

          .w9-mat { display: inline-grid; grid-template-columns: repeat(3, 64px);
                    gap: 5px; margin: 6px 0; }
          .w9-mat span { display: flex; align-items: center; justify-content: center;
                         height: 44px; border: 1px solid #e6e6e6; border-radius: 7px;
                         background: #fff; font-size: .92rem; font-weight: 700;
                         color: #111; font-variant-numeric: tabular-nums; }
          .w9-mat span.zero { background: #fdf6f6; border-color: #f0c9c9; color: #c62828; }
          .w9-mat span.kept { background: #f7fbf7; border-color: #cfe4d0; }
          .w9-matwrap { display: flex; flex-wrap: wrap; align-items: flex-start; gap: 26px; }
          .w9-matlbl { color: #6a5314; font-size: .72rem; font-weight: 800;
                       letter-spacing: .05em; text-transform: uppercase; margin: 0 0 4px; }

          .w9-codes { display: flex; flex-wrap: wrap; gap: 4px; margin: 14px 0 6px; }
          .w9-codes span { border: 1px solid #e6e6e6; border-radius: 6px; background: #fff;
                           padding: 5px 9px; font-size: .78rem; font-weight: 700;
                           color: #8a8a8a; font-variant-numeric: tabular-nums; }
          .w9-codes span.hit { background: #fff3cc; border-color: #f2dfaa; color: #62490a; }

          .w9-report { border: 1px solid #e6e6e6; border-top: 5px solid #f1b82d;
                       border-radius: 12px; background: #fff; padding: 4px 20px 16px;
                       box-shadow: 0 8px 20px rgba(17, 17, 17, .06); margin: 6px 0 4px; }
          .w9-report .row { display: grid; grid-template-columns: 200px 1fr; gap: 16px;
                            padding: 12px 0; border-bottom: 1px solid #f2f2f2;
                            align-items: baseline; }
          .w9-report .row:last-child { border-bottom: 0; }
          @media (max-width: 720px) { .w9-report .row { grid-template-columns: 1fr; gap: 3px; } }
          .w9-report .k { color: #6a5314; font-size: .74rem; font-weight: 800;
                          letter-spacing: .06em; text-transform: uppercase; }
          .w9-report .v { color: #1c1c1c; font-size: .99rem; line-height: 1.55; }
          .w9-report .tick { color: #2e7d32; font-weight: 800; }
          .w9-report .cross { color: #c62828; font-weight: 800; }
          .w9-report .quote { border-left: 3px solid #f1b82d; padding-left: 12px;
                              color: #333; font-style: italic; }
          .w9-score { display: inline-block; background: #fff3cc; border: 1px solid #f2dfaa;
                      border-radius: 8px; padding: 3px 11px; font-weight: 800; color: #62490a; }

          /* Reading width. Marimo gives a cell the full 1110px column, which runs the
             prose to about 170 characters a line and stretches the tables into mostly
             empty space. Running text gets a sane measure; the designed blocks below
             opt back out because they lay themselves out.
             Markdown paragraphs are span.paragraph inside span.markdown, not <p>, so
             both have to be named here. Radio and slider labels live in each widget's
             shadow root and cannot be reached from this stylesheet at all. */
          #App .marimo-cell .output.block .paragraph,
          #App .marimo-cell .output.block .markdown ul,
          #App .marimo-cell .output.block .markdown ol,
          #App .marimo-cell .output.block p,
          #App .marimo-cell .output.block li { max-width: 760px; }
          .w9-hero p, .w9-split p, .w9-split li, .w9-aside li, .w9-question p,
          .w9-report .v, .w9-stat .why, .w9-bar .t, .w9-flow .step p,
          table.w9-table td, table.w9-table th { max-width: none !important; }
          #App table.w9-table, #App .w9-question, #App .w9-report, #App .w9-split,
          #App .w9-bars, #App .w9-grid, #App .w9-flow, #App .w9-matwrap { max-width: 880px; }
        </style>
        """
    )
    LAB_CSS
    return (LAB_CSS,)


@app.cell(hide_code=True)
def _(mo):
    mo.Html(
        """
        <div class="w9-hero">
          <p class="w9-eyebrow">CSC/EE 8001 &middot; Week 9</p>
          <h1>Too Big for the Doorbell</h1>
          <p class="sub">Picture a doorbell. Somebody walks up to a front door, and the
          little camera has to work out whether that is a person or next door's cat.<br><br>
          The thinking does not happen in a data centre. It happens inside the doorbell: a
          small chip in a plastic box, screwed to a wall outside, running off the house
          wiring. That chip has room for a model of <code>40 MB</code>, and it gets
          <code>45 ms</code> to make up its mind before the visitor has walked out of
          shot.<br><br>
          Your model is good. It spots a person at night in the rain 92 times out of 100.
          It is also <code>120 MB</code>, and it takes <code>85 ms</code>.</p>
          <div class="w9-chips">
            <span class="w9-chip">Write the numbers smaller</span>
            <span class="w9-chip">Delete the idle ones</span>
            <span class="w9-chip">Split the layer in two</span>
            <span class="w9-chip">Train a smaller copy</span>
            <span class="w9-chip-plain w9-chip">Checks are marked</span>
          </div>
        </div>
        """
    )
    return


@app.cell(hide_code=True)
def _(mo):
    mo.Html(
        """
        <h2>Before we start</h2>
        <div class="w9-split">
          <div class="body">
            <p>So the model has to get smaller. Nobody is going to post a bigger doorbell
            to every customer who already bought one.</p>
            <p>And notice that the model is not broken. It is a good model on a small
            machine. In Week 7 and Week 8 the problem was the data, and you fixed it. This
            one is not about the data at all, and it is usually the last thing anybody
            thinks to check.</p>
            <p>There are four ways to make a model cheaper to run:</p>
            <ul>
              <li>write each of its numbers using fewer bits</li>
              <li>delete the numbers that were not doing much</li>
              <li>swap one big grid of numbers for two small ones</li>
              <li>train a smaller model to copy this one</li>
            </ul>
            <p>You will try all four today on numbers small enough to work out in your
            head. That is the point of keeping them small: at this size you can see exactly
            what each method costs you, and each one costs more than it first appears
            to.</p>
            <p>The lab runs in the order you would really work in, least effort first. So
            the first thing you try does work. It takes the file from 120 MB to 30 MB and
            it needs no retraining. And the doorbell stays exactly as slow as it was
            before. Everything after Part 1 is about that second number.</p>
          </div>
          <aside class="w9-aside">
            <h4>By the end you can</h4>
            <ol>
              <li>Work out how big a model is from its weights and its format.</li>
              <li>Say why a smaller model is not automatically a faster one.</li>
              <li>Shrink a weight by hand, and say whether the error came from rounding
              or from capping.</li>
              <li>Delete weights from a grid and work out what that really saved.</li>
              <li>Split one layer into two, and find the setting that saves nothing at
              all.</li>
              <li>Say what a big model's unsure answers teach a small one.</li>
              <li>Pick a method for a real device, and say what you would measure.</li>
            </ol>
            <div class="meta">
              <div><dt>Time</dt><dd>about 45 min</dd></div>
              <div><dt>Before this</dt><dd>Weeks 7 and 8</dd></div>
              <div><dt>Marked?</dt><dd>checks and quiz, one answer each</dd></div>
            </div>
          </aside>
        </div>
        """
    )
    return


@app.cell(hide_code=True)
def _(mo):
    mo.Html(
        """
        <div class="w9-question">
          <span class="lbl">The question this lab answers</span>
          <p>"My model is good and the device it has to live on is small. What do I change,
          and how will I know whether it actually got faster?"</p>
        </div>
        """
    )
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""## Part 1: The 40 MB, which is the easy one""")
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
    ### What is in the model file

    The camera gives the model a grid of pixel brightness numbers. The model multiplies
    these numbers by weights and adds the results together. A weight controls how much an
    input contributes to that sum. Training adjusts the weights until the model gives
    useful answers.

    The results pass through more layers, with more multiplications and sums, until one
    number comes out. For the doorbell, a high number means the model thinks there is a
    person in the frame.

    The weights are the learned model. The file stores them, along with information about
    how the layers connect.

    Say the model has about 30 million weights. In a fully connected layer, every input
    connects to every output, and each connection needs a weight. A layer with 1,000 inputs
    and 1,000 outputs needs 1,000 x 1,000 = 1,000,000 weights. Several large layers can add
    up to tens of millions.

    ### How much space a weight takes

    A computer stores numbers using bits. A bit is a single 0 or 1. Eight bits make one
    byte.

    With 32 bits, there are $2^{32}$ possible bit patterns, about 4.29 billion. A number format
    sets the rules for reading those patterns as values. FP32 uses 32 bits to represent
    positive and negative numbers across a wide range, including small fractions.

    Suppose each weight is stored in FP32. Each one takes 4 bytes:

    $$30{,}000{,}000 \text{ weights} \times 4 \text{ bytes} = 120{,}000{,}000
    \text{ bytes} = 120 \text{ MB}$$

    Here, MB means one million bytes. This calculation counts the weights. The file also
    needs a little space for details such as how the layers connect.

    ### Storing each weight in fewer bits

    The layers and the number of weights can stay exactly as they are while each weight
    uses fewer bits:

    - FP32 uses 32 bits, or 4 bytes per weight.
    - FP16 uses 16 bits, or 2 bytes per weight.
    - INT8 uses 8 bits, or 1 byte per weight.
    - INT4 uses 4 bits, or half a byte per weight, with two weights packed into each byte.

    FP16 stores floating-point values. INT8 and INT4 store integers, which get converted
    back into weight values using a number called a scale.

    Eight bits give 256 distinct bit patterns. Four bits give just 16. With fewer patterns
    available, not every value FP32 can represent survives.

    Take a weight of 0.7183. To store it in INT8 with a scale of 0.01, divide by 0.01 and
    round to the nearest whole number:

    $$0.7183 \div 0.01 = 71.83 \rightarrow 72$$

    Reading it back gives $72 \times 0.01 = 0.72$. The original 0.7183 is gone. Every
    multiplication now uses the changed weight, which can change the model's answer.

    Before working out the sizes, make a guess.
    """
    )
    return


@app.cell(hide_code=True)
def _(locked, mo, pick, saved):
    _saved = saved.get("hunch") or {}
    _choices = {
        "The 40 MB of room": "size",
        "The 45 ms per frame": "speed",
        "Staying above 90% accuracy": "accuracy",
        "They are all about equally hard": "equal",
    }
    hunch_form = (
        mo.md("{choice}")
        .batch(
            choice=mo.ui.radio(
                options=_choices,
                value=pick(_choices, _saved.get("choice")),
                disabled=locked,
                label="**The doorbell wants all three at once: under 40 MB, under 45 ms a "
                      "frame, and 90% accuracy or better. Which one is going to give you "
                      "the most trouble?** Not marked.",
            ),
        )
        .form(
            submit_button_disabled=locked,
            submit_button_label="That's my guess",
            bordered=True,
            validate=lambda v: None if v and v.get("choice") else "Pick one.",
        )
    )
    hunch_form
    return (hunch_form,)


@app.cell(hide_code=True)
def _(hunch_form, mo, saved):
    _answer = hunch_form.value or saved.get("hunch")
    mo.stop(
        not _answer,
        mo.callout(mo.md("Pick one and press **That's my guess**. The next five minutes "
                         "will tell you whether you were right."), kind="warn"),
    )
    hunch_choice = _answer["choice"]
    return (hunch_choice,)


@app.cell(hide_code=True)
def _(hunch_choice, mo):
    _notes = {
        "size": (
            "Most people say this, and it turns out to be the one you solve before "
            "lunch. A single change to how the weights are written takes the model from "
            "120 MB to 30 MB without retraining anything, and you will have done it by the "
            "end of this section.\n\nSave your suspicion for the 45 ms."
        ),
        "speed": (
            "You are right, although probably not yet for the right reason.\n\nSpeed is "
            "the hard one because it is the only one of the three you cannot work out in "
            "advance. Bytes you can count. Accuracy you can measure on data you held back. "
            "How long a model takes depends on the chip it is running on, and chips do not "
            "answer questions in advance. You have to go and ask."
        ),
        "accuracy": (
            "It is the thing you have to watch, and it is rarely where the project "
            "stalls.\n\nYou are allowed to fall from 92 to 90, so you have two points to "
            "spend, and two points is a reasonable budget for any of these methods if you "
            "fine-tune afterwards. What usually goes wrong is spending all of it and still "
            "missing the 45 ms."
        ),
        "equal": (
            "Fair enough with no numbers in front of you. You will have them ranked "
            "shortly.\n\nThe short version, so you can check it as you go: the size falls "
            "out of arithmetic you can do on paper, the accuracy is a budget you spend "
            "carefully, and the speed is the one that will take you the rest of the "
            "afternoon."
        ),
    }
    mo.vstack([
        mo.md("### On your guess"),
        mo.callout(mo.md(_notes[hunch_choice]), kind="info"),
    ])
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
    Drag the slider to set how many weights the model has. The bars give you the file size
    in each of the four formats, and green means it would fit in the doorbell's 40 MB.

    Leave it at 30 million to begin with, since that is your model, then push it out to
    1,000 million to see what a server-sized model looks like.
    """
    )
    return


@app.cell(hide_code=True)
def _(locked, mo, saved):
    n_weights = mo.ui.slider(
        10, 1000, value=saved.get("n_weights", 30), step=10, disabled=locked,
        label="How many weights the model has, in millions", show_value=True,
    )
    n_weights
    return (n_weights,)


@app.cell(hide_code=True)
def _(LAB_CSS, mo, n_weights):
    _ = LAB_CSS
    DOORBELL_MB = 40.0
    FORMATS = [("FP32", 4.0), ("FP16", 2.0), ("INT8", 1.0), ("INT4", 0.5)]
    # A million weights at one byte each is one megabyte, so millions times
    # bytes-per-weight gives megabytes directly.
    sizes = {_name: n_weights.value * _bpw for _name, _bpw in FORMATS}
    best_fmt = next((_n for _n, _b in FORMATS if sizes[_n] <= DOORBELL_MB), None)

    def _show(mb):
        return f"{mb / 1000:,.2f} GB" if mb >= 1000 else f"{mb:,.0f} MB"

    _top = sizes["FP32"]
    _rows = ""
    for _name, _bpw in FORMATS:
        _mb = sizes[_name]
        _ok = _mb <= DOORBELL_MB
        _verdict = ('<span style="color:#2e7d32">fits</span>' if _ok
                    else '<span style="color:#c62828">too big</span>')
        _rows += (
            f'<div class="w9-bar {"good" if _ok else "bad"}">'
            f'<span class="t"><strong>{_name}</strong><br>'
            f'<span style="font-size:.76rem;color:#8a8a8a">{_bpw:g} bytes a weight</span>'
            f'</span>'
            f'<span class="track">'
            f'<span class="fill" style="width:{100 * _mb / _top:.2f}%"></span>'
            f'</span>'
            f'<span class="n">{_show(_mb)} {_verdict}</span></div>'
        )

    _fit_name = best_fmt or "none of them"
    _fit_why = (f"{_show(sizes[best_fmt])} against the 40 MB the doorbell has" if best_fmt
                else "even half a byte a weight is too much at this size")
    _room = _show(DOORBELL_MB - sizes[best_fmt]) if best_fmt else "0 MB"
    _fit_cls = "green" if best_fmt else "red"

    mo.Html(
        f"""
        <div class="w9-bars">{_rows}</div>
        <div class="w9-grid">
          <div class="w9-stat">
            <span class="k">As trained, in FP32</span>
            <span class="v">{_show(sizes["FP32"])}</span>
            <span class="why">{n_weights.value:,} million weights, 4 bytes each</span>
          </div>
          <div class="w9-stat {_fit_cls}">
            <span class="k">Biggest format that fits</span>
            <span class="v">{_fit_name}</span>
            <span class="why">{_fit_why}</span>
          </div>
          <div class="w9-stat">
            <span class="k">Room left over</span>
            <span class="v">{_room}</span>
            <span class="why">headroom for the next version of the model</span>
          </div>
        </div>
        <p style="color:#8a8a8a;font-size:.8rem;line-height:1.5;margin:6px 0 0">
        These count the weights only. A running model also holds the numbers passing
        through it and a little bookkeeping, so read the bars as a floor rather than a
        total.</p>
        """
    )
    return DOORBELL_MB, best_fmt, sizes


@app.cell(hide_code=True)
def _(mo, n_weights, sizes):
    if n_weights.value == 30:
        _msg = (
            "In FP32 your model is **120 MB**, three times what the doorbell can "
            "hold.\n\nHalving the bytes gets you to 60 MB, which still does not fit. Most "
            "people reach for FP16 first and it is not enough here, so you have to go "
            "further.\n\nINT8 lands at **30 MB** with 10 MB to spare. One byte a weight "
            "instead of four, no retraining, nothing deleted, and the file requirement is "
            "met.\n\nSo the 40 MB is settled. Two requirements left, and neither of them "
            "cares what the file size is."
        )
    elif n_weights.value >= 900:
        _msg = (
            f"At {n_weights.value:,} million weights the numbers get blunt: "
            f"**{sizes['FP32'] / 1000:.1f} GB** in FP32, and still "
            f"**{sizes['INT4'] / 1000:.2f} GB** once you squeeze every weight into half a "
            "byte. A doorbell is out of the question for a model this size.\n\nThe "
            "proportions never move though. FP16 always halves it, INT8 always quarters it, "
            "INT4 always takes an eighth, whatever you set the slider to. Of everything in "
            "this lab, the format is the one lever that pays exactly what it promises."
        )
    elif n_weights.value <= 40:
        _msg = (
            f"{n_weights.value:,} million weights comes to **{sizes['FP32']:,.0f} MB** in "
            f"FP32 and **{sizes['INT8']:,.0f} MB** in INT8. Small models have an easy "
            "time of this.\n\nSlide up to 30 million for the real doorbell model, then out "
            "to 1,000 to see the other end of the scale."
        )
    else:
        _msg = (
            f"{n_weights.value:,} million weights is **{sizes['FP32']:,.0f} MB** in FP32 "
            f"and **{sizes['INT8']:,.0f} MB** in INT8, a factor of four apart because four "
            "bytes became one.\n\nSlide back to 30 million for the doorbell."
        )
    mo.callout(mo.md(_msg), kind="info")
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
    ### The afternoon it all goes wrong

    You convert the weights to INT8, the file comes out at 30 MB, and you flash it onto a
    test doorbell feeling pleased. The model is a quarter of the size it was this morning.

    It takes 85 ms a frame. The same 85 ms it took before.

    Nothing has broken and the conversion worked perfectly. You have just run into the gap
    between two measurements that sound like the same measurement, and three teams
    discovered the same thing last year with a 400 MB model they all got down to 100 MB.
    Somebody timed the results.
    """
    )
    return


@app.cell(hide_code=True)
def _(LAB_CSS, mo):
    _ = LAB_CSS
    mo.Html(
        """
        <table class="w9-table">
          <thead><tr>
            <th>What was measured</th><th class="num">Before</th>
            <th class="num">Team A</th><th class="num">Team B</th><th class="num">Team C</th>
          </tr></thead>
          <tbody>
            <tr><td>Model size</td><td class="num">400 MB</td>
                <td class="num">100 MB</td><td class="num">100 MB</td>
                <td class="num">100 MB</td></tr>
            <tr><td>Storage saving</td><td class="num">baseline</td>
                <td class="num">4 times</td><td class="num">4 times</td>
                <td class="num">4 times</td></tr>
            <tr class="on"><td>Time for one frame</td><td class="num">40 ms</td>
                <td class="num">40 ms</td><td class="num">20 ms</td>
                <td class="num">10 ms</td></tr>
            <tr class="on"><td>Actual speedup</td><td class="num">baseline</td>
                <td class="num"><span class="cross">1 time</span></td>
                <td class="num">2 times</td>
                <td class="num"><span class="tick">4 times</span></td></tr>
            <tr><td>Accuracy</td><td class="num">95%</td>
                <td class="num">95%</td><td class="num">95%</td>
                <td class="num">93%</td></tr>
          </tbody>
        </table>
        """
    )
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
    Identical storage savings, and the clock gave three different answers. Team A got
    nothing at all. You are Team A.

    There are four quantities hiding behind the word "smaller", and a meeting will happily
    treat them as one: how many weights there are, how many bytes they occupy, how much
    arithmetic the chip performs, and how long a frame takes. Compression acts on the first
    three. Only the last one is the thing a customer standing on a porch experiences.
    """
    )
    return


@app.cell(hide_code=True)
def _(ask):
    e1, e1_render, e1_sum = ask(
        "**Check 1.** All three teams took the model from 400 MB to 100 MB. Team A came "
        "out no faster and Team C came out four times faster. What best explains that?",
        {
            "Team A made a mistake, because a 4 times smaller model has to be faster": "wrong",
            "Bytes stored and time taken are separate measurements, and only some of a "
            "storage saving ever reaches the clock": "separate",
            "Team C is faster because it gave up 2 points of accuracy": "accuracy",
        },
        "separate",
        "Team A did nothing wrong. The weights really are a quarter of the size, the saving "
        "is real, and it simply never arrived anywhere a stopwatch could see "
        "it.\n\nFor a smaller model to run faster, something on the chip has to genuinely "
        "do less work. A chip with no fast INT8 instructions will take your small weights, "
        "widen every one of them back out to a format it can multiply, and then do exactly "
        "the arithmetic it did before, plus the widening. Meanwhile part of those 40 ms was "
        "never spent on weights at all: reading the frame off the camera, shuffling data on "
        "and off the accelerator, starting each operation. Shrinking weights does nothing "
        "for any of it.\n\nThe accuracy answer is the interesting wrong one. Team C did drop "
        "2 points, but losing accuracy is not a mechanism for going faster. A model can be "
        "wrong about everything and take precisely as long as a model that is right about "
        "everything, because the chip performs the same multiplications either way. The two "
        "quantities are unrelated, and anyone who links them in a meeting should be asked "
        "to explain how.\n\nWhich leaves you where Team A was: a small file, a slow "
        "doorbell, and no idea yet which part of those 85 ms is worth attacking.",
        key="e1",
    )
    e1
    return e1, e1_render, e1_sum


@app.cell(hide_code=True)
def _(e1, e1_render):
    e1_render(e1.value)
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""## Part 2: Find out where the time goes before you spend any more of it""")
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
    You cannot shorten 85 ms until you know what the doorbell is doing with it, so before
    touching the model again, somebody wraps a timer around each stage and runs a thousand
    frames through the real chip.

    Two words in the results need saying first. Inside the doorbell there is a general
    purpose processor that runs the ordinary code, and next to it a second, smaller piece
    of hardware built only for multiplying a lot of numbers at once. That second piece is
    the **accelerator**, and the layers run on it. The parts of it that do the actual
    multiplying are the **arithmetic units**.

    The accelerator cannot see the frame where the camera left it, so the frame has to be
    copied across to memory the accelerator can read. Copying takes time, and it is time
    nothing in this lab can shorten.
    """
    )
    return


@app.cell(hide_code=True)
def _(LAB_CSS, mo):
    _ = LAB_CSS
    _stages = [
        ("Reading and decoding the camera frame", 12.0, False),
        ("Moving the frame onto the accelerator", 8.0, False),
        ("Running the layers", 58.0, True),
        ("Packing up the answer and sending it", 7.0, False),
    ]
    _rows = ""
    for _name, _ms, _target in _stages:
        _cls = "gold" if _target else ""
        _rows += (
            f'<div class="w9-bar {_cls}">'
            f'<span class="t">{_name}</span>'
            f'<span class="track"><span class="fill" style="width:{100 * _ms / 85:.1f}%">'
            f'</span></span>'
            f'<span class="n">{_ms:.0f} ms</span></div>'
        )
    mo.Html(
        f"""
        <div class="w9-bars">{_rows}</div>
        <div class="w9-grid">
          <div class="w9-stat">
            <span class="k">Total today</span>
            <span class="v">85 ms</span>
            <span class="why">measured on the doorbell, not on your laptop</span>
          </div>
          <div class="w9-stat">
            <span class="k">What it has to be</span>
            <span class="v">45 ms</span>
            <span class="why">so 40 ms has to come from somewhere</span>
          </div>
          <div class="w9-stat">
            <span class="k">Not yours to take</span>
            <span class="v">27 ms</span>
            <span class="why">camera, copying and output, whatever you do to the
            weights</span>
          </div>
          <div class="w9-stat red">
            <span class="k">So the layers must reach</span>
            <span class="v">18 ms</span>
            <span class="why">down from 58, which is 3.2 times faster</span>
          </div>
        </div>
        """
    )
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
    Fifty-eight of the eighty-five milliseconds are the layers. The other 27 go on the
    camera, the copying and the output, and nothing in this lab can touch them.

    So you are not looking for a model 1.9 times faster. You are looking for layers
    **3.2 times** faster. Take the 27 off the 45 you are allowed and the layers have 18 ms
    to work in, and 58 down to 18 is 3.2.

    It could easily have gone the other way. Had the layers come back at 20 ms and the
    camera at 65, no amount of compression would have reached 45 ms, and the thing to fix
    would have been the camera path.
    """
    )
    return


@app.cell(hide_code=True)
def _(ask):
    e2, e2_render, e2_sum = ask(
        "**Check 2.** Imagine the most extreme compression that could possibly exist, one "
        "that makes the layers take no time whatsoever. What does a frame take then?",
        {
            "0 ms, since the layers were the model and the model is now free": "zero",
            "27 ms, because the camera, the copying and the output are untouched": "floor",
            "45 ms, since that is the requirement the device was built around": "target",
        },
        "floor",
        "Twenty-seven milliseconds is the floor on this hardware, and you reach it only in "
        "a fantasy where the layers are instant. Every real result lands above it.\n\nThat "
        "floor is the most useful number on the page, because it tells you in advance which "
        "requirements are reachable and which are not. You happen to be lucky: 45 ms sits "
        "comfortably above 27, so there is room to work in. Had the requirement been 25 ms "
        "a frame, you could have deleted the entire model and still missed it, and the "
        "right response would have been to say so on day one rather than after three weeks "
        "of compression work.\n\nThe habit worth taking from this is to find the floor "
        "before choosing a method. It costs an afternoon with a profiler and it is the "
        "difference between optimising the slow stage and optimising the stage you happened "
        "to understand best.",
        key="e2",
    )
    e2
    return e2, e2_render, e2_sum


@app.cell(hide_code=True)
def _(e2, e2_render):
    e2_render(e2.value)
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
    ### Is the chip thinking, or is it queuing?

    You know which stage to attack. The last thing to settle before choosing a tool is
    what is actually holding that stage up, and there are only two candidates.

    Either the arithmetic units are busy the whole time, in which case the chip is
    genuinely thinking and the way to speed it up is to give it fewer sums or cheaper ones.
    Or the arithmetic units keep falling idle while they wait for the next weights to
    arrive from memory, in which case the chip is thinking in short bursts between
    deliveries and arithmetic savings buy you nothing at all. The first is called
    compute-bound and the second memory-bound.

    Which one you get depends on how much arithmetic the model does per byte it reads in. A
    small model handling one frame at a time tends to be memory-bound, because each weight
    is fetched, used once or twice, and thrown away again.

    On the doorbell, the arithmetic units sit idle more often than not. **The layers are
    memory-bound.** They are short of bytes, not of sums, and that rules out two of the
    four methods you are about to learn.
    """
    )
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""## Part 3: Everything you do from here damages the model""")
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
    All four methods work by changing the weights, so watch what one changed weight does
    to an answer. Take a single neuron with two inputs and no activation function: multiply
    each input by its weight, add them together, add a bias.

    Feed it 2 and 1, with weights of 3 and -1 and a bias of 1.

    $$y = (3)(2) + (-1)(1) + 1 = 6$$

    Now prune the second weight, which in its simplest form means setting it to zero.

    $$y = (3)(2) + (0)(1) + 1 = 7$$

    Six became seven. Same shape, same two inputs, same diagram on the whiteboard, and a
    different answer out of the end. Every method in this lab changes the model's answers
    like that, and the job is keeping the change small enough not to matter.
    """
    )
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
    ### Putting a number on "too small to matter"

    To judge a change you need a score, and the usual one takes how far off the prediction
    was and squares it.

    $$L = (\hat{y} - y)^2$$

    Squaring does two useful things. A miss high no longer cancels a miss low, and big
    misses hurt much more than small ones: being out by 2 scores four times worse than
    being out by 1.

    That score is called the loss. It fixes nothing on its own, it only reports. The
    optimizer is what reads it and moves the weights.
    """
    )
    return


@app.cell(hide_code=True)
def _(LAB_CSS, mo):
    _ = LAB_CSS
    mo.Html(
        """
        <table class="w9-table">
          <thead><tr>
            <th>State of the model</th><th class="num">Right answer</th>
            <th class="num">What it said</th><th class="num">Loss</th>
          </tr></thead>
          <tbody>
            <tr><td>Before you touched it</td><td class="num">6</td>
                <td class="num">6</td><td class="num"><span class="tick">0</span></td></tr>
            <tr><td>Straight after pruning</td><td class="num">6</td>
                <td class="num">7</td><td class="num"><span class="cross">1</span></td></tr>
            <tr><td>After a little repair</td><td class="num">6</td>
                <td class="num">6.2</td><td class="num">0.04</td></tr>
          </tbody>
        </table>
        """
    )
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
    ### Letting the survivors cover for the one that left

    Read that third row again, because nothing was put back. The weight is still gone and
    the loss fell from 1 to 0.04 because the weights that remained were nudged until they
    covered for it.

    That is fine-tuning, and it is what makes the other three methods survivable. Two
    things get said about it that are wrong. It is not a special repair algorithm: it is
    ordinary training, the same loss and the same optimizer and the same loop, started from
    the weights you already have. And it is not something you do once the loss is low. You
    do it when the loss has just jumped, which is the situation you are in now.

    Try one you can finish in your head. Two inputs, 2 and 3. Two weights, 0.5 and 0.2. The
    right answer is 1.6, and trained it is exactly right, since $0.5(2) + 0.2(3)$ comes to
    1.6 and the loss is zero.

    Prune the second weight and the prediction falls to 1.0, which puts the loss at
    $(1.0 - 1.6)^2 = 0.36$.

    The second input is gone and it is not coming back. One weight is left to you. Find the
    value that undoes the damage.
    """
    )
    return


@app.cell(hide_code=True)
def _(locked, mo, saved):
    w1_tune = mo.ui.slider(
        0, 150, value=saved.get("w1_tune", 50), step=1, disabled=locked,
        label="The surviving weight, in hundredths (50 means 0.50)", show_value=True,
    )
    w1_tune
    return (w1_tune,)


@app.cell(hide_code=True)
def _(LAB_CSS, mo, w1_tune):
    _ = LAB_CSS
    X1, X2, TARGET = 2.0, 3.0, 1.6
    w1_val = w1_tune.value / 100.0
    # The second weight has been pruned away, so it contributes nothing at all.
    pred = w1_val * X1 + 0.0 * X2
    tuned_loss = (pred - TARGET) ** 2
    _gap = abs(pred - TARGET)

    _cls = "green" if tuned_loss < 0.0005 else ("red" if tuned_loss > 0.2 else "")
    _verdict = ("as good as it was before" if tuned_loss < 0.0005
                else "worse than the original" if tuned_loss > 0.2
                else "closer, keep going")
    # Loss bar is drawn against the 0.36 the model landed on right after pruning.
    _bar = min(100.0, 100.0 * tuned_loss / 0.36)
    _bar_cls = "good" if tuned_loss < 0.0005 else "bad"

    mo.Html(
        f"""
        <div class="w9-grid">
          <div class="w9-stat">
            <span class="k">Weights now</span>
            <span class="v">{w1_val:.2f} &middot; 0.00</span>
            <span class="why">the second one is pruned and cannot come back</span>
          </div>
          <div class="w9-stat">
            <span class="k">What the model says</span>
            <span class="v">{pred:.2f}</span>
            <span class="why">{w1_val:.2f} times 2, plus 0 times 3</span>
          </div>
          <div class="w9-stat {_cls}">
            <span class="k">Loss</span>
            <span class="v">{tuned_loss:.4f}</span>
            <span class="why">{_verdict}</span>
          </div>
          <div class="w9-stat">
            <span class="k">Still out by</span>
            <span class="v">{_gap:.2f}</span>
            <span class="why">the right answer is 1.60</span>
          </div>
        </div>
        <div class="w9-bars">
          <div class="w9-bar {_bar_cls}">
            <span class="t">Loss, against the 0.36<br>
            <span style="font-size:.76rem;color:#8a8a8a">you had right after pruning</span>
            </span>
            <span class="track"><span class="fill" style="width:{_bar:.1f}%"></span></span>
            <span class="n">{tuned_loss:.4f}</span>
          </div>
        </div>
        """
    )
    return TARGET, pred, tuned_loss, w1_val


@app.cell(hide_code=True)
def _(mo, tuned_loss, w1_tune):
    if w1_tune.value == 80:
        _msg = (
            "**0.80, and the loss is back to nothing.**\n\nThe second weight is still gone, "
            "so the model really is smaller than the one you started with, and on this "
            "example it is just as accurate.\n\nYou can see where 0.80 came from. The "
            "pruned weight was contributing 0.2 times 3, or 0.6 of the answer. The "
            "surviving weight reaches its own input through a multiplier of 2, so to "
            "produce another 0.6 it has to climb by 0.6 divided by 2, from 0.5 to "
            "0.8.\n\nA real network does the same thing without the tidy arithmetic. There "
            "are millions of survivors sharing the work and no exact answer to solve for, "
            "so you run the training loop a while and let the optimizer feel its way "
            "there.\n\nOne caveat before you get too comfortable. This repair was perfect "
            "because a single example and a single free weight leaves exactly one unknown. "
            "Give the same model thousands of examples and the survivors usually cannot "
            "satisfy all of them at once, so you get most of the quality back rather than "
            "all of it. How much is a question you answer by measuring."
        )
    elif w1_tune.value == 50:
        _msg = (
            "Pruning left you here, with a loss of **0.36** where there used to be none, "
            "because the second weight was carrying 0.6 of the answer and now nothing "
            "is.\n\nStart dragging. One value takes the loss back to exactly zero."
        )
    elif tuned_loss < 0.02:
        _msg = (
            f"Very close. The loss is down to **{tuned_loss:.4f}** from 0.36, and the value "
            "that makes it exactly zero is a round number."
        )
    elif w1_tune.value < 50:
        _msg = (
            "Wrong way. Pruning took value out of the prediction, so the weight that is "
            "left has to work **harder**, not less hard."
        )
    else:
        _msg = (
            f"The loss is **{tuned_loss:.4f}**, already better than the 0.36 you inherited. "
            "Keep climbing."
        )
    mo.callout(mo.md(_msg), kind="info")
    return


@app.cell(hide_code=True)
def _(ask):
    e3, e3_render, e3_sum = ask(
        "**Check 3.** Your manager asks what fine-tuning is. Which answer is right?",
        {
            "A special repair algorithm, different from normal training, designed for "
            "compressed models": "special",
            "Ordinary training, continued from the weights you already have, so the "
            "remaining weights can adjust to the change you made": "continue",
            "Training that only works once the loss is already low": "lowloss",
        },
        "continue",
        "There is no separate repair algorithm to go and find. It is the same loss, the "
        "same optimizer and the same loop that trained the model originally, and the only "
        "thing that differs is the starting point. Beginning from weights that are already "
        "nearly right is why a short run can be enough.\n\nThe third answer has the "
        "relationship backwards. You often fine-tune precisely because the loss has just "
        "jumped, as it did when the slider sat at 0.50 and the loss read 0.36. A low loss "
        "is what you are trying to get back, not a condition for starting.\n\nWhere this "
        "bites in practice is the schedule. Fine-tuning wants training data, a working "
        "training setup and GPU time. Tell everyone that compression is a quick conversion "
        "at the end of the project, then discover your method needs fine-tuning to be "
        "usable, and you have promised a one-day job and bought a one-week one.",
        key="e3",
    )
    e3
    return e3, e3_render, e3_sum


@app.cell(hide_code=True)
def _(e3, e3_render):
    e3_render(e3.value)
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""## Part 4: Writing the numbers smaller, properly this time""")
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
    Back to the method that already gave you the 40 MB, because there is more to it than
    the file size and the rest of it decides whether you keep your accuracy.

    Take one trained weight, 0.25. In FP32 it occupies 4 bytes. FP16 writes the same value
    in 2 bytes, still as a floating-point number with fewer digits of room, which is easy
    enough to picture.

    INT8 does something different. It stops storing a decimal at all and stores a small
    whole number instead, along with one extra value for the whole layer called the scale,
    which says what the whole numbers mean.

    With a scale of 0.01, the weight 0.25 is kept as the integer **25**, and reading it
    back is a multiplication: 25 times 0.01.

    The code carries no meaning on its own. A 25 means 0.25 only while the scale is 0.01;
    change the scale to 0.1 and the same code now says 2.5. The scale is part of the model
    and travels with it.
    """
    )
    return


@app.cell(hide_code=True)
def _(LAB_CSS, mo):
    _ = LAB_CSS
    mo.Html(
        """
        <table class="w9-table">
          <thead><tr>
            <th>Weight</th><th class="num">Divided by 0.01</th>
            <th class="num">Stored code</th><th class="num">Read back as</th>
            <th class="num">Error</th>
          </tr></thead>
          <tbody>
            <tr><td><code>0.25</code></td><td class="num">25</td>
                <td class="num">25</td><td class="num">0.25</td>
                <td class="num"><span class="tick">0</span></td></tr>
            <tr><td><code>-0.50</code></td><td class="num">-50</td>
                <td class="num">-50</td><td class="num">-0.50</td>
                <td class="num"><span class="tick">0</span></td></tr>
            <tr><td><code>0.75</code></td><td class="num">75</td>
                <td class="num">75</td><td class="num">0.75</td>
                <td class="num"><span class="tick">0</span></td></tr>
            <tr><td><code>1.00</code></td><td class="num">100</td>
                <td class="num">100</td><td class="num">1.00</td>
                <td class="num"><span class="tick">0</span></td></tr>
          </tbody>
        </table>
        <p style="color:#5a5a5a;font-size:.93rem;line-height:1.6;margin:2px 0 0">
        Four weights read back exactly, each one now a single byte rather than four,
        because every one of them happens to be a whole number of 0.01 steps.</p>
        """
    )
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
    ### Where it starts to hurt

    Those four weights were exact multiples of the scale, which is why they survived. Real
    weights are not tidy multiples of anything, and there are only so many codes to go
    round.

    A signed 4-bit number gives you 16 codes, from -8 to 7, and that is the lot. Two
    different things can go wrong with them, and they go wrong in very different ways. A
    weight can fall between two codes, so you keep the nearer one and lose a little, which
    happens constantly and costs almost nothing each time. Or a weight can sit further out
    than any code reaches, so it gets capped at the largest one available, which happens
    only at the extremes and can be catastrophic.

    There is one more dial. The zero-point decides which code stands for real zero. Weights
    usually spread fairly evenly on both sides of zero, so letting code 0 mean value 0 works
    fine, and that arrangement is called symmetric. Activations are often all positive, and
    then half your codes would describe negative numbers you never produce, so you shift the
    zero-point to put the range where the numbers actually are. That one is asymmetric.

    Below, the codes run -8 to 7 with the zero-point fixed at -1, which is the arrangement
    from the lecture. You choose the weight and the scale, both in hundredths.
    """
    )
    return


@app.cell(hide_code=True)
def _(locked, mo, saved):
    q_x = mo.ui.slider(
        -200, 300, value=saved.get("q_x", 250), step=25, disabled=locked,
        label="The weight you are trying to store, in hundredths", show_value=True,
    )
    q_s = mo.ui.slider(
        5, 60, value=saved.get("q_s", 25), step=5, disabled=locked,
        label="The scale, in hundredths (the size of one step)", show_value=True,
    )
    mo.vstack([q_x, q_s])
    return q_s, q_x


@app.cell(hide_code=True)
def _(LAB_CSS, mo, q_s, q_x):
    _ = LAB_CSS
    Q_LO, Q_HI, Q_ZERO = -8, 7, -1

    def _rnd(v):
        # Round half away from zero, which is how you would do it on paper.
        return int(v + 0.5) if v >= 0 else -int(-v + 0.5)

    def quantize(x, s):
        raw = _rnd(x / s) + Q_ZERO
        code = max(Q_LO, min(Q_HI, raw))
        return raw, code, s * (code - Q_ZERO)

    q_scale = q_s.value / 100.0
    q_weight = q_x.value / 100.0
    q_raw, q_code, q_back = quantize(q_weight, q_scale)
    q_clipped = q_raw != q_code
    q_error = abs(q_back - q_weight)
    # What the 16 codes can reach at this scale.
    q_min = q_scale * (Q_LO - Q_ZERO)
    q_max = q_scale * (Q_HI - Q_ZERO)

    # The same four weights from the table above, at whatever scale is set now.
    FOUR = [0.25, -0.50, 0.75, 1.00]
    four_rows = [(_w,) + quantize(_w, q_scale) for _w in FOUR]
    four_error = sum(abs(_r[3] - _r[0]) for _r in four_rows)

    _ladder = ""
    for _c in range(Q_LO, Q_HI + 1):
        _val = q_scale * (_c - Q_ZERO)
        _on = "hit" if _c == q_code else ""
        _ladder += f'<span class="{_on}">{_c}<br>{_val:+.2f}</span>'

    _err_cls = "red" if q_error > q_scale else ("green" if q_error < 0.005 else "")
    _err_why = ("capped, so the error has no ceiling" if q_clipped
                else "exact, the weight sits on a code" if q_error < 0.005
                else "rounded to the nearest code")
    _code_why = (f"wanted code {q_raw}, capped at {q_code}" if q_clipped
                 else f"code {q_code} of the 16 available")

    mo.Html(
        f"""
        <div class="w9-grid">
          <div class="w9-stat">
            <span class="k">Stored code</span>
            <span class="v">{q_code}</span>
            <span class="why">{_code_why}</span>
          </div>
          <div class="w9-stat">
            <span class="k">Read back as</span>
            <span class="v">{q_back:+.2f}</span>
            <span class="why">{q_code} minus {Q_ZERO}, times {q_scale:.2f}</span>
          </div>
          <div class="w9-stat {_err_cls}">
            <span class="k">Error</span>
            <span class="v">{q_error:.3f}</span>
            <span class="why">{_err_why}</span>
          </div>
          <div class="w9-stat">
            <span class="k">This scale can reach</span>
            <span class="v">{q_min:+.2f} to {q_max:+.2f}</span>
            <span class="why">in steps of {q_scale:.2f}</span>
          </div>
        </div>
        <p class="w9-matlbl">All 16 codes, and what each one means at this scale</p>
        <div class="w9-codes">{_ladder}</div>
        """
    )
    return (
        FOUR,
        four_error,
        four_rows,
        q_back,
        q_clipped,
        q_code,
        q_error,
        q_max,
        q_min,
        q_scale,
        q_weight,
    )


@app.cell(hide_code=True)
def _(LAB_CSS, four_error, four_rows, mo, q_scale):
    _ = LAB_CSS
    _rows = ""
    for _w, _raw, _code, _back in four_rows:
        _err = abs(_back - _w)
        _cell = ('<span class="tick">0</span>' if _err < 0.005
                 else f'<span class="cross">{_err:.2f}</span>')
        _rows += (f'<tr><td><code>{_w:+.2f}</code></td>'
                  f'<td class="num">{_code}</td>'
                  f'<td class="num">{_back:+.2f}</td>'
                  f'<td class="num">{_cell}</td></tr>')
    mo.Html(
        f"""
        <p class="w9-matlbl">And the four weights from the table, at a scale of
        {q_scale:.2f}</p>
        <table class="w9-table">
          <thead><tr><th>Real weight</th><th class="num">Code</th>
          <th class="num">Read back as</th><th class="num">Error</th></tr></thead>
          <tbody>{_rows}</tbody>
        </table>
        <p style="color:#5a5a5a;font-size:.93rem;line-height:1.6;margin:2px 0 0">
        Total error across the four: <strong>{four_error:.2f}</strong></p>
        """
    )
    return


@app.cell(hide_code=True)
def _(four_error, mo, q_clipped, q_error, q_s, q_scale, q_weight, q_x):
    if q_x.value == 250 and q_s.value == 25:
        _msg = (
            "You asked to store **2.50**. Dividing by the scale gives 10, the zero-point "
            "takes it to 9, and there is no code 9 to put it in. The largest is 7, so the "
            "weight is capped and comes back as **2.00**.\n\nBeing out by 0.50 on a value "
            "of 2.50 is a fifth of it gone. That is not a rounding wobble, it is a "
            "different number.\n\nNow look at the four weights in the table underneath, "
            "every one of them stored perfectly at this same scale. The setup is flawless "
            "for ordinary weights and useless for the large one.\n\nTry raising the scale "
            "until 2.50 fits, and watch what it costs you."
        )
    elif q_clipped:
        _msg = (
            f"**Capped.** A weight of {q_weight:+.2f} is outside everything this scale can "
            f"reach, which is {q_scale * -7:+.2f} to {q_scale * 8:+.2f}, so it stops at the "
            f"nearest end and you lose **{q_error:.2f}**.\n\nThis is the error that breaks "
            "models. Raise the scale until the range covers the weight."
        )
    elif q_s.value >= 35 and four_error > 0.2:
        _msg = (
            f"Here is the bargain you just struck. At a scale of {q_scale:.2f} the large "
            f"weight fits and is only out by {q_error:.2f}, while the four ordinary weights "
            f"underneath are now wrong by **{four_error:.2f}** between them, having been "
            "perfect at 0.25.\n\nThe scale has to stretch far enough to cover your largest "
            "weight, and every bit of stretching makes each step coarser, so all your "
            "ordinary weights get worse in order to accommodate one unusual one.\n\nWhich "
            "is how an outlier weight becomes a much bigger problem than its size suggests, "
            "and why nobody uses one scale for a whole model. Real systems keep a separate "
            "scale per layer, or per channel within a layer, so that one extreme value "
            "cannot drag everything else down with it."
        )
    elif q_error < 0.005:
        _msg = (
            f"Stored exactly. A weight of {q_weight:+.2f} happens to land right on one of "
            "the 16 codes at this scale, so nothing at all is lost.\n\nNudge it by one "
            "step and the error returns."
        )
    else:
        _msg = (
            f"Rounded to the nearest code, at a cost of **{q_error:.2f}**. Rounding can "
            f"never cost you more than half a step, so at this scale never more than "
            f"{q_scale / 2:.3f}.\n\nSmall and predictable. Push the weight out to 2.50 or "
            "beyond to meet the other kind of error."
        )
    mo.callout(mo.md(_msg), kind="info")
    return


@app.cell(hide_code=True)
def _(ask):
    e4, e4_render, e4_sum = ask(
        "**Check 4.** At a scale of 0.25, the weight 0.75 was stored perfectly and the "
        "weight 2.50 came back as 2.00. Why did one lose nothing and the other lose a "
        "fifth of itself?",
        {
            "2.50 is not a whole number of 0.25 steps, so it had to be rounded": "rounding",
            "2.50 sits further out than any of the 16 codes can reach, so it was capped at "
            "the largest one": "clipping",
            "4-bit numbers cannot represent values above 1": "cannot",
        },
        "clipping",
        "2.50 **is** a whole number of 0.25 steps, which is what makes the first answer "
        "tempting. Ten steps, exactly. Rounding was never the problem. The problem is that "
        "the tenth step is not on the list.\n\nSixteen codes with a zero-point of -1 reach "
        "2.00 at the very top, so anything above it stops there. 2.50 becomes 2.00, and "
        "25.00 would also become 2.00, which is the part that should worry you: **capping "
        "has no upper limit on how wrong it can be.** Rounding can never cost more than "
        "half a step. A capped weight can be out by any amount you like.\n\nThe third "
        "answer misunderstands what the bits are doing. Four-bit storage says nothing about "
        "how large a value can be, because the codes are only labels and the scale decides "
        "what they stand for. A scale of 100 would let those same 16 codes cover -700 to "
        "800. What you give up is not range but the number of distinct values you can tell "
        "apart, and that stays at 16 however you set it.\n\nSo choosing a scale is choosing "
        "which error you would rather carry. Tight scales give you fine steps and capped "
        "outliers. Loose scales cap nothing and blur everything.",
        key="e4",
    )
    e4
    return e4, e4_render, e4_sum


@app.cell(hide_code=True)
def _(e4, e4_render):
    e4_render(e4.value)
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
    ### The cheap way, and the one you fall back on

    What you have been doing by hand is post-training quantization, usually shortened to
    PTQ. You take the finished model, work out a sensible scale for each layer by looking at
    its weights, convert, and measure. No training, and often no more than a few minutes.

    The weights are the easy half. The numbers flowing through the model while it runs have
    to be quantized too, and you cannot read their range off the saved file because it
    depends entirely on what the camera is looking at. So you push a few hundred real
    frames through and watch how large those numbers get. That step is calibration, and it
    is why even the cheap method wants a handful of representative data.

    Then you pick when the ranges get decided. Work them out once during calibration and
    freeze them, which costs nothing at run time but lets an unusual frame fall outside
    what you saw and get capped. Or work them out from each batch as it arrives, which
    copes with anything and makes you pay for the measuring on every single inference.

    If PTQ meets your targets, you have finished. Stop.

    If it does not, the expensive fallback is quantization-aware training. You go back to
    training and, during each forward pass, deliberately round and cap the weights the way
    the deployed model will, while still updating them in full precision. The model spends
    its training watching the damage happen and settles on weights that tolerate it. It
    costs a full training run, so it is what you reach for once the cheap version has
    already failed.
    """
    )
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
    ### Why your 30 MB model got no faster

    Which brings you back to the morning. The file shrank and the clock did not move, and
    now you have enough to see why.

    Storing a weight in a format is not the same as computing with it. Convert to INT4 on a
    chip with no INT4 arithmetic and the runtime loads your small weights, widens every one
    of them back into a format it can multiply, and then does the arithmetic it always did.
    You get the small file and pay for the widening on top.

    So before promising anyone a speedup, there are four things to go and check. Whether
    the device has fast INT8 or INT4 or FP16 arithmetic at all. Whether it supports those
    formats for the exact shapes and operations your model uses, rather than for some of
    them. Whether the widening is folded into the multiply or done as a separate pass over
    the data. And whether the values flowing through the model are handled in low precision
    too, or only the stored weights.

    Every one of those is answered by reading the runtime's documentation and then
    measuring. None of them is answered by the size of the file.
    """
    )
    return


@app.cell(hide_code=True)
def _(ask):
    e5, e5_render, e5_sum = ask(
        "**Check 5.** You convert the model to INT4. The file drops to 15 MB, which is "
        "wonderful. On the doorbell it runs very slightly **slower** than the FP16 version "
        "did. What is the most likely explanation?",
        {
            "The conversion is faulty and should be run again": "faulty",
            "The chip has no INT4 arithmetic, so it widens every weight into a format it "
            "can multiply before using it, and the widening costs time": "unpack",
            "INT4 models are less accurate, and less accurate models run slower": "acc",
        },
        "unpack",
        "Nothing is broken, and this is the ordinary outcome of converting to a format the "
        "hardware does not natively support. The storage saving is entirely real, which is "
        "why you are looking at 15 MB. The execution saving needed the chip to have "
        "instructions that multiply INT4 numbers directly, and without them the runtime "
        "falls back to widening each weight first, leaving you with the original arithmetic "
        "plus a conversion.\n\nIt is also why you will sometimes find INT8 beating INT4 on "
        "real devices despite being twice the size. INT8 support is widespread and INT4 "
        "support is patchy, so the larger format is often the quicker one, and the only way "
        "to know is to run both.\n\nThe accuracy answer deserves rejecting firmly because "
        "the idea keeps coming back. Speed and accuracy are unrelated quantities. A model "
        "that gets every frame wrong takes exactly as long as one that gets every frame "
        "right, because the chip performs the same multiplications regardless of whether "
        "the answers are any good.",
        key="e5",
    )
    e5
    return e5, e5_render, e5_sum


@app.cell(hide_code=True)
def _(e5, e5_render):
    e5_render(e5.value)
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""## Part 5: Deleting the weights that were not earning their place""")
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
    Quantization kept every weight and wrote them all down more cheaply. The second method
    does the reverse: it leaves the format alone and gets rid of weights.

    There is something to get rid of because large models are trained with far more weights
    than the task needs. The slack earns its keep during training, and once training stops
    a good deal of it is simply sitting there.

    The crudest way to find the slack is to assume that a weight close to zero was barely
    contributing and set it to exactly zero. Magnitude pruning has been beaten by cleverer
    methods and it is still the first thing most people try, because it needs nothing but
    the weights themselves.

    Take five weights and keep the three largest:

    `[-0.8, 0.03, 0.5, -0.02, 1.1]` becomes `[-0.8, 0, 0.5, 0, 1.1]`

    Two of the five are zero now, so the sparsity is 2 out of 5, or 40%. Sparsity is only
    ever the fraction of weights that are zero.

    Below is a 3 by 3 grid of trained weights. Anything smaller than the threshold gets
    zeroed. Start at 0.10, then push it up and keep an eye on the bottom right tile.
    """
    )
    return


@app.cell(hide_code=True)
def _(locked, mo, saved):
    prune_t = mo.ui.slider(
        0, 100, value=saved.get("prune_t", 10), step=5, disabled=locked,
        label="Zero every weight smaller than this, in hundredths", show_value=True,
    )
    prune_t
    return (prune_t,)


@app.cell(hide_code=True)
def _(LAB_CSS, mo, prune_t):
    _ = LAB_CSS
    W_GRID = [[0.80, 0.02, -0.40], [-0.03, 0.90, 0.06], [0.50, -0.01, 0.20]]
    prune_thresh = prune_t.value / 100.0
    pruned = [[0.0 if abs(_v) < prune_thresh else _v for _v in _row] for _row in W_GRID]

    n_total = 9
    n_zero = sum(1 for _row in pruned for _v in _row if _v == 0.0)
    n_kept = n_total - n_zero
    prune_sparsity = n_zero / n_total

    # Dense storage holds every position whether it is zero or not. A sparse format
    # stores only the nonzeros, but each one needs its position recorded as well.
    dense_slots = n_total
    sparse_slots = 2 * n_kept
    sparse_helps = sparse_slots < dense_slots

    def _grid(rows, mark_zeros):
        _cells = ""
        for _row in rows:
            for _v in _row:
                _cls = ""
                if mark_zeros:
                    _cls = "zero" if _v == 0.0 else "kept"
                _cells += f'<span class="{_cls}">{_v:+.2f}</span>'
        return f'<div class="w9-mat">{_cells}</div>'

    _before = _grid(W_GRID, False)
    _after = _grid(pruned, True)
    _sparse_cls = "green" if sparse_helps else "red"

    mo.Html(
        f"""
        <div class="w9-matwrap">
          <div>
            <p class="w9-matlbl">The trained grid</p>
            {_before}
          </div>
          <div>
            <p class="w9-matlbl">After pruning at {prune_thresh:.2f}</p>
            {_after}
          </div>
        </div>
        <div class="w9-grid">
          <div class="w9-stat">
            <span class="k">Sparsity</span>
            <span class="v">{prune_sparsity:.1%}</span>
            <span class="why">{n_zero} of the 9 weights are zero</span>
          </div>
          <div class="w9-stat">
            <span class="k">Shape of the grid</span>
            <span class="v">3 &times; 3</span>
            <span class="why">exactly as it was, which is the trouble</span>
          </div>
          <div class="w9-stat">
            <span class="k">Stored the normal way</span>
            <span class="v">{dense_slots} slots</span>
            <span class="why">every position, zeros included</span>
          </div>
          <div class="w9-stat {_sparse_cls}">
            <span class="k">Stored as a sparse grid</span>
            <span class="v">{sparse_slots} slots</span>
            <span class="why">{n_kept} values, plus {n_kept} positions to say where each
            one belongs</span>
          </div>
        </div>
        """
    )
    return (
        W_GRID,
        dense_slots,
        n_kept,
        n_zero,
        prune_sparsity,
        prune_thresh,
        pruned,
        sparse_helps,
        sparse_slots,
    )


@app.cell(hide_code=True)
def _(dense_slots, mo, n_kept, prune_sparsity, prune_t, sparse_slots):
    if prune_t.value == 10:
        _msg = (
            "Four of the nine weights are gone, so you have **44.4% sparsity**, and that is "
            "the number that would go on the slide.\n\nNow look at what it bought. The grid "
            "is still 3 by 3, its shape untouched, so an ordinary matrix multiply will walk "
            "all nine positions and faithfully multiply four of them by zero.\n\nAnd the "
            "storage got worse. Nine slots to store it normally. Ten to store it sparsely, "
            "because each of the five survivors now has to carry its position alongside its "
            "value. **You deleted 44% of the weights and made the file bigger.**\n\nThe "
            "small example is not what makes that happen, so it is worth finding where it "
            "turns around. Push the threshold up."
        )
    elif sparse_slots < dense_slots:
        _msg = (
            f"There it goes. At {prune_sparsity:.1%} sparsity you are down to {n_kept} real "
            f"weights, so {sparse_slots} slots against the {dense_slots} a dense grid "
            "needs, and storing it sparsely finally pays.\n\nIt took more than half the "
            "weights being zero to get here, because every survivor drags its position "
            "along behind it. For this grid the turning point is 5 zeros out of 9.\n\nSo "
            "the realistic picture is that sparsity has to get fairly extreme before it "
            "saves anything, and the saving always trails the sparsity figure. A model that "
            "is 80% sparse is not 5 times smaller on disk. None of which has made the "
            "arithmetic any faster, and arithmetic was never your problem anyway."
        )
    elif prune_t.value == 0:
        _msg = (
            "Threshold at zero, so nothing is pruned and the grid is untouched. Drag up to "
            "0.10."
        )
    else:
        _msg = (
            f"{prune_sparsity:.1%} sparsity, and storing it sparsely still costs "
            f"{sparse_slots} slots against {dense_slots} the normal way. Keep going up and "
            "find the point where that flips."
        )
    mo.callout(mo.md(_msg), kind="info")
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
    ### Scattered holes, or whole rows taken out

    The trouble with what you just did is that the zeros landed anywhere they liked. With
    no pattern to them there is no shortcut for a chip to take, and this is unstructured
    pruning. It gives the best accuracy for a given number of deleted weights, since you
    were free to delete whichever ones mattered least.

    Deleting in blocks is the alternative. Remove a whole output channel, or a whole
    column, and the grid genuinely shrinks: a 3 by 3 becomes a 3 by 2. No positions to
    store, no special kernel to hunt down, just an ordinary dense layer with smaller
    numbers in its shape. Structured pruning costs you more accuracy for the same number
    of weights removed, because a channel you delete will contain useful weights along with
    the dead ones. What you get for that accuracy is a layer the hardware can simply run
    faster.

    Between the two sits a compromise that modern accelerators support directly. In every
    group of four weights, keep exactly two:

    `[0.8, 0.02, -0.6, 0.01]` becomes `[0.8, 0, -0.6, 0]`

    Half the weights are gone and the pattern is fixed and local, so the hardware knows in
    advance where to look. You get some of the freedom of unstructured pruning with some of
    the speed of structured. It only pays if your chip and your library actually implement
    the pattern, so check the documentation before you count on it.
    """
    )
    return


@app.cell(hide_code=True)
def _(ask):
    e6, e6_render, e6_sum = ask(
        "**Check 6.** A colleague prunes 90% of the weights in a layer to zero and tells "
        "the team that inference must now be around 10 times faster. What is wrong with "
        "that?",
        {
            "Nothing, since 90% fewer weights means 90% fewer multiplies": "fine",
            "The usual matrix multiply still performs every multiply, zeros included, so "
            "nothing speeds up unless the runtime is told to skip them": "dense",
            "90% sparsity always loses too much accuracy to be worth it": "accuracy",
        },
        "dense",
        "A dense matrix multiply never looks at the values. It walks the whole grid and "
        "multiplies whatever it finds, and a zero multiplies exactly as fast as anything "
        "else, so your colleague has 90% zeros and 100% of the original "
        "arithmetic.\n\nGetting a speedup needs a runtime that skips them, and skipping "
        "brings its own bill. The positions of the survivors have to be stored and read, "
        "memory access turns irregular and loses the benefit of reading in neat blocks, and "
        "the layer in question was never the whole of the 85 ms to begin with. Structured "
        "pruning sidesteps all of it by making the grid genuinely smaller, which is often "
        "why it wins despite costing more accuracy.\n\nThe accuracy answer is wrong as "
        "stated. 90% sparsity is routinely fine on an overparameterised model, particularly "
        "after fine-tuning. Accuracy is a real risk and it is not what makes the speedup "
        "claim false.\n\nThe habit underneath all of this, and the reason Part 2 came "
        "before the methods: a saving in weights or bytes is only a saving if the thing "
        "executing the model can act on it.",
        key="e6",
    )
    e6
    return e6, e6_render, e6_sum


@app.cell(hide_code=True)
def _(e6, e6_render):
    e6_render(e6.value)
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""## Part 6: One fat grid becomes two thin ones""")
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
    The third method leaves both the format and the choice of weights alone. It changes the
    shape of the layer.

    A dense layer takes a list of inputs, multiplies it by a grid of weights and hands back
    a list of outputs. With 4096 inputs and 4096 outputs that grid holds 4096 times 4096
    weights, or **16,777,216** numbers, in one layer.

    A grid that large usually repeats itself. Rows resemble other rows, and when that is
    true you can get nearly the same behaviour out of two much thinner grids used one after
    the other.

    So instead of one 4096 by 4096 grid, use a 4096 by **r** grid followed by an **r** by
    4096 grid. The input goes through the first and comes out squeezed down to r numbers,
    then through the second, which expands it back to 4096.

    That middle number is the rank, and it is the only thing you choose. The weights you
    have to store become $r \times (4096 + 4096)$, which makes the saving easy to work out:

    $$\text{saving} = \frac{4096 \times 4096}{r \times 8192} = \frac{2048}{r}$$

    Drag the rank and watch what happens at the top of the range.
    """
    )
    return


@app.cell(hide_code=True)
def _(locked, mo, saved):
    rank_r = mo.ui.slider(
        32, 2560, value=saved.get("rank_r", 128), step=32, disabled=locked,
        label="The rank r, which is how thin the middle is", show_value=True,
    )
    rank_r
    return (rank_r,)


@app.cell(hide_code=True)
def _(LAB_CSS, mo, rank_r):
    _ = LAB_CSS
    DIM = 4096
    dense_weights = DIM * DIM
    factor_weights = rank_r.value * (DIM + DIM)
    rank_saving = dense_weights / factor_weights
    rank_breakeven = dense_weights // (DIM + DIM)
    rank_helps = factor_weights < dense_weights

    _cls = "green" if rank_saving >= 2 else ("red" if rank_saving <= 1 else "")
    _why = ("nothing saved, or worse than nothing" if rank_saving <= 1
            else "worth doing" if rank_saving >= 2
            else "barely worth the trouble")
    _bar = min(100.0, 100.0 * factor_weights / dense_weights)
    _bar_cls = "good" if rank_helps else "bad"

    mo.Html(
        f"""
        <div class="w9-bars">
          <div class="w9-bar">
            <span class="t">One 4096 by 4096 grid<br>
            <span style="font-size:.76rem;color:#8a8a8a">what the layer holds now</span>
            </span>
            <span class="track"><span class="fill" style="width:100%"></span></span>
            <span class="n">{dense_weights:,}</span>
          </div>
          <div class="w9-bar {_bar_cls}">
            <span class="t">Two grids at rank {rank_r.value}<br>
            <span style="font-size:.76rem;color:#8a8a8a">4096 by {rank_r.value}, then
            {rank_r.value} by 4096</span></span>
            <span class="track"><span class="fill" style="width:{_bar:.2f}%"></span></span>
            <span class="n">{factor_weights:,}</span>
          </div>
        </div>
        <div class="w9-grid">
          <div class="w9-stat {_cls}">
            <span class="k">Weights saved</span>
            <span class="v">{rank_saving:.2f} times</span>
            <span class="why">{_why}</span>
          </div>
          <div class="w9-stat">
            <span class="k">Numbers in the middle</span>
            <span class="v">{rank_r.value:,}</span>
            <span class="why">everything the layer knows squeezes through here</span>
          </div>
          <div class="w9-stat">
            <span class="k">Point of no return</span>
            <span class="v">rank {rank_breakeven:,}</span>
            <span class="why">where the two grids hold as much as the one did</span>
          </div>
        </div>
        """
    )
    return (
        DIM,
        dense_weights,
        factor_weights,
        rank_breakeven,
        rank_helps,
        rank_saving,
    )


@app.cell(hide_code=True)
def _(factor_weights, mo, rank_r, rank_saving):
    if rank_r.value == 128:
        _msg = (
            "**Sixteen times fewer weights in that layer**, from 16.8 million down to 1.0 "
            "million, and it came from choosing one number. No other method in this lab "
            "offers a single saving that large.\n\nThe catch is in the third tile. "
            "Everything the layer knew now has to pass through 128 numbers. If the grid "
            "really was as repetitive as you hoped, 128 is plenty and you lose almost "
            "nothing. If it was not, you have installed a funnel in the middle of your "
            "network and the accuracy will tell you so.\n\nThere is no way to know which "
            "case you are in from the outside. Factorise, fine-tune, measure, and if the "
            "quality holds, take your 16 times and go home."
        )
    elif rank_saving <= 1.0:
        _msg = (
            f"**Rank {rank_r.value} saves you nothing.** The two grids between them hold "
            f"{factor_weights:,} weights, which is as many as the single grid held, or "
            "more.\n\nThis is the ceiling that catches anyone who picks a generous rank to "
            "protect their accuracy. For a square grid it sits at half the width, and above "
            "it you are storing more weights, computing an approximation of the original "
            "layer, and running two operations where there was one. Every part of that is "
            "worse than doing nothing.\n\nSo if you need a rank this high to hold the "
            "accuracy, the layer is not repetitive enough to factorise. That is a real "
            "finding rather than a failure, and it tells you to use a different method on "
            "this layer."
        )
    elif rank_saving < 2.0:
        _msg = (
            f"Rank {rank_r.value} gives {rank_saving:.2f} times fewer weights, which is "
            "thin reward for the trouble.\n\nRemember you are adding a second operation "
            "where there was one, with its own startup cost and its own intermediate "
            "numbers to hold. A saving this slim gets eaten by that overhead easily enough "
            "to come out slower than the layer you replaced. Drag the rank down."
        )
    else:
        _msg = (
            f"Rank {rank_r.value} gives **{rank_saving:.1f} times** fewer weights in that "
            "layer.\n\nLower rank is always a bigger saving and always a rougher "
            "approximation, and the arithmetic cannot tell you where to stop, because that "
            "depends on how repetitive this particular grid turned out to be. You find it "
            "by trying a few and measuring."
        )
    mo.callout(mo.md(_msg), kind="info")
    return


@app.cell(hide_code=True)
def _(ask):
    e7, e7_render, e7_sum = ask(
        "**Check 7.** Your layer is a 4096 by 4096 grid. A colleague is nervous about "
        "accuracy and proposes a cautious rank of 2048. How much storage does that save?",
        {
            "Half, because the rank is half the width": "half",
            "Nothing at all, because two grids at that rank hold exactly as many weights "
            "as the single grid did": "nothing",
            "Four times, because the rank is a quarter of the total": "four",
        },
        "nothing",
        "Work it through. The single grid is 4096 times 4096, so 16,777,216. The factors "
        "are 4096 by 2048 and 2048 by 4096, so 8,388,608 each and 16,777,216 between them. "
        "Identical.\n\nYour colleague's cautious choice is therefore the worst available "
        "outcome. The same weights to store, a layer that now computes an approximation of "
        "what it used to compute, two operations in place of one, and an extra set of "
        "intermediate values to hold in memory. Nothing gained and three things "
        "lost.\n\nThe general rule drops straight out of the arithmetic. For a grid that is "
        "m by n the factors hold $r(m + n)$ weights against the original $mn$, so you save "
        "only while r stays below $mn / (m + n)$, which for a square grid is half the width. "
        "A saving worth having needs r far below that, which is why useful ranks tend to be "
        "a few per cent of the width rather than half of it.\n\nIt also explains why "
        "factorisation disappoints on small layers. A 64 by 64 grid turns around at rank "
        "32, and there is not much room underneath 32 to work in.",
        key="e7",
    )
    e7
    return e7, e7_render, e7_sum


@app.cell(hide_code=True)
def _(e7, e7_render):
    e7_render(e7.value)
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""## Part 7: Give up on this model and train a smaller one""")
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
    The first three methods all kept your trained model and altered it. The fourth throws it
    away and builds a new, smaller model trained to behave like the old one.

    The big model becomes the teacher and the small one the student. You run your training
    images through the teacher, collect what it says about each, and train the student to
    say the same things. Then you throw the teacher away and ship the student on its own.

    That beats training the small model on the labels directly, because the teacher tells
    the student more than a label can.

    A label on a photograph of a cat says cat. One piece of information, and silence about
    everything else.

    The teacher, shown the same photograph, says it is 85% sure of cat, 10% dog and 5% fox.
    """
    )
    return


@app.cell(hide_code=True)
def _(LAB_CSS, mo):
    _ = LAB_CSS
    mo.Html(
        """
        <table class="w9-table">
          <thead><tr><th>What the student is told</th><th class="num">Cat</th>
          <th class="num">Dog</th><th class="num">Fox</th></tr></thead>
          <tbody>
            <tr><td>The label from the dataset</td><td class="num">1.00</td>
                <td class="num">0.00</td><td class="num">0.00</td></tr>
            <tr class="on"><td>What the teacher says</td><td class="num">0.85</td>
                <td class="num">0.10</td><td class="num">0.05</td></tr>
          </tbody>
        </table>
        <p style="color:#5a5a5a;font-size:.93rem;line-height:1.6;margin:2px 0 0">
        The label is correct and the teacher is merely confident, so the first row looks
        like the better teaching material. Read the second row again. It says this cat
        looks twice as much like a dog as it does like a fox, and the first row has no way
        of saying that at all.</p>
        """
    )
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
    ### Turning the quiet numbers up

    The useful information lives in those two small numbers, and they are small enough that
    the student can mostly ignore them while it concentrates on the 0.85. So you turn them
    up.

    Temperature is a single number you divide the teacher's raw scores by before converting
    them into probabilities. At a temperature of 1 you get the teacher's ordinary answer.
    Raise it and the probabilities even out, which brings the difference between the two
    wrong answers into a range the student has to pay attention to.

    $$p_i = \frac{e^{z_i / T}}{\sum_j e^{z_j / T}}$$

    Push it too far and it stops working. Find out where that is.
    """
    )
    return


@app.cell(hide_code=True)
def _(locked, mo, saved):
    temp_t = mo.ui.slider(
        10, 80, value=saved.get("temp_t", 10), step=5, disabled=locked,
        label="Temperature, in tenths (10 means T = 1.0, the teacher's normal answer)",
        show_value=True,
    )
    temp_t
    return (temp_t,)


@app.cell(hide_code=True)
def _(LAB_CSS, mo, temp_t):
    import math as _math

    _ = LAB_CSS
    # Raw teacher scores chosen so that at T = 1.0 they give the 0.85 / 0.10 / 0.05
    # from the table above.
    CLASSES = [("Cat", 3.00), ("Dog", 0.86), ("Fox", 0.17)]
    temp_val = temp_t.value / 10.0
    _exp = [_math.exp(_z / temp_val) for _n, _z in CLASSES]
    _sum = sum(_exp)
    temp_probs = [_e / _sum for _e in _exp]
    top_prob = temp_probs[0]
    # How clearly the teacher still separates the two wrong answers.
    wrong_ratio = temp_probs[1] / temp_probs[2]

    _rows = ""
    for (_name, _z), _p in zip(CLASSES, temp_probs):
        _cls = "gold" if _name == "Cat" else ""
        _rows += (
            f'<div class="w9-bar {_cls}">'
            f'<span class="t">{_name}<br>'
            f'<span style="font-size:.76rem;color:#8a8a8a">raw score {_z:.2f}</span></span>'
            f'<span class="track"><span class="fill" style="width:{100 * _p:.1f}%"></span>'
            f'</span><span class="n">{_p:.3f}</span></div>'
        )

    _ratio_cls = "red" if wrong_ratio < 1.15 else ("green" if wrong_ratio > 1.7 else "")
    _ratio_why = ("dog and fox look almost the same to the student now"
                  if wrong_ratio < 1.15 else
                  "the student can still tell the two wrong answers apart")

    mo.Html(
        f"""
        <div class="w9-bars">{_rows}</div>
        <div class="w9-grid">
          <div class="w9-stat">
            <span class="k">Temperature</span>
            <span class="v">{temp_val:.1f}</span>
            <span class="why">1.0 is the teacher's ordinary answer</span>
          </div>
          <div class="w9-stat">
            <span class="k">Confidence in cat</span>
            <span class="v">{top_prob:.3f}</span>
            <span class="why">falls as the temperature climbs</span>
          </div>
          <div class="w9-stat {_ratio_cls}">
            <span class="k">Dog against fox</span>
            <span class="v">{wrong_ratio:.2f} times</span>
            <span class="why">{_ratio_why}</span>
          </div>
        </div>
        """
    )
    return CLASSES, temp_probs, temp_val, top_prob, wrong_ratio


@app.cell(hide_code=True)
def _(mo, temp_probs, temp_t, temp_val, top_prob, wrong_ratio):
    if temp_t.value == 10:
        _msg = (
            "At a temperature of 1.0 you get the teacher's ordinary answer, **0.850, 0.100 "
            "and 0.050**, which is the row in the table above.\n\nThe cat probability is "
            "doing almost all the talking. The two numbers that carry the lesson, the ones "
            "saying a cat resembles a dog more than a fox, are 0.10 and 0.05, and during "
            "training they will be drowned out by the 0.85.\n\nTurn the temperature up and "
            "watch the three bars move towards each other."
        )
    elif wrong_ratio < 1.15:
        _msg = (
            f"**Too far.** At a temperature of {temp_val:.1f} the three answers are "
            f"{temp_probs[0]:.3f}, {temp_probs[1]:.3f} and {temp_probs[2]:.3f}.\n\nThe dog "
            f"against fox ratio has fallen to {wrong_ratio:.2f}, so the teacher now rates "
            "the two wrong answers as near enough equally likely. At a temperature of 1.0 "
            "it called dog twice as likely as fox, and that difference was the whole reason "
            "to involve a teacher instead of using the label. You have flattened away the "
            "thing you came here to expose.\n\nYou are also telling the student that a "
            f"photograph of a cat is only {temp_probs[0]:.0%} likely to be a cat, which is "
            "not true.\n\nSo the useful range has a wall on both sides. Too low and the "
            "quiet numbers get ignored, too high and they stop meaning anything, and no "
            "formula will hand you the value in between. You try a few and measure."
        )
    else:
        _msg = (
            f"At a temperature of {temp_val:.1f} the confidence in cat has come down to "
            f"**{top_prob:.3f}** and the two wrong answers have grown to "
            f"{temp_probs[1]:.3f} and {temp_probs[2]:.3f}.\n\nThe dog against fox ratio is "
            f"still {wrong_ratio:.2f}, so the shape of the teacher's opinion has survived "
            "while all three numbers have grown large enough for the student to take "
            "seriously.\n\nKeep going up to find where it stops working."
        )
    mo.callout(mo.md(_msg), kind="info")
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
    ### Two lessons at once, and the bill

    The student is never trained only to copy. Copying alone would cap it at the teacher's
    quality and hand on every one of the teacher's mistakes, so it learns from the
    teacher's answers and the real labels together, with one number deciding how much it
    cares about each.

    $$L = \alpha \, L_\text{copy the teacher} + (1 - \alpha) \, L_\text{match the label}$$

    At $\alpha = 0$ the teacher is doing nothing and you are training a small model the
    ordinary way. At $\alpha = 1$ you are copying the teacher and ignoring the ground truth
    altogether. The useful values live in between.

    It does work. DistilBERT, the result everyone quotes, came out with about **40% fewer
    weights**, ran about **60% faster**, and kept roughly **97%** of the language
    understanding of the model it learned from.

    It is also the most expensive thing in this lab, and the expense sits somewhere
    different from the others. Quantization and pruning are afternoon jobs you do to a
    finished model. Distillation is a full training run with the teacher loaded the whole
    time to answer questions, plus enough data to train on, so you pay once and heavily, up
    front. What you get back is a cheaper model on every single frame after that. A doorbell
    running all day repays it quickly. Something answering ten requests a week never will.

    It can still fail, in three ways. A student that is too small cannot hold what the
    teacher knows, however well you train it. The teacher's mistakes get copied along with
    everything else. And if you distil on pictures that look nothing like what the doorbell
    sees at night, you have taught the student to imitate the teacher on the wrong
    pictures.
    """
    )
    return


@app.cell(hide_code=True)
def _(ask):
    e8, e8_render, e8_sum = ask(
        "**Check 8.** The dataset label says cat. The teacher says 0.85 cat, 0.10 dog, "
        "0.05 fox. What does the teacher's version give the student that the label cannot?",
        {
            "A more honest label, since no classifier should ever be 100% certain": "honest",
            "The knowledge that this photo resembles a dog somewhat and a fox much less, "
            "which tells the student how the classes sit relative to each other": "relate",
            "Nothing extra, but training on probabilities converges faster": "faster",
        },
        "relate",
        "The label is not wrong. It really is a cat and 1.00 is the truth of the matter. "
        "What the label lacks is everything else, because every class other than cat is "
        "flatly zero and the student learns nothing from a zero.\n\nThe teacher's 0.10 and "
        "0.05 amount to a free lesson about the shape of the problem. They say cats and "
        "dogs are easy to confuse while cats and foxes are not, and the teacher only knows "
        "that because it was large enough to work it out from a great deal of data. The "
        "student receives it on every training example, which is why a distilled student "
        "usually beats the same small model trained on labels alone.\n\nThe first answer "
        "confuses calibration with information. Whether a classifier ought to express doubt "
        "is a separate argument. The value here is not the doubt but where the doubt "
        "points.\n\nAnd that is also the main risk. If the teacher has learned something "
        "false, say that cats resemble foxes because a few photographs in your dataset were "
        "mislabelled, the student inherits the belief faithfully. It copies the teacher's "
        "understanding and its misunderstandings with equal enthusiasm, and it has no way "
        "to tell them apart.",
        key="e8",
    )
    e8
    return e8, e8_render, e8_sum


@app.cell(hide_code=True)
def _(e8, e8_render):
    e8_render(e8.value)
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(r"""## Part 8: Monday morning""")
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
    The four methods go after four different kinds of waste, so which one is best depends
    entirely on which kind you have.
    """
    )
    return


@app.cell(hide_code=True)
def _(LAB_CSS, mo):
    _ = LAB_CSS
    mo.Html(
        """
        <table class="w9-table">
          <thead><tr><th>Method</th><th>What it changes</th><th>How it bites you</th>
          <th>What it asks of you</th></tr></thead>
          <tbody>
            <tr><td><strong>Quantization</strong></td>
                <td>How each weight is written down</td>
                <td>Capped outliers, and a chip with no fast kernels for the format you
                picked</td>
                <td>A few hundred frames to calibrate on. An afternoon.</td></tr>
            <tr><td><strong>Pruning</strong></td>
                <td>Which weights exist at all</td>
                <td>Zeros scattered where nothing can exploit them, so no real
                saving</td>
                <td>Removal in blocks, or hardware that knows the pattern. Plus
                fine-tuning.</td></tr>
            <tr><td><strong>Low rank</strong></td>
                <td>The shape of a layer</td>
                <td>A funnel too narrow for the layer, and a second operation per
                layer</td>
                <td>Big repetitive layers, and a rank far below half the width.</td></tr>
            <tr><td><strong>Distillation</strong></td>
                <td>Replaces the model with a smaller one</td>
                <td>A student too small to hold it all, and the teacher's mistakes coming
                along for the ride</td>
                <td>A teacher, the data, and a full training budget.</td></tr>
          </tbody>
        </table>
        """
    )
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
    ### What you know

    | | Today | Required |
    | --- | --- | --- |
    | Accuracy | 92% | 90% or better |
    | Model size | 120 MB | 40 MB or less |
    | Worst case per frame | 85 ms | 45 ms or less |

    And from the profiling: the model holds about 30 million weights, 58 of the 85 ms is
    the layers, the other 27 ms cannot be reached by anything in this lab, and the layers
    are memory-bound, so the chip spends its time waiting for bytes rather than doing
    sums.

    You are choosing the experiment you run on Monday, not the design you ship in March.
    """
    )
    return


@app.cell(hide_code=True)
def _(locked, mo, pick, saved):
    # Deliberately does not depend on the checks above. Marimo lays cells out in file
    # order anyway, so a dependency here buys no ordering, and it would make this form
    # a descendant of `ask`: answering any marked question anywhere on the page would
    # then rebuild this form, clear the decision, and wipe the report behind it.
    _saved = saved.get("decision") or {}
    _choices = {
        "Post-training quantization to INT8, then measure on the device": "quant",
        "Unstructured magnitude pruning to 90% sparsity": "unstructured",
        "Distil a smaller student model from this one": "distill",
        "Structured pruning, then fine-tune, then INT8, all in one go": "stack",
    }
    decision_form = (
        mo.md("{choice}\n\n{why}")
        .batch(
            choice=mo.ui.radio(
                options=_choices,
                value=pick(_choices, _saved.get("choice")),
                disabled=locked,
                label="**Which experiment do you run first?**",
            ),
            why=mo.ui.text_area(
                value=_saved.get("why", ""),
                disabled=locked,
                placeholder="I would try... first because... The measurement that would "
                            "tell me it failed is...",
                label="**Why that one, and what single measurement would tell you it had "
                      "not worked?** Not marked, and you can change it as often as you "
                      "like.",
                full_width=True,
                rows=4,
            ),
        )
        .form(
            submit_button_disabled=locked,
            submit_button_label="Submit my decision",
            bordered=True,
            validate=lambda v: (
                "Choose one of the four."
                if not v or v.get("choice") is None
                else "Write your reasoning, then submit."
                if not (v.get("why") or "").strip()
                else None
            ),
        )
    )
    decision_form
    return (decision_form,)


@app.cell(hide_code=True)
def _(decision_form, mo, saved):
    _answer = decision_form.value or saved.get("decision")
    mo.stop(
        not _answer,
        mo.callout(mo.md("Pick an answer, say why, then press **Submit my decision**."),
                   kind="warn"),
    )
    decision_choice = _answer["choice"]
    decision_why = _answer["why"].strip()
    return decision_choice, decision_why


@app.cell(hide_code=True)
def _(decision_choice, mo):
    _notes = {
        "quant": (
            "Right, and see whether your reasoning picked up any of these.\n\nIt is the "
            "only option whose size result you can settle before running anything. Thirty "
            "million weights at one byte each is 30 MB against a 40 MB limit, with room to "
            "spare, and you knew that in Part 1.\n\nIt also matches the bottleneck you "
            "measured. The layers are memory-bound, so bytes are what the chip is short of, "
            "and quantization is the method that pays in bytes while leaving the weights in "
            "one neat block for the memory system to stream.\n\nAnd it is the cheapest "
            "thing on the list to attempt. No retraining, no teacher, no data beyond a few "
            "hundred frames for calibration. Succeed and you are done by Tuesday. Fail and "
            "you have lost a day and learned something specific about the chip, which makes "
            "the next decision sharper.\n\nThe open question is the one you should have "
            "named as your measurement: worst-case latency on the real doorbell. The size "
            "is arithmetic and the speed is not, because if that chip has no fast INT8 "
            "kernels then Check 5 happens to you and the file shrinks while the clock sits "
            "exactly where it is."
        ),
        "unstructured": (
            "This is the trap, and you have already seen both halves of why.\n\nStart with "
            "the size. In Part 5 you deleted 44% of a grid and made the storage **bigger**, "
            "because every surviving weight has to carry its position. At 90% you would "
            "genuinely save something, but nothing like ten times, so getting 120 MB under "
            "40 MB on sparsity alone is far less certain than it sounds.\n\nThe speed is "
            "worse. Those layers are memory-bound. Scattered zeros turn long tidy reads "
            "into single values fetched from all over the place, and memory hardware is "
            "much slower at that than at streaming a block, so you can fetch fewer bytes "
            "and wait longer for them. Of the four options this is the one that could "
            "plausibly make your actual problem worse.\n\nThere is a version of this that "
            "works and it is structured pruning, which removes whole channels and leaves "
            "you an ordinary smaller dense layer. If you want to prune, prune in blocks."
        ),
        "distill": (
            "A strong answer, quite possibly the right final design, and the wrong thing "
            "to do first.\n\nWhat is right about it: a student built to the size you need "
            "has no awkward sparsity patterns, no unsupported formats and no approximation "
            "funnel. It is an ordinary small model, it will run fast on any chip, and "
            "DistilBERT suggests you can keep most of the quality. Needing a 3 times size "
            "cut and a 3 times speedup together, this is the method most likely to deliver "
            "both.\n\nWhat is wrong is the timing. It is the most expensive option by a "
            "wide margin: a full training run with the teacher loaded throughout, the data, "
            "and the decisions about student architecture and how much to weight the "
            "teacher against the labels. Weeks. And you would be spending them without "
            "having spent one afternoon finding out whether changing the format was "
            "enough.\n\nSo write it down as the fallback, and make sure somebody senior "
            "knows it is there. If INT8 clears the bar you have saved the quarter. If it "
            "does not, you start this knowing exactly why."
        ),
        "stack": (
            "This is roughly where you will end up, and it makes a poor first "
            "experiment.\n\nThe destination is right. Structured pruning to shrink the "
            "layers, fine-tuning to win the accuracy back, INT8 on top: that is the "
            "standard path, and the savings do stack reasonably well because the three "
            "steps attack different things.\n\nRunning it as a single step is the problem. "
            "Suppose accuracy lands at 87%, under the bar. Which part did that? The pruning "
            "may have cut a channel that mattered, the fine-tuning may have been too short, "
            "or some layer may have held an outlier that INT8 capped. You cannot tell them "
            "apart, so your next move is a guess, and guessing is expensive at this "
            "stage.\n\nYou may also not need any of it. INT8 alone puts the model at 30 MB, "
            "comfortably under the limit. You could do all three and find out afterwards "
            "that the first step would have been enough on its own.\n\nSame plan, then, one "
            "change at a time, measuring in between."
        ),
    }
    mo.vstack([
        mo.md("### On your answer"),
        mo.callout(mo.md(_notes[decision_choice]), kind="info"),
        mo.md(
            "Underneath all four answers sits the same move: try the cheapest thing that "
            "could plausibly work, measure it on the real device, and only then spend more. "
            "You had enough to rule the size problem out with arithmetic and enough to know "
            "that bytes were what you were short of, and both of those came from an "
            "afternoon with a profiler rather than from an opinion."
        ),
    ])
    return


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
    ### One more thing, for the planning meeting

    Someone will eventually suggest stacking the savings and multiplying them. You prune
    the layers until they hold half as many weights, call it 2 times cheaper, then quantize
    to INT8 for 4 times fewer bytes, and 8 times goes on a slide.

    It will not be 8 times and it may not even be 2. The two savings overlap, since both of
    them are reducing the same memory traffic, and each stage you add brings its own
    conversions and bookkeeping. On top of that the 27 ms you were never going to reach is
    still sitting there, so even layers that took no time at all would leave you at 27 ms
    rather than at nothing.

    The honest way to write a stacked plan is as a sequence with a measurement after every
    step. Measure the baseline on the device. Change one thing. Fine-tune if that change
    cost you quality. Measure again the same way. Then stop, once you have hit the targets.
    That last step sounds obvious and gets missed constantly. The requirement is a finish
    line, not a starting point for more compression.
    """
    )
    return


@app.cell(hide_code=True)
def _(decision_choice, locked, mo, saved):
    _ = decision_choice
    _saved = saved.get("reflection") or {}
    reflect_form = (
        mo.md("{takeaway}")
        .batch(
            takeaway=mo.ui.text_area(
                value=_saved.get("takeaway", ""),
                disabled=locked,
                placeholder="Before anyone writes code I would measure... because if it "
                            "came back as... I would choose... instead.",
                label="**Last one.** Name one thing you would measure before anybody "
                      "writes any code, and say which decision it would change.",
                full_width=True,
                rows=4,
            ),
        )
        .form(
            submit_button_disabled=locked,
            submit_button_label="Finish the lab",
            bordered=True,
            validate=lambda v: (
                None if v and (v.get("takeaway") or "").strip()
                else "Write a sentence or two, then submit."
            ),
        )
    )
    reflect_form
    return (reflect_form,)


@app.cell(hide_code=True)
def _(mo, reflect_form, saved):
    _answer = reflect_form.value or saved.get("reflection")
    mo.stop(
        not _answer,
        mo.callout(mo.md("Answer the last question to finish the lab."), kind="warn"),
    )
    takeaway_text = _answer["takeaway"].strip()
    done = True
    return done, takeaway_text


@app.cell(hide_code=True)
def _(mo):
    mo.md(
        r"""
    ### Three things to take away

    You can change the structure of a model, by removing weights or reshaping a layer or
    training something smaller from scratch. You can change the precision, writing the same
    numbers in fewer bits. Neither of those becomes a speedup unless the chip you ship on can
    actually take advantage of it.

    So compression is not a conversion step you bolt on at the end of a project. It is a
    trade, and you only know what you traded by measuring the model you are about to ship,
    on the device you are shipping it on.
    """
    )
    return


@app.cell(hide_code=True)
def _(
    decision_form,
    e1,
    e2,
    e3,
    e4,
    e5,
    e6,
    e7,
    e8,
    hunch_form,
    lab_sync,
    n_weights,
    prune_t,
    q_s,
    q_x,
    rank_r,
    temp_t,
    w1_tune,
):
    # Marked answers go through record_once, so the first answer is the one that
    # counts. Sliders and the written answers can change freely.
    if lab_sync is not None:
        lab_sync.record_once(
            e1=e1.value, e2=e2.value, e3=e3.value, e4=e4.value,
            e5=e5.value, e6=e6.value, e7=e7.value, e8=e8.value,
        )
        lab_sync.record(
            n_weights=n_weights.value, w1_tune=w1_tune.value,
            q_x=q_x.value, q_s=q_s.value, prune_t=prune_t.value,
            rank_r=rank_r.value, temp_t=temp_t.value,
        )
        if hunch_form.value is not None:
            lab_sync.record(hunch=hunch_form.value)
        if decision_form.value is not None:
            lab_sync.record(decision=decision_form.value)
    return


@app.cell(hide_code=True)
def _(lab_sync, reflect_form):
    # This form only exists once the decision is in, so it is recorded here.
    if lab_sync is not None and reflect_form.value is not None:
        lab_sync.record(reflection=reflect_form.value)
    return


@app.cell(hide_code=True)
def _(
    e1,
    e1_sum,
    e2,
    e2_sum,
    e3,
    e3_sum,
    e4,
    e4_sum,
    e5,
    e5_sum,
    e6,
    e6_sum,
    e7,
    e7_sum,
    e8,
    e8_sum,
):
    # One place that knows every marked answer, so the report, the score and the
    # dashboard cannot disagree.
    CHECKS = [
        ("Smaller is not the same as faster", e1_sum(e1.value)),
        ("The 27 ms you can never remove", e2_sum(e2.value)),
        ("What fine-tuning actually is", e3_sum(e3.value)),
        ("Capping against rounding", e4_sum(e4.value)),
        ("Storing in a format is not computing in it", e5_sum(e5.value)),
        ("Why 90% zeros is not 10 times faster", e6_sum(e6.value)),
        ("The rank where low rank stops saving", e7_sum(e7.value)),
        ("What the teacher knows that the label does not", e8_sum(e8.value)),
    ]
    checks_right = sum(1 for _n, (_t, _ok) in CHECKS if _ok)
    checks_score = f"{checks_right}/{len(CHECKS)}"
    return CHECKS, checks_right, checks_score


@app.cell(hide_code=True)
def _(
    CHECKS,
    LAB_CSS,
    best_fmt,
    checks_score,
    decision_choice,
    decision_why,
    dense_slots,
    done,
    mo,
    n_weights,
    prune_sparsity,
    prune_thresh,
    q_back,
    q_clipped,
    q_error,
    q_scale,
    q_weight,
    rank_r,
    rank_saving,
    sizes,
    sparse_slots,
    takeaway_text,
    temp_probs,
    temp_val,
    tuned_loss,
    w1_val,
):
    _ = (LAB_CSS, done)
    _what = {
        "quant": "Post-training quantization to INT8, then measure",
        "unstructured": "Unstructured pruning to 90% sparsity",
        "distill": "Distil a smaller student",
        "stack": "Structured pruning, fine-tune and INT8 together",
    }
    _clip = "capped" if q_clipped else "rounded"
    _sparse_verdict = ("smaller than storing it the normal way" if sparse_slots < dense_slots
                       else "no better than storing it the normal way")

    def _mark(entry):
        _text, _ok = entry
        if _ok is None:
            return '<span class="cross">not answered</span>'
        _icon = '<span class="tick">right</span>' if _ok else '<span class="cross">wrong</span>'
        return f"{_text} &middot; {_icon}"

    _rows = "".join(
        f'<div class="row"><span class="k">{_name}</span>'
        f'<span class="v">{_mark(_entry)}</span></div>'
        for _name, _entry in CHECKS
    )
    mo.vstack([
        mo.md("## Your Week 9 report"),
        mo.Html(
            f"""
            <div class="w9-report">
              <div class="row">
                <span class="k">Marked checks</span>
                <span class="v"><span class="w9-score">{checks_score}</span></span>
              </div>
              <div class="row">
                <span class="k">Counting the bytes</span>
                <span class="v">{n_weights.value:,} million weights is
                {sizes["FP32"]:,.0f} MB in FP32 and {sizes["INT8"]:,.0f} MB in INT8. The
                biggest format that fits the doorbell is {best_fmt or "none of them"}</span>
              </div>
              <div class="row">
                <span class="k">Repair after pruning</span>
                <span class="v">You set the surviving weight to {w1_val:.2f}, leaving a
                loss of {tuned_loss:.4f} against the 0.36 that pruning caused</span>
              </div>
              <div class="row">
                <span class="k">Quantizing one weight</span>
                <span class="v">At a scale of {q_scale:.2f} the weight {q_weight:+.2f} came
                back as {q_back:+.2f}, {_clip}, losing {q_error:.3f}</span>
              </div>
              <div class="row">
                <span class="k">Pruning the grid</span>
                <span class="v">A threshold of {prune_thresh:.2f} gives
                {prune_sparsity:.1%} sparsity. Stored sparsely that is {sparse_slots} slots
                against {dense_slots} dense, so {_sparse_verdict}</span>
              </div>
              <div class="row">
                <span class="k">Splitting a layer</span>
                <span class="v">Rank {rank_r.value:,} on a 4096 by 4096 grid saves
                {rank_saving:.2f} times the weights</span>
              </div>
              <div class="row">
                <span class="k">Teaching a student</span>
                <span class="v">At a temperature of {temp_val:.1f} the teacher says
                {temp_probs[0]:.3f} cat, {temp_probs[1]:.3f} dog, {temp_probs[2]:.3f}
                fox</span>
              </div>
              <div class="row">
                <span class="k">Your first experiment</span>
                <span class="v">{_what.get(decision_choice, decision_choice)}</span>
              </div>
              <div class="row">
                <span class="k">Reasoning</span>
                <span class="v quote">{decision_why}</span>
              </div>
              <div class="row">
                <span class="k">What you would measure first</span>
                <span class="v quote">{takeaway_text}</span>
              </div>
              {_rows}
            </div>
            """
        ),
    ])
    return


@app.cell(hide_code=True)
def _(get_given, locked, mo, pick, saved, set_given):
    # Built without waiting for `done` on purpose. The scoring cell below reads QUIZ
    # every time a check is answered, so if this were gated behind the reflection
    # form that cell would re-run against a name that does not exist yet. Only the
    # display waits; the data is always here.
    QUIZ = [
        ("A layer is a 2048 by 2048 grid. You replace it with two grids at rank 1024. "
         "How many weights does that save?",
         {"Half of them, since the rank is half the width": "a",
          "None, because the two grids hold exactly as many weights as the original": "b",
          "Four times fewer, since 1024 is a quarter of 4096": "c"},
         "b"),
        ("A model has 50 million weights and your device has 60 MB of room for it. Which "
         "is the highest precision format that still fits?",
         {"FP16, at 2 bytes a weight": "a",
          "INT8, at 1 byte a weight": "b",
          "INT4, at half a byte a weight": "c"},
         "b"),
        ("Distilling a student costs three weeks of training once, and makes every "
         "inference about twice as cheap. When is that worth doing?",
         {"Never, because three weeks is more than any inference saving can repay": "a",
          "When the model will serve enough requests that the per-request saving adds up "
          "to more than the one-off training cost": "b",
          "Always, because a smaller model is always better to ship": "c"},
         "b"),
    ]
    _saved = saved.get("quiz") or {}
    _given = get_given()

    def _lock(n):
        def handler(value):
            _k = "quiz" + str(n)
            if value is not None and get_given().get(_k, _saved.get(str(n))) is None:
                set_given(lambda d: dict(d, **{_k: value}))
        return handler

    quiz = mo.ui.array([
        mo.ui.radio(
            options=_options, label=f"**{_n}.** {_question}",
            value=pick(_options, _given.get("quiz" + str(_n), _saved.get(str(_n)))),
            disabled=locked or _given.get("quiz" + str(_n), _saved.get(str(_n))) is not None,
            on_change=_lock(_n),
        )
        for _n, (_question, _options, _right) in enumerate(QUIZ, 1)
    ])
    return QUIZ, quiz


@app.cell(hide_code=True)
def _(QUIZ, done, mo, quiz):
    # The quiz itself appears only once the lab proper is finished.
    _ = done
    mo.vstack([
        mo.md("## Quiz"),
        mo.md("Three questions, one answer each, marked when you submit."),
        *[quiz[_i] for _i in range(len(QUIZ))],
    ], gap=1)
    return


@app.cell(hide_code=True)
def _(CHECKS, QUIZ, checks_right, lab_sync, quiz):
    _quiz_right = sum(v == q[2] for q, v in zip(QUIZ, quiz.value))
    quiz_score = f"{_quiz_right}/{len(QUIZ)}"
    auto_score = f"{checks_right + _quiz_right}/{len(CHECKS) + len(QUIZ)}"
    # Nothing is written until the student has actually answered something, so a
    # part-finished lab is not recorded as having scored 0 on a quiz it never saw.
    if lab_sync is not None and any(v is not None for v in quiz.value):
        lab_sync.record_once(**{str(n): v for n, v in enumerate(quiz.value, 1)})
        lab_sync.record(quiz={str(n): v for n, v in enumerate(quiz.value, 1)},
                        quiz_score=quiz_score, auto_score=auto_score)
    return auto_score, quiz_score


@app.cell(hide_code=True)
def _(done, locked, mo):
    _ = done
    # Handing in cannot be undone, so it takes a tick as well as a press.
    confirm = mo.ui.checkbox(
        label="I have read my answers back and I know they cannot be changed after this",
        disabled=locked,
    )
    return (confirm,)


@app.cell(hide_code=True)
def _(confirm, done, lab_sync, locked, mo, quiz):
    _ = done
    _unanswered = sum(v is None for v in quiz.value)
    submit_button = mo.ui.run_button(
        label="Submit my work",
        kind="success",
        disabled=lab_sync is None or locked or _unanswered > 0
        or not confirm.value,
        tooltip="Send your answers to your instructor",
    )
    mo.vstack([
        mo.md("## Submit your work"),
        mo.md(
            "Everything has been saving as you went. Handing in is the last step and it is "
            "final: once the lab is in, nothing on this page can be changed, the written "
            "answers included. Read back through them first. If you hand in by mistake, ask "
            "your instructor to reopen the lab for you."
            + (f" **Answer the {_unanswered} quiz question"
               f"{'s' if _unanswered > 1 else ''} above first.**" if _unanswered else "")
        ),
        confirm,
        submit_button,
    ])
    return (submit_button,)


@app.cell(hide_code=True)
async def _(
    auto_score,
    lab_status,
    lab_sync,
    locked,
    mo,
    quiz_score,
    reflect_form,
    saved,
    submit_button,
):
    # Runs when the button is pressed, and otherwise just says where things stand.
    if lab_sync is None:
        _msg, _kind = (
            "This copy of the lab is not connected to the course site, so it cannot be "
            "submitted from here.", "neutral")
    elif submit_button.value:
        _reply = await lab_sync.submit(
            reflection=reflect_form.value or saved.get("reflection"), finished=True)
        if _reply.get("ok"):
            _msg, _kind = (f"**Submitted.** Your instructor can see your work. "
                           f"Quiz: **{quiz_score}**. Marked answers overall: "
                           f"**{auto_score}**. That is the lab in, so nothing on this "
                           f"page is saved from here on.", "success")
        elif _reply.get("submitted"):
            _msg, _kind = ("**Already handed in.** This lab went in earlier, so the "
                           "answers can no longer be changed.", "warn")
        elif _reply.get("locked"):
            _msg, _kind = ("**Not submitted.** Your instructor has locked this lab.", "danger")
        else:
            _msg, _kind = (
                f"**Not submitted:** {_reply.get('error', 'something went wrong')}. Your "
                "answers are still saved. Press **Submit my work** to try again.", "danger")
    elif lab_sync.last_submitted or lab_status.get("submitted"):
        _when = str(lab_sync.last_submitted or lab_status.get("submittedAt") or "")[:10]
        _msg, _kind = (
            f"**Submitted on {_when}.** Your answers are saved exactly as they were and "
            "cannot be changed now. If you need another go at it, ask your instructor to "
            "reopen the lab.", "success")
    elif locked:
        _msg, _kind = ("Your instructor has locked this lab, so it can no longer be submitted.",
                       "warn")
    else:
        _msg, _kind = ("**Not submitted yet.** Press **Submit my work** when you are done.",
                       "warn")
    mo.callout(mo.md(_msg), kind=_kind)
    return


if __name__ == "__main__":
    app.run()
