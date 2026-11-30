"""GPUI explained: Zed's GPU UI framework for Rust. Explainer (no build-along: the window can't be shown on a headless
server). Every terminal output comes from captures/cap.json (real run). Facts only from gpui 0.2.2's README, Cargo.toml,
source and its official hello_world example. Clean style."""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
CAP = json.load(open(os.path.join(HERE, "captures/cap.json")))
def out(k): return CAP[k]["out"]
def src(path): return open(os.path.join(HERE, "project", path)).read().rstrip("\n").split("\n")

STYLE = "clean"
PROJECT = "gpui-demo"
FIRST_CHAPTER = "What is GPUI?"
PROMPT_DIR = {"home": "~", "proj": "~/gpui-demo"}
TREE = ["src/", "src/bin/", "src/bin/counter.rs", "src/bin/hello.rs", "xattr-patched/", "Cargo.lock", "Cargo.toml"]
TREE_INITIAL = ["src/", "src/bin/", "src/bin/counter.rs", "src/bin/hello.rs", "xattr-patched/", "Cargo.lock", "Cargo.toml"]
FILES = {"src/bin/counter.rs": src("src/bin/counter.rs"), "src/bin/hello.rs": src("src/bin/hello.rs"),
         "Cargo.toml": out("patch").split("\n")}

DIAGRAMS = {
 "what": {"title": "GPUI in one picture",
   "nodes": [{"id": "zed", "label": "Zed", "sub": "the code editor", "x": 0, "y": 120, "w": 380, "h": 140, "color": "gray"},
             {"id": "gpui", "label": "GPUI", "sub": "Rust UI framework · Apache-2.0", "x": 520, "y": 120, "w": 520, "h": 140, "color": "orange"},
             {"id": "gpu", "label": "your GPU", "sub": "draws every frame", "x": 1180, "y": 120, "w": 420, "h": 140, "color": "green"},
             {"id": "h1", "label": "hybrid", "sub": "immediate + retained mode", "x": 120, "y": 430, "w": 420, "h": 130, "color": "blue"},
             {"id": "h2", "label": "macOS · Linux", "sub": "README · Windows code too", "x": 600, "y": 430, "w": 420, "h": 130, "color": "blue"},
             {"id": "h3", "label": "pre-1.0", "sub": "breaking changes happen", "x": 1080, "y": 430, "w": 420, "h": 130, "color": "purple"}],
   "edges": [{"src": "zed", "dst": "gpui", "label": "built on", "color": "gray"}, {"src": "gpui", "dst": "gpu", "label": "renders with", "color": "gray"}],
   "notes": [{"text": "Made by the Zed team, for Zed, published on crates.io as gpui", "x": 800, "y": 700, "color": "orange", "size": 30}]},
 "registers": {"title": "Three ways to work with GPUI",
   "nodes": [{"id": "ent", "label": "Entities", "sub": "your state, owned by the App", "x": 0, "y": 160, "w": 500, "h": 170, "color": "blue"},
             {"id": "view", "label": "Views", "sub": "impl Render → div() tree", "mono": False, "x": 580, "y": 160, "w": 500, "h": 170, "color": "orange"},
             {"id": "el", "label": "Elements", "sub": "low level: custom layout + paint", "x": 1160, "y": 160, "w": 500, "h": 170, "color": "purple"}],
   "edges": [{"src": "ent", "dst": "view", "label": "a view is an entity that renders", "color": "gray"},
             {"src": "view", "dst": "el", "label": "builds", "color": "gray"}],
   "notes": [{"text": "Most of your code: Entities + Views", "x": 540, "y": 480, "color": "orange", "size": 32},
             {"text": "Elements: when you need something div() can't do (Zed's editor text is one)", "x": 830, "y": 570, "color": "gray", "size": 26},
             {"text": "Plus: Actions for keyboard shortcuts · an async executor · #[gpui::test]", "x": 830, "y": 680, "color": "gray", "size": 26}]},
 "pipeline": {"title": "From state to pixels",
   "nodes": [{"id": "click", "label": "click", "sub": "on_click handler", "x": 0, "y": 200, "w": 280, "h": 140, "color": "gray"},
             {"id": "state", "label": "count += 1", "sub": "cx.notify()", "mono": True, "x": 340, "y": 200, "w": 300, "h": 140, "color": "blue"},
             {"id": "render", "label": "render()", "sub": "returns a new div() tree", "mono": True, "x": 700, "y": 200, "w": 320, "h": 140, "color": "orange"},
             {"id": "layout", "label": "layout", "sub": "taffy · flexbox", "x": 1080, "y": 200, "w": 280, "h": 140, "color": "purple"},
             {"id": "gpu", "label": "GPU", "sub": "Metal · Vulkan (blade)", "x": 1420, "y": 200, "w": 280, "h": 140, "color": "green"}],
   "edges": [{"src": "click", "dst": "state", "color": "gray"}, {"src": "state", "dst": "render", "color": "gray"},
             {"src": "render", "dst": "layout", "color": "gray"}, {"src": "layout", "dst": "gpu", "color": "gray"}],
   "notes": [{"text": "Immediate-mode feel: describe the whole UI again every time state changes", "x": 850, "y": 470, "color": "orange", "size": 30},
             {"text": "Retained part: GPUI keeps your state (entities) and element ids between frames", "x": 850, "y": 550, "color": "gray", "size": 26},
             {"text": "Text: cosmic-text on Linux · window: Wayland or X11", "x": 850, "y": 630, "color": "gray", "size": 26}]},
 "counter_ui": {"title": "What counter draws (illustration: no display on this server)",
   "nodes": [{"id": "win", "label": "Count: 0", "sub": "400 × 300 window · bg #1e1e2e · text_3xl", "x": 480, "y": 120, "w": 740, "h": 200, "color": "gray"},
             {"id": "btn", "label": "+1", "sub": "id(\"plus\") · bg #de6932 · rounded_md", "x": 640, "y": 400, "w": 420, "h": 150, "color": "orange"}],
   "edges": [{"src": "btn", "dst": "win", "label": "click → count + 1 → re-render", "color": "orange"}],
   "notes": [{"text": "flex_col + gap_4 + justify_center + items_center: stacked and centered", "x": 850, "y": 690, "color": "gray", "size": 28}]},
 "why_fail": {"title": "Why the Linux build failed",
   "nodes": [{"id": "gpui", "label": "gpui 0.2.2", "x": 0, "y": 180, "w": 320, "h": 120, "color": "orange"},
             {"id": "x", "label": "xattr 0.2.3", "sub": "uses libc::ENOATTR", "mono": False, "x": 440, "y": 180, "w": 380, "h": 120, "color": "blue"},
             {"id": "libc", "label": "libc 0.2.191", "sub": "ENOATTR is gone on Linux", "x": 940, "y": 180, "w": 420, "h": 120, "color": "purple"},
             {"id": "fix", "label": "local patch", "sub": "ENOATTR → ENODATA", "mono": False, "x": 520, "y": 470, "w": 520, "h": 130, "color": "green"}],
   "edges": [{"src": "gpui", "dst": "x", "label": "via http client → async-tar", "color": "gray"}, {"src": "x", "dst": "libc", "label": "compiled against", "color": "gray"},
             {"src": "fix", "dst": "x", "label": "[patch.crates-io]", "color": "green"}],
   "notes": [{"text": "On Linux, ENOATTR was always just another name for ENODATA: same error number", "x": 800, "y": 720, "color": "gray", "size": 26},
             {"text": "macOS isn't affected · a newer gpui release may fix this for you", "x": 800, "y": 790, "color": "orange", "size": 26}]},
 "when": {"title": "Should you use GPUI?",
   "nodes": [{"id": "yes", "label": "Good fit", "sub": "fast desktop apps · you like Rust all the way down", "x": 0, "y": 160, "w": 780, "h": 150, "color": "green"},
             {"id": "no", "label": "Think twice", "sub": "need the web · need stable APIs today", "x": 880, "y": 160, "w": 780, "h": 150, "color": "purple"},
             {"id": "learn", "label": "How to learn it", "sub": "the examples · then read Zed's source", "x": 440, "y": 430, "w": 780, "h": 150, "color": "orange"}],
   "edges": [],
   "notes": [{"text": "The README itself says: the best way to learn GPUI is to read the Zed source code", "x": 830, "y": 700, "color": "gray", "size": 28}]},
}

def T(cmd, out="", term=1, d="proj", speed=None, pause=0.6, **kw):
    return dict(kind="cmd", cmd=cmd, out=out, term=term, dir=d, speed=speed, pause=pause, **kw)
def C(k, **kw): return T(CAP[k]["cmd"], out(k), **kw)

SHOTS = [
 dict(id="intro", scene="title", title="GPUI explained", subtitle="The GPU-powered Rust UI framework behind the Zed editor", chips=["Rust", "GPUI", "Zed", "GUI"],
   say="Zed is one of the fastest code editors around, and every pixel of it is drawn by a Rust framework called GPUI. In this video: what GPUI is, how its pieces fit together, real code for a window and a clickable counter, and an honest look at setting it up on Linux, including a build error I hit and how to fix it."),
 dict(id="what", scene="diagram", diagram="what",
   say="GPUI is the UI framework the Zed team built for Zed, and it's published on crates dot io as gpui. It renders on the GPU, it's a hybrid of immediate and retained mode, and the README lists macOS and Linux, and the crate also contains a Windows backend. It's Apache two licensed. One warning up front: it's still before version one, so breaking changes happen."),
 dict(id="registers", scene="diagram", diagram="registers", chapter="The three registers",
   say="The README describes three registers, or levels, you can work at. Entities hold your state, and they're owned by the app. Views are entities that implement the Render trait and describe their UI with div, using a style API that feels a lot like Tailwind CSS. And Elements are the low level building blocks for custom layout and painting, for things div can't do. Most app code lives in entities and views. GPUI also gives you Actions for keyboard shortcuts, an async executor, and a test macro."),
 dict(id="pipeline", scene="diagram", diagram="pipeline",
   say="Here's how a frame happens. Something changes your state, like a click. You call notify, GPUI calls your render function again, and you return a fresh tree of divs. Layout is done with taffy, a flexbox engine, and the result is drawn on the GPU: Metal on macOS, Vulkan through a library called blade on Linux. That's the immediate mode feel: you describe the whole UI from your state. The retained part is that GPUI keeps your entities and element ids between frames."),
 dict(id="new", scene="terminal", chapter="Setup on Linux", actions=[T("clear", d="home", pause=0.2), C("new", d="home"), T("cd gpui-demo", d="home", pause=0.3), T(CAP["add"]["cmd"], "\n".join(out("add").split("\n")[-6:]), speed=30, pause=1.0)],
   say="Let's set it up. cargo new, then cargo add gpui. That one line locks over seven hundred crates, so the first build takes a few minutes."),
 dict(id="build_fail", scene="terminal", actions=[T("clear", pause=0.2), C("build_fail", pause=1.5)],
   say="And on Linux, today, the first build fails. The error is inside a crate called xattr: it can't find E N O A T T R in libc. This isn't your code and it isn't GPUI's code."),
 dict(id="tree", scene="terminal", actions=[T("clear", pause=0.2), C("tree", pause=1.2)],
   say="cargo tree dash i shows who pulls in xattr. GPUI's HTTP client uses Zed's async tar crate, and that one needs xattr. It's deep in GPUI's own dependencies, so we can't just remove it."),
 dict(id="why_fail", scene="diagram", diagram="why_fail",
   say="Here's what happened. xattr version zero point two point three uses the constant E N O A T T R from libc. The newest libc removed that name on Linux, where it was always just another name for E N O D A T A, the same error number. macOS isn't affected. The fix is a local patch, and a newer GPUI release may make it unnecessary."),
 dict(id="fix", scene="terminal", chapter="The fix", actions=[T("clear", pause=0.2), C("copy"), C("sed"), C("patch", pause=1.5)],
   say="Copy xattr's source into the project, swap the one constant with sed, and add a patch section to Cargo dot toml that points cargo at our copy. Cargo's patch feature replaces a crate everywhere in the dependency tree, without touching anyone else's code."),
 dict(id="build_ok", scene="terminal", actions=[T("clear", pause=0.2), C("build_ok", pause=0.8), C("bins", pause=1.2)],
   say="Now we add two programs in source bin: the official hello world example and a small counter. Build again, and this time it finishes. But look at the size: almost five hundred megabytes each. That's a debug build, full of debug info for hundreds of crates."),
 dict(id="release", scene="terminal", actions=[T("clear", pause=0.2), C("release", pause=0.6), C("rbins", pause=1.2)],
   say="A release build brings each one down to about twenty four megabytes, for a complete GPU accelerated UI app. Use release builds when you share your app."),
 dict(id="hello1", scene="editor", file="src/bin/hello.rs", type=(0, 16), chapter="Hello world, line by line",
   say="This is GPUI's official hello world. A struct holds the state, here just a SharedString, which is a cheap to clone string. Implementing Render makes it a view. render gets the window and a context, and returns anything that can become an element."),
 dict(id="hello2", scene="editor", file="src/bin/hello.rs", type=(16, 30),
   say="And this is the style API. div, then flex, flex column, a gap, a background color, a fixed size, centered content, a shadow and a blue border, then text size and color. If you've used Tailwind, this reads almost the same. child adds a text: Hello, World."),
 dict(id="hello3", scene="editor", file="src/bin/hello.rs", type=(30, 52),
   say="Then a row of small squares, each one a div with a size, a color, a dashed border and rounded corners. The example repeats this for six colors. It's plain Rust, so in your own code you'd use a loop or a helper function."),
 dict(id="hello4", scene="editor", file="src/bin/hello.rs", type=(93, 111),
   say="main creates an Application and runs it. Inside, we center a five hundred by five hundred window on the screen, open it with our view as the root, and activate the app so the window comes to the front."),
 dict(id="counter1", scene="editor", file="src/bin/counter.rs", type=(6, 27), chapter="Interactivity: a counter",
   say="Now something interactive. The state is one number. render builds a centered column with the count as text, using the same style methods."),
 dict(id="counter2", scene="editor", file="src/bin/counter.rs", type=(27, 41),
   say="The button is a div with an id. GPUI needs the id so it can track this element between frames, and only elements with an id get on click. cx dot listener gives the handler mutable access to our Counter. We add one, then call notify, which tells GPUI the state changed so it renders again. Forget notify, and the number won't update on screen."),
 dict(id="counter_ui", scene="diagram", diagram="counter_ui",
   say="This is what the counter draws, as an illustration, because the real window needs a display. A dark four hundred by three hundred window, the count in big white text, and an orange plus one button underneath."),
 dict(id="run", scene="terminal", chapter="Running it", actions=[T("clear", pause=0.2), C("run", pause=1.5)],
   say="And to be fully honest about this recording: it's made on a cloud server with no screen. When I run the counter, GPUI's Linux platform finds no Wayland or X11 display and the window can't open. On your own Mac or Linux desktop, the same command opens the window."),
 dict(id="when", scene="diagram", diagram="when", chapter="Should you use it?",
   say="So, should you use GPUI? It's a great fit if you want a fast native desktop app and Rust all the way down, and Zed proves it can carry a big, real app. Think twice if you need your app on the web, or APIs that won't change under you. And the README itself says the best way to learn it is to read the examples, then the Zed source code."),
 dict(id="outro", scene="title", title="GPUI: Rust UI on the GPU", subtitle="Entities  ·  Views  ·  Elements  ·  render → taffy → GPU", outro=True,
   say="That's GPUI: entities for state, views with a Tailwind style API, elements for the low level, all drawn on the GPU. As practice, add a minus one button to the counter. The code and the Linux fix are in the description. Subscribe for more Rust, and see you in the next one!"),
]
